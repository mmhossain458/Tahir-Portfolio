"""Run on the VPS with Python 3; exercises real API writes and cleans up only its own tests."""
import json, subprocess, urllib.request, uuid

base="http://127.0.0.1:18480"
def request(path,payload=None):
    data=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request(base+path,data=data,headers={"Content-Type":"application/json"} if data else {})
    with urllib.request.urlopen(req,timeout=10) as response:
        return json.load(response)
def cleanup(table,identifier):
    assert table in ("scores","messages")
    assert isinstance(identifier,int) and identifier>0
    subprocess.run(["docker","compose","-p","tahir-stage","-f","compose.stage.yaml","exec","-T","db","psql","-U","tahir","-d","tahir","-v","ON_ERROR_STOP=1","-c",f"DELETE FROM {table} WHERE id={identifier};"],check=True,stdout=subprocess.DEVNULL)
token="Test-"+uuid.uuid4().hex[:12]
score_id=message_id=None
try:
    assert request("/api/health")["status"]=="ok"
    score=request("/api/leaderboard/land-it-or-die",{"player":token,"score":100})
    score_id=score["id"]
    assert score["saved"] is True
    scores=request("/api/leaderboard/land-it-or-die?limit=50")["scores"]
    # In a populated leaderboard, a tie at 100 may not appear in the top 50.
    if not any(s["player"]==token and s["score"]==100 for s in scores):
        result=subprocess.check_output(["docker","compose","-p","tahir-stage","-f","compose.stage.yaml","exec","-T","db","psql","-U","tahir","-d","tahir","-At","-c",f"SELECT score FROM scores WHERE id={int(score_id)};"],text=True)
        assert result.strip()=="100"
    # Do not send a test contact if the mail worker has already been enabled.
    running_mail=subprocess.check_output(["docker","compose","-p","tahir-stage","-f","compose.stage.yaml","ps","--status","running","-q","mail"],text=True).strip()
    if not running_mail:
        message=request("/api/contact",{"name":token,"email":"test@example.com","subject":"Stage test","message":"Automated staging check; no real recipient."})
        message_id=message["id"]
        assert message["saved"] is True
        print("PASS: real PostgreSQL contact insert")
    else:
        print("Skipped synthetic contact because SMTP worker is running.")
    print("PASS: real PostgreSQL leaderboard write/read")
finally:
    if score_id is not None:cleanup("scores",score_id)
    if message_id is not None:cleanup("messages",message_id)
