"""HTTP API: score submissions are client-reported, not anti-cheat verified."""
import os
import time
import threading
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal, Annotated
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

def connect():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=5)

@asynccontextmanager
async def lifespan(app):
    with connect() as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
    yield

app = FastAPI(title="Tahir Portfolio API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[
    "https://tahirportfolio.com",
    "https://landitordie-real-original.netlify.app",
    "https://blockcraft-original-real.netlify.app",
], allow_methods=["GET","POST"], allow_headers=["Content-Type"])

Game = Literal["land-it-or-die","blockcraft"]
Player = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=24,pattern=r"^[a-zA-Z0-9 _-]+$")]
class Score(BaseModel):
    model_config = ConfigDict(extra="forbid")
    player: Player
    score: int = Field(ge=0,le=1000000,strict=True)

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
def limit(request, bucket, max_hits):
    # Uvicorn trusts proxy headers only from the private Caddy proxy network.
    key = (bucket, request.client.host if request.client else "unknown")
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

@app.get("/api/leaderboard/{game}")
def leaderboard(game: Game, limit_count: int=Query(10,ge=1,le=50,alias="limit")):
    with connect() as conn:
        rows=conn.execute("SELECT player,score,created_at FROM scores WHERE game=%s ORDER BY score DESC,created_at,id LIMIT %s",(game,limit_count)).fetchall()
    return {"game":game,"verified":False,"scores":[{"player":r[0],"score":r[1],"created_at":r[2]} for r in rows]}

@app.post("/api/leaderboard/{game}",status_code=201)
def record_score(game: Game, score: Score, request: Request):
    limit(request,"score",10)
    if game=="land-it-or-die" and score.score>100: raise HTTPException(422,"Landing score must be 0–100")
    with connect() as conn:
        row=conn.execute("INSERT INTO scores(game,player,score) VALUES (%s,%s,%s) RETURNING id",(game,score.player,score.score)).fetchone()
    return {"saved":True,"id":row[0],"verified":False}

@app.post("/api/contact",status_code=201)
def contact(data: Contact, request: Request):
    limit(request,"contact",3)
    if data.website: raise HTTPException(400,"Please leave the website field empty.")
    with connect() as conn:
        row=conn.execute("INSERT INTO messages(name,email,subject,message) VALUES (%s,%s,%s,%s) RETURNING id",(data.name,str(data.email),data.subject,data.message)).fetchone()
    return {"saved":True,"id":row[0]}
