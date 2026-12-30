"""Durable, private FormSubmit outbox. No provider call blocks the visitor."""
import json, logging, socket, threading, urllib.error, urllib.request, re
from http.client import RemoteDisconnected

URL="https://formsubmit.co/ajax/muhammadtahirhossain@gmail.com"
log=logging.getLogger("uvicorn.error")

def submit(row):
    receipt,name,email,subject,message,attempts=row
    payload={"name":name,"email":email,"subject":subject,"message":message,
             "reference":str(receipt),"_subject":"New message from tahirportfolio.com",
             "_template":"table","_captcha":"false","_honey":""}
    req=urllib.request.Request(URL,data=json.dumps(payload).encode(),
        headers={"Content-Type":"application/json","Accept":"application/json","Referer":"https://tahirportfolio.com/"},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=25) as response:
            result=json.loads(response.read(65536))
    except urllib.error.HTTPError as e:
        # 429 explicitly rejects the request; only then is automatic retry safe.
        return "retry" if e.code==429 else "unconfirmed" if e.code>=500 else "rejected"
    except urllib.error.URLError as e:
        # DNS resolution or refusal occurs before sending the request.
        return "retry" if isinstance(e.reason,(socket.gaierror,ConnectionRefusedError)) else "unconfirmed"
    except (OSError,ValueError,RemoteDisconnected):
        return "unconfirmed"
    if not isinstance(result,dict): return "unconfirmed"
    if re.search(r"activat(?:e|ion)|confirm your email|verify your email",str(result.get("message","")),re.I):
        return "needs_activation"
    return "accepted" if str(result.get("success","")).lower() in ("true","1") else "rejected"

def process_one(connect):
    # Mark as sending and commit before making the external request. If this
    # process fails after sending, don't automatically send a duplicate.
    with connect() as conn:
        conn.execute("UPDATE formsubmit_outbox SET state='unconfirmed',updated_at=now() WHERE state='sending' AND updated_at<now()-interval '10 minutes'")
        row=conn.execute("""UPDATE formsubmit_outbox SET state='sending',attempts=attempts+1,updated_at=now()
          WHERE receipt=(SELECT receipt FROM formsubmit_outbox WHERE state='queued' AND next_attempt<=now()
          ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
          RETURNING receipt,name,email,subject,message,attempts""").fetchone()
    if not row:return False
    try: outcome=submit(row)
    except Exception:
        outcome="unconfirmed"
    with connect() as conn:
        if outcome=="retry" and row[5]<5:
            conn.execute("UPDATE formsubmit_outbox SET state='queued',next_attempt=now()+interval '1 minute',updated_at=now() WHERE receipt=%s AND state='sending'",(row[0],))
        else:
            final="rejected" if outcome=="retry" else outcome
            conn.execute("UPDATE formsubmit_outbox SET state=%s,updated_at=now() WHERE receipt=%s AND state='sending'",(final,row[0]))
            log.info("FormSubmit outbox status: %s",final)
    return True

def start(connect):
    stop=threading.Event()
    def loop():
        while not stop.is_set():
            try:
                if not process_one(connect):stop.wait(2)
            except Exception:
                log.warning("FormSubmit outbox temporarily unavailable.")
                stop.wait(5)
    worker=threading.Thread(target=loop,name="formsubmit-outbox",daemon=True)
    worker.start()
    return stop,worker
