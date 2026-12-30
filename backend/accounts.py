"""Google OIDC, opaque database sessions, and account-bound ranking."""
import base64, hashlib, os, secrets, json, urllib.parse, urllib.request
from fastapi import APIRouter, Request, HTTPException, Query
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

router=APIRouter()
Game=Literal["blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock"]
COOKIE="tahir_session"
def db():
    from main import connect
    return connect()
def origin():
    return os.getenv("PUBLIC_ORIGIN","https://tahirportfolio.com").rstrip("/")
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def configured(): return bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))
def cookie(response,name,value,age):
    response.set_cookie(name,value,max_age=age,secure=origin().startswith("https:"),httponly=True,samesite="lax",path="/")
def same_origin(request):
    if request.headers.get("origin") != origin():
        raise HTTPException(403,"Invalid request origin")
def current(request,required=True):
    token=request.cookies.get(COOKIE)
    row=None
    if token:
        with db() as conn:
            row=conn.execute("""SELECT u.id,u.display_name,u.email,u.picture,u.phone FROM portfolio_sessions s JOIN portfolio_users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.expires_at>now()""",(digest(token),)).fetchone()
    if not row and required: raise HTTPException(401,"Sign in first")
    return row
def profile(row):
    return dict(name=row[1],email=row[2],picture=row[3],phone=row[4])
@router.get("/auth/check")
def check(request:Request):
    if not current(request,False): return RedirectResponse("/login.html",303)
    return Response(status_code=204)
@router.get("/auth/status")
def status(request:Request):
    return {"configured":configured(),"signed_in":bool(current(request,False))}
@router.get("/auth/google")
def google_login():
    if not configured(): return RedirectResponse("/login.html?error=setup",303)
    state,nonce,verifier=(secrets.token_urlsafe(32) for _ in range(3))
    with db() as conn:
        conn.execute("DELETE FROM oauth_attempts WHERE expires_at<now()")
        conn.execute("INSERT INTO oauth_attempts(state_hash,nonce,verifier) VALUES (%s,%s,%s)",(digest(state),nonce,verifier))
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query=urllib.parse.urlencode(dict(client_id=os.environ["GOOGLE_CLIENT_ID"],redirect_uri=origin()+"/auth/callback",response_type="code",scope="openid email profile",state=state,nonce=nonce,code_challenge=challenge,code_challenge_method="S256",prompt="select_account"))
    response=RedirectResponse("https://accounts.google.com/o/oauth2/v2/auth?"+query,303)
    cookie(response,"tahir_oauth",state,600)
    return response
def exchange(code,verifier,nonce):
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request as GoogleRequest
    payload=urllib.parse.urlencode(dict(code=code,client_id=os.environ["GOOGLE_CLIENT_ID"],client_secret=os.environ["GOOGLE_CLIENT_SECRET"],redirect_uri=origin()+"/auth/callback",grant_type="authorization_code",code_verifier=verifier)).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token",data=payload,headers={"Content-Type":"application/x-www-form-urlencoded"}),timeout=15) as r:
        token=json.load(r)["id_token"]
    claims=id_token.verify_oauth2_token(token,GoogleRequest(),os.environ["GOOGLE_CLIENT_ID"])
    if claims.get("nonce")!=nonce or claims.get("email_verified") is not True or not claims.get("sub") or not claims.get("email"):
        raise ValueError("Invalid Google identity")
    return claims
