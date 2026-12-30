"""HTTP API: score submissions are client-reported, not anti-cheat verified."""
import os
import json
import re
import urllib.request
import urllib.error
import time
import threading
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

def connect():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5)

@asynccontextmanager
async def lifespan(app):
    with connect() as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
    from formsubmit_queue import start
    stop,worker=start(connect)
    try: yield
    finally:
        stop.set()
        worker.join(timeout=2)

app = FastAPI(title="Tahir Portfolio API", lifespan=lifespan)
class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True)
    name: str = Field(min_length=1,max_length=100)
    email: str = Field(min_length=3,max_length=254,pattern=r"^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$")
    subject: str = Field(min_length=1,max_length=100)
    message: str = Field(min_length=1,max_length=3000)
    website: str = Field(default="",max_length=100)

# Small single-process rate limit. Add a shared limiter for multiple workers.
visits = defaultdict(deque)
lock = threading.Lock()
def limit(request, bucket, max_hits, identity=None):
    # Uvicorn trusts proxy headers only from the private Caddy proxy network.
    key = (bucket, identity if identity is not None else (request.client.host if request.client else "unknown"))
    now = time.monotonic()
    with lock:
        q = visits[key]
        while q and now-q[0]>60: q.popleft()
        if len(q)>=max_hits: raise HTTPException(429,"Please wait before trying again")
        q.append(now)
        if len(visits)>10000:
            for k in list(visits):
                if not visits[k] or now-visits[k][-1]>60: del visits[k]

@app.get("/api/health")
def health():
    with connect() as conn: conn.execute("SELECT 1")
    return {"status":"ok"}

from accounts import router as accounts_router, current, same_origin
app.include_router(accounts_router)

@app.post("/api/contact",status_code=201)
def contact(data: Contact, request: Request):
    same_origin(request)
    limit(request,"contact",3)
    if data.website: raise HTTPException(400,"Please leave the website field empty.")
    with connect() as conn:
        row=conn.execute("INSERT INTO messages(name,email,subject,message) VALUES (%s,%s,%s,%s) RETURNING id",(data.name,str(data.email),data.subject,data.message)).fetchone()
    return {"saved":True,"id":row[0]}

# Same-origin relay: the visitor's browser never has to navigate to FormSubmit.
# A fixed destination and schema prevent this from becoming an open mail relay.
FORMSUBMIT_URL = "https://formsubmit.co/ajax/muhammadtahirhossain@gmail.com"

@app.post("/api/formsubmit")
def formsubmit(data: Contact, request: Request):
    same_origin(request)
    limit(request,"formsubmit",3)
    if data.website:
        raise HTTPException(400,"Please leave the website field empty.")
    payload={"name":data.name,"email":data.email,"subject":data.subject,"message":data.message,
             "_subject":"New message from tahirportfolio.com","_template":"table","_captcha":"false","_honey":""}
    req=urllib.request.Request(FORMSUBMIT_URL,data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type":"application/json","Accept":"application/json","Referer":"https://tahirportfolio.com/"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=10) as response:
            result=json.loads(response.read(65536))
    except (OSError,ValueError,urllib.error.URLError):
        raise HTTPException(502,"FormSubmit did not confirm delivery. Your message may still have arrived.")
    if not isinstance(result,dict):
        raise HTTPException(502,"FormSubmit returned an unexpected response.")
    detail=str(result.get("message",""))
    if re.search(r"activat(?:e|ion)|confirm your email|verify your email",detail,re.I):
        raise HTTPException(503,"The portfolio owner must activate FormSubmit for this address.")
    if str(result.get("success","")).lower() not in ("true","1"):
        raise HTTPException(502,"FormSubmit did not confirm acceptance.")
    return {"success":True}

class ContactSubmission(Contact):
    receipt: UUID

@app.post("/api/contact/submit",status_code=202)
def queue_contact(data: ContactSubmission, request: Request):
    same_origin(request)
    if data.website: raise HTTPException(400,"Please leave the website field empty.")
    fields=(data.name,data.email,data.subject,data.message)
    with connect() as conn:
        row=conn.execute("SELECT name,email,subject,message,state FROM formsubmit_outbox WHERE receipt=%s",(data.receipt,)).fetchone()
        if row is None:
            limit(request,"contact-queue",3)
            conn.execute("""INSERT INTO formsubmit_outbox(receipt,name,email,subject,message)
                  VALUES(%s,%s,%s,%s,%s) ON CONFLICT(receipt) DO NOTHING""",(data.receipt,*fields))
            row=conn.execute("SELECT name,email,subject,message,state FROM formsubmit_outbox WHERE receipt=%s",(data.receipt,)).fetchone()
        if row is None or tuple(row[:4])!=fields:
            raise HTTPException(409,"Submission reference already used for different content.")
    return {"saved":True,"receipt":str(data.receipt),"state":row[4]}

@app.get("/api/contact/status/{receipt}")
def contact_status(receipt:UUID,request:Request):
    limit(request,"contact-status",60)
    with connect() as conn:
        row=conn.execute("SELECT state FROM formsubmit_outbox WHERE receipt=%s",(receipt,)).fetchone()
    if not row:raise HTTPException(404,"Submission not found.")
    return {"saved":True,"state":row[0]}
