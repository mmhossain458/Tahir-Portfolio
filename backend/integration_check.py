"""Run ONLY inside the isolated stage container. Real PostgreSQL + gateway + HTTP.
Creates temporary test accounts without pretending they are Google identities.
Removes all created accounts/scores/sessions in finally; no emails are sent.
"""
import os, uuid, secrets
import requests
from main import connect
from accounts import digest, origin, COOKIE, firebase_config

if os.getenv("TAHIR_STAGE_TESTS") != "1" or origin() != "http://127.0.0.1:18480":
    raise SystemExit("Refusing to write test data outside isolated staging.")

BASE="http://gateway:8080"
GAMES=("blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock")
prefix="stage-test-"+uuid.uuid4().hex
ids=[]
local_username="test-"+uuid.uuid4().hex[:16]
def call(method,path,session=None,expected=200,**kwargs):
    client=session or requests
    r=client.request(method,BASE+path,timeout=15,allow_redirects=False,**kwargs)
    if r.status_code!=expected:
        raise AssertionError(f"{method} {path}: expected {expected}, got {r.status_code}")
    return r

def player(suffix):
    token=secrets.token_urlsafe(48)
    name="Stage test "+suffix+" "+prefix[-6:]
    with connect() as conn:
        uid=conn.execute("INSERT INTO portfolio_users(google_sub,email,display_name) VALUES(%s,%s,%s) RETURNING id",(prefix+"-"+suffix,prefix+"-"+suffix+"@example.invalid",name)).fetchone()[0]
        ids.append(uid)
        conn.execute("INSERT INTO portfolio_sessions(token_hash,user_id) VALUES(%s,%s)",(digest(token),uid))
    s=requests.Session()
    s.cookies.set(COOKIE,token)
    s.headers["Origin"]=origin()
    return s,name,uid

try:
    call("GET","/api/health")
    call("GET","/api/me",expected=401)
    call("GET","/")
    a,aname,aid=player("A")
    b,bname,bid=player("B")
    assert call("GET","/api/me",a).json()["name"]==aname
    assert call("GET","/api/me",b).json()["name"]==bname
    call("GET","/",a)
    for game in GAMES:
        page="/games/"+(game+"/" if game=="neon-rainbow-clock" else game+".html")
        call("GET",page)
        call("GET",page,a)
        endpoint="/api/leaderboard/"+game
        assert call("GET",endpoint).json()["personal"] is None
        call("POST",endpoint,expected=401,headers={"Origin":origin()},json={"score":100})
        assert call("POST",endpoint,a,201,json={"score":42}).json()["best"]==42
        assert call("POST",endpoint,b,201,json={"score":84}).json()["best"]==84
        assert call("POST",endpoint,a,201,json={"score":20}).json()["best"]==42
        ra=call("GET",endpoint+"?limit=50",a).json()
        rb=call("GET",endpoint+"?limit=50",b).json()
        assert ra["personal"]["score"]==42 and rb["personal"]["score"]==84
        assert ra["personal"]["rank"]>rb["personal"]["rank"]
        # Each separate browser/account and a guest must see the same public rows.
        guest=call("GET",endpoint+"?limit=50").json()
        for viewer,own_name in ((ra,aname),(rb,bname),(guest,None)):
            public={row["player"]:row for row in viewer["scores"]}
            assert public[aname]["score"]==42 and public[bname]["score"]==84, game
            assert public[aname]["rank"]>public[bname]["rank"], game
            assert public[aname]["you"]==(own_name==aname)
            assert public[bname]["you"]==(own_name==bname)
            for item in viewer["scores"]:
                assert set(item)=={"player","score","rank","you"}
        assert guest["personal"] is None
        # Paginate using a page size of one and compare the shared public rows
        # from both independent accounts and a guest.
        expected=None
        for session in (a,b,None):
            offset=0;seen=[]
            while offset is not None:
                page=call("GET",endpoint+"?limit=1&offset="+str(offset),session).json()
                seen.extend((r["player"],r["score"],r["rank"]) for r in page["scores"])
                offset=page["next_offset"]
            assert any(row[0]==aname for row in seen) and any(row[0]==bname for row in seen)
            if expected is None: expected=seen
            else: assert expected==seen
        with connect() as conn:
            rows=conn.execute("SELECT user_id,score FROM account_scores WHERE game=%s AND user_id IN (%s,%s)",(game,aid,bid)).fetchall()
        assert dict(rows)=={aid:42,bid:84},game
        print("PASS PostgreSQL + HTTP ranking, personal best, account isolation:",game)
    call("POST","/api/leaderboard/blockcraft",a,422,json={"score":10,"player":bname})
    call("POST","/api/leaderboard/land-it-or-die",a,422,json={"score":101})
    call("POST","/api/leaderboard/blockcraft",a,403,headers={"Origin":"https://example.invalid"},json={"score":10})
    call("POST","/auth/logout",a,204)
    call("GET","/api/me",a,401)
    print("PASS public games, guest score rejection, score validation, logout, and private profile.")
    if not firebase_config():
        local=requests.Session()
        local.headers["Origin"]=origin()
        credentials={"username":local_username+"@example.invalid","password":secrets.token_urlsafe(24)}
        call("POST","/auth/local/register",local,204,json={**credentials,"name":"Temporary local test"})
        assert call("GET","/api/me",local).json()["email"]==credentials["username"]
        call("POST","/auth/logout",local,204)
        call("GET","/api/me",local,401)
        call("POST","/auth/local/login",local,204,json=credentials)
        assert call("GET","/api/me",local).json()["name"]=="Temporary local test"
        call("POST","/auth/local/login",local,401,json={**credentials,"password":"wrong temporary password"})
        call("GET","/",local)
        print("PASS local registration, logout, password sign-in and account access.")
    else:
        print("Firebase configured: new local registration is disabled. Test Firebase sign-in in a browser.")

finally:
    with connect() as conn:
        conn.execute("DELETE FROM portfolio_users WHERE id IN (SELECT user_id FROM local_accounts WHERE email_login=%s) AND google_sub LIKE %s",(local_username+"@example.invalid","local:%"))
    if ids:
        with connect() as conn:
            conn.execute("DELETE FROM portfolio_users WHERE id=ANY(%s) AND google_sub LIKE %s",(ids,prefix+"-%"))
        print("Temporary staging accounts and their scores removed.")