@router.get("/auth/callback")
def callback(request:Request,code:str="",state:str="",error:str=""):
    fail=RedirectResponse("/login.html?error=login",303)
    fail.delete_cookie("tahir_oauth",path="/")
    if error or not configured() or not code or not state or not secrets.compare_digest(state,request.cookies.get("tahir_oauth","")): return fail
    with db() as conn:
        attempt=conn.execute("DELETE FROM oauth_attempts WHERE state_hash=%s AND expires_at>now() RETURNING nonce,verifier",(digest(state),)).fetchone()
    if not attempt: return fail
    try: claims=exchange(code,attempt[1],attempt[0])
    except Exception: return fail
    pic=str(claims.get("picture",""))
    parsed=urllib.parse.urlparse(pic)
    if parsed.scheme!="https" or not (parsed.hostname or "").endswith(".googleusercontent.com"): pic=""
    name=str(claims.get("name") or "Player")[:60]
    token=secrets.token_urlsafe(48)
    with db() as conn:
        uid=conn.execute("""INSERT INTO portfolio_users(google_sub,email,display_name,picture) VALUES (%s,%s,%s,%s) ON CONFLICT(google_sub) DO UPDATE SET email=EXCLUDED.email,picture=EXCLUDED.picture RETURNING id""",(claims["sub"],claims["email"],name,pic)).fetchone()[0]
        conn.execute("DELETE FROM portfolio_sessions WHERE expires_at<now()")
        if request.cookies.get(COOKIE): conn.execute("DELETE FROM portfolio_sessions WHERE token_hash=%s",(digest(request.cookies[COOKIE]),))
        conn.execute("INSERT INTO portfolio_sessions(token_hash,user_id) VALUES (%s,%s)",(digest(token),uid))
    response=RedirectResponse("/profile.html",303)
    cookie(response,COOKIE,token,7*86400)
    response.delete_cookie("tahir_oauth",path="/")
    return response
@router.get("/api/me")
def me(request:Request): return profile(current(request))
class Profile(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    name:str=Field(min_length=1,max_length=60)
    phone:str=Field(default="",max_length=30,pattern=r"^[0-9+() .-]*$")
@router.post("/api/me")
def update_profile(request:Request,data:Profile):
    same_origin(request)
    user=current(request)
    with db() as conn:
        conn.execute("UPDATE portfolio_users SET display_name=%s,phone=%s WHERE id=%s",(data.name,data.phone,user[0]))
    return {"saved":True}
@router.post("/auth/logout")
def logout(request:Request):
    same_origin(request)
    token=request.cookies.get(COOKIE)
    if token:
        with db() as conn: conn.execute("DELETE FROM portfolio_sessions WHERE token_hash=%s",(digest(token),))
    response=Response(status_code=204)
    response.delete_cookie(COOKIE,path="/")
    return response
class Score(BaseModel):
    model_config=ConfigDict(extra="forbid")
    score:int=Field(ge=0,le=1000000,strict=True)
@router.get("/api/leaderboard/{game}")
def leaderboard(game:Game,request:Request,limit:int=Query(20,ge=1,le=50)):
    user=current(request)
    with db() as conn:
        rows=conn.execute("""WITH ranked AS (SELECT b.user_id,u.display_name,b.score,RANK() OVER(ORDER BY b.score DESC) AS rank FROM account_scores b JOIN portfolio_users u ON u.id=b.user_id WHERE b.game=%s) SELECT user_id,display_name,score,rank FROM ranked WHERE rank<=%s OR user_id=%s ORDER BY rank,user_id LIMIT 200""",(game,limit,user[0])).fetchall()
        own=conn.execute("""SELECT b.score,1+(SELECT count(*) FROM account_scores x WHERE x.game=b.game AND x.score>b.score) FROM account_scores b WHERE b.game=%s AND b.user_id=%s""",(game,user[0])).fetchone()
    return {"game":game,"verified":False,"scores":[{"player":r[1],"score":r[2],"rank":r[3],"you":r[0]==user[0]} for r in rows[:limit]],"personal":({"score":own[0],"rank":own[1]} if own else None)}
@router.post("/api/leaderboard/{game}",status_code=201)
def score(game:Game,data:Score,request:Request):
    from main import limit
    same_origin(request)
    user=current(request)
    limit(request,"account-score",30)
    if game=="land-it-or-die" and data.score>100: raise HTTPException(422,"Landing score must be 0–100")
    with db() as conn:
        result=conn.execute("""INSERT INTO account_scores(game,user_id,score) VALUES (%s,%s,%s) ON CONFLICT(game,user_id) DO UPDATE SET score=GREATEST(account_scores.score,EXCLUDED.score) RETURNING score""",(game,user[0],data.score)).fetchone()
    return {"saved":True,"best":result[0],"verified":False}
