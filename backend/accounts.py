"""Google OIDC, opaque database sessions, and account-bound ranking."""
import base64, hashlib, os, secrets, json, urllib.parse, urllib.request, urllib.error, logging, threading, re, time
from fastapi import APIRouter, Request, HTTPException, Query
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

router=APIRouter()
Game=Literal["blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock"]
COOKIE="tahir_session"
log=logging.getLogger("uvicorn.error")
password_slots=threading.BoundedSemaphore(2)
def db():
    from main import connect
    return connect()
def origin():
    return os.getenv("PUBLIC_ORIGIN","https://tahirportfolio.com").rstrip("/")
def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def configured(): return bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET"))
def firebase_config():
    cfg={k:os.getenv(key,"").strip() for k,key in (("apiKey","FIREBASE_API_KEY"),("authDomain","FIREBASE_AUTH_DOMAIN"),("projectId","FIREBASE_PROJECT_ID"),("appId","FIREBASE_APP_ID"))}
    return cfg if all(cfg.values()) else None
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
            row=conn.execute("""SELECT u.id,u.display_name,u.email,u.picture,u.phone,(left(u.google_sub,6) <> 'local:'),u.nickname_confirmed FROM portfolio_sessions s JOIN portfolio_users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.expires_at>now()""",(digest(token),)).fetchone()
    if not row and required: raise HTTPException(401,"Sign in first")
    return row
def profile(row):
    return dict(name=row[1],email=row[2],picture=row[3],phone=row[4],email_verified=bool(row[5]) if len(row)>5 else False,nickname_confirmed=bool(row[6]) if len(row)>6 else True)
@router.get("/auth/check")
def check(request:Request):
    if not current(request,False): return RedirectResponse("/login.html",303)
    return Response(status_code=204)
@router.get("/auth/status")
def status(request:Request):
    return {"configured":bool(firebase_config()),"firebase_configured":bool(firebase_config()),"legacy_google_configured":configured(),"signed_in":bool(current(request,False))}
@router.get("/auth/google")
def google_login(request:Request):
    if firebase_config(): return RedirectResponse("/login.html",303)
    from main import limit
    limit(request,"google-start",12)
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
def issue_session(request,uid,conn,lifetime=7*86400):
    token=secrets.token_urlsafe(48)
    conn.execute("DELETE FROM portfolio_sessions WHERE expires_at<now()")
    if request.cookies.get(COOKIE):
        conn.execute("DELETE FROM portfolio_sessions WHERE token_hash=%s",(digest(request.cookies[COOKIE]),))
    conn.execute("INSERT INTO portfolio_sessions(token_hash,user_id,expires_at) VALUES (%s,%s,now()+(%s * interval '1 second'))",(digest(token),uid,lifetime))
    return token

def google_error_code(exc):
    # Read only a bounded response and retain only recognized error identifiers.
    try:
        value=json.loads(exc.read(8192)).get("error","")
    except (ValueError,TypeError,AttributeError,OSError):
        return "unknown"
    return value if value in {"invalid_client","unauthorized_client","deleted_client","invalid_grant","redirect_uri_mismatch","invalid_request","access_denied","temporarily_unavailable","server_error"} else "unknown"

def oauth_failure(reason):
    # Only log known categories, never raw provider payloads or tokens.
    log.warning("Google sign-in failed: %s",reason)
    response=RedirectResponse("/login.html?error="+reason,303)
    response.delete_cookie("tahir_oauth",path="/")
    return response

@router.get("/auth/callback")
def callback(request:Request,code:str="",state:str="",error:str=""):
    if error:
        return oauth_failure("cancelled" if error=="access_denied" else "provider")
    if not configured(): return oauth_failure("setup")
    if not code or not state or not secrets.compare_digest(state,request.cookies.get("tahir_oauth","")):
        return oauth_failure("session")
    with db() as conn:
        attempt=conn.execute("DELETE FROM oauth_attempts WHERE state_hash=%s AND expires_at>now() RETURNING nonce,verifier",(digest(state),)).fetchone()
    if not attempt: return oauth_failure("expired")
    try:
        claims=exchange(code,attempt[1],attempt[0])
        if str(claims["sub"]).startswith("local:"): raise ValueError("Invalid subject")
    except urllib.error.HTTPError as exc:
        category=google_error_code(exc)
        log.warning("Google token endpoint HTTP %s; OAuth error=%s",exc.code,category)
        reasons={"invalid_client":"google-client","unauthorized_client":"google-client","deleted_client":"google-client","invalid_grant":"google-grant","redirect_uri_mismatch":"google-redirect","invalid_request":"google-request","temporarily_unavailable":"network","server_error":"network","access_denied":"cancelled"}
        return oauth_failure(reasons.get(category,"exchange"))
    except (urllib.error.URLError,TimeoutError):
        return oauth_failure("network")
    except Exception as exc:
        log.warning("Google identity validation exception: %s",type(exc).__name__)
        return oauth_failure("identity")
    pic=str(claims.get("picture",""))
    parsed=urllib.parse.urlparse(pic)
    if parsed.scheme!="https" or not (parsed.hostname or "").endswith(".googleusercontent.com"): pic=""
    name="Player"
    with db() as conn:
        uid=conn.execute("""INSERT INTO portfolio_users(google_sub,email,display_name,picture,nickname_confirmed) VALUES (%s,%s,%s,%s,false) ON CONFLICT(google_sub) DO UPDATE SET email=EXCLUDED.email,picture=EXCLUDED.picture RETURNING id""",(claims["sub"],claims["email"],name,pic)).fetchone()[0]
        token=issue_session(request,uid,conn)
    response=RedirectResponse("/profile.html",303)
    cookie(response,COOKIE,token,7*86400)
    response.delete_cookie("tahir_oauth",path="/")
    return response

class LocalLogin(BaseModel):
    model_config=ConfigDict(extra="forbid")
    username:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=1,max_length=128)
    remember:bool=False

class LocalRegister(LocalLogin):
    password:str=Field(min_length=8,max_length=128)
    name:str=Field(min_length=1,max_length=60)

def identifier(value):
    normalized=value.strip().lower()
    if "@" in normalized:
        if not re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",normalized): raise HTTPException(422,"Enter a valid email address")
        return normalized,True
    if not re.fullmatch(r"[a-z0-9_-]{3,24}",normalized): raise HTTPException(422,"Enter a valid email or username")
    return normalized,False

def derive_password(password,salt):
    # OWASP scrypt profile, bounded concurrent memory use.
    if not password_slots.acquire(timeout=2):
        raise HTTPException(503,"Sign-in is busy. Try again shortly.")
    try:
        return hashlib.scrypt(password.encode("utf-8"),salt=salt,n=2**16,r=8,p=2,maxmem=128*1024*1024,dklen=32)
    finally:
        password_slots.release()

def player_session(request,uid,conn,remember=False):
    lifetime=7*86400 if remember else 86400
    token=issue_session(request,uid,conn,lifetime)
    response=Response(status_code=204)
    # Session cookies are used on shared devices; opt-in remembrance expires
    # at the same time as the hashed database session.
    cookie(response,COOKIE,token,lifetime if remember else None)
    return response

@router.post("/auth/local/register",status_code=204)
def local_register(data:LocalRegister,request:Request):
    if firebase_config(): raise HTTPException(409,"Create new accounts using Firebase sign-in.")
    from main import limit
    same_origin(request)
    limit(request,"local-register",4)
    login,is_email=identifier(data.username)
    username="e-"+secrets.token_hex(11) if is_email else login
    name=data.name.strip()
    if not name or any(ord(c)<32 or ord(c)==127 for c in name): raise HTTPException(422,"Enter a valid nickname")
    if data.password.lower() in {"password","password1","password123","12345678","123456789","1234567890","qwertyui","qwerty123","letmein123","iloveyou","admin123","passwordpassword","123456789012345","qwertyuiopasdfg","password12345678"} or len(set(data.password))<5:
        raise HTTPException(422,"Choose a longer, less predictable passphrase")
    salt=secrets.token_bytes(16)
    key=derive_password(data.password,salt)
    try:
        with db() as conn:
            uid=conn.execute("INSERT INTO portfolio_users(google_sub,email,display_name) VALUES (%s,%s,%s) RETURNING id",("local:"+secrets.token_urlsafe(24),login if is_email else "",name)).fetchone()[0]
            inserted=conn.execute("INSERT INTO local_accounts(username,user_id,salt,password_key,email_login) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING user_id",(username,uid,salt,key,login if is_email else None)).fetchone()
            if not inserted: raise HTTPException(409,"That account already exists or is unavailable. Sign in or try a different email or username.")
            return player_session(request,uid,conn,data.remember)
    except HTTPException: raise

@router.post("/auth/local/login",status_code=204)
def local_login(data:LocalLogin,request:Request):
    from main import limit
    same_origin(request)
    limit(request,"local-login",8)
    login,is_email=identifier(data.username)
    limit(request,"local-login-identity",8,identity=digest(login))
    with db() as conn:
        query="SELECT user_id,salt,password_key FROM local_accounts WHERE email_login=%s" if is_email else "SELECT user_id,salt,password_key FROM local_accounts WHERE username=%s AND email_login IS NULL"
        row=conn.execute(query,(login,)).fetchone()
    salt=bytes(row[1]) if row else bytes(16)
    computed=derive_password(data.password,salt)
    good=secrets.compare_digest(computed,bytes(row[2]) if row else bytes(32))
    if not row or not good: raise HTTPException(401,"Email, username or password is incorrect.")
    with db() as conn:
        return player_session(request,row[0],conn,data.remember)

@router.get("/auth/firebase/config")
def public_firebase_config():
    cfg=firebase_config()
    if not cfg: raise HTTPException(503,"Firebase Authentication is not configured yet.")
    return cfg

class FirebaseSession(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id_token:str=Field(min_length=20,max_length=12000)
    remember:bool=False

def verify_firebase_identity(token,project):
    # Published Firebase certs + exact project audience and issuer. No service-account key needed.
    from google.oauth2 import id_token
    from google.auth.transport.requests import Request as GoogleRequest
    claims=id_token.verify_firebase_token(token,GoogleRequest(),audience=project)
    return validated_firebase_claims(claims,project)

def validated_firebase_claims(claims,project):
    now=int(time.time())
    if claims.get("iss")!="https://securetoken.google.com/"+project or claims.get("aud")!=project:
        raise ValueError("Incorrect Firebase project")
    uid=claims.get("sub")
    if not isinstance(uid,str) or not 1<=len(uid)<=128: raise ValueError("Invalid Firebase UID")
    if not isinstance(claims.get("auth_time"),int) or claims["auth_time"]>now+30 or now-claims["auth_time"]>600:
        raise ValueError("Recent authentication required")
    firebase=claims.get("firebase",{})
    provider=firebase.get("sign_in_provider")
    if provider not in ("google.com","password"): raise ValueError("Unsupported sign-in provider")
    if not claims.get("email") or claims.get("email_verified") is not True:
        raise HTTPException(403,"Verify your email before signing in.")
    email=str(claims["email"])[:254]
    google_sub=None
    if provider=="google.com":
        identities=firebase.get("identities",{}).get("google.com",[])
        if len(identities)==1 and isinstance(identities[0],str) and re.fullmatch(r"[0-9]{5,100}",identities[0]):
            google_sub=identities[0]
    picture=str(claims.get("picture",""))
    parsed=urllib.parse.urlparse(picture)
    if parsed.scheme!="https" or not (parsed.hostname or "").endswith(".googleusercontent.com"): picture=""
    return uid,email,google_sub,picture

def firebase_user(conn,project,uid,email,google_sub,picture):
    # Serialize linking by UID. Never join accounts based on an email address.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(project+":"+uid,))
    existing=conn.execute("SELECT user_id FROM firebase_accounts WHERE project_id=%s AND firebase_uid=%s",(project,uid)).fetchone()
    if existing:
        user_id=existing[0]
        conn.execute("UPDATE portfolio_users SET email=%s,picture=%s WHERE id=%s",(email,picture,user_id))
        return user_id
    existing_google=conn.execute("SELECT id FROM portfolio_users WHERE google_sub=%s",(google_sub,)).fetchone() if google_sub else None
    if existing_google:
        user_id=existing_google[0]
        linked=conn.execute("SELECT firebase_uid FROM firebase_accounts WHERE project_id=%s AND user_id=%s",(project,user_id)).fetchone()
        if linked: raise HTTPException(409,"This Google account is already linked. Use the original Firebase account.")
        conn.execute("UPDATE portfolio_users SET email=%s,picture=%s WHERE id=%s",(email,picture,user_id))
    else:
        user_id=conn.execute("INSERT INTO portfolio_users(google_sub,email,display_name,picture,nickname_confirmed) VALUES (%s,%s,'Player',%s,false) RETURNING id",("firebase:"+project+":"+uid,email,picture)).fetchone()[0]
    inserted=conn.execute("INSERT INTO firebase_accounts(project_id,firebase_uid,user_id) VALUES(%s,%s,%s) ON CONFLICT DO NOTHING RETURNING user_id",(project,uid,user_id)).fetchone()
    if not inserted: raise HTTPException(409,"Account linking conflict. Try again.")
    return user_id

@router.post("/auth/firebase/session",status_code=204)
def firebase_session(data:FirebaseSession,request:Request):
    from main import limit
    same_origin(request)
    limit(request,"firebase-session",10)
    cfg=firebase_config()
    if not cfg: raise HTTPException(503,"Firebase Authentication is not configured yet.")
    try:
        uid,email,google_sub,picture=verify_firebase_identity(data.id_token,cfg["projectId"])
    except HTTPException: raise
    except Exception as exc:
        log.warning("Firebase identity verification failed: %s",type(exc).__name__)
        raise HTTPException(401,"Could not verify Firebase login. Sign in again.")
    with db() as conn:
        user_id=firebase_user(conn,cfg["projectId"],uid,email,google_sub,picture)
        return player_session(request,user_id,conn,data.remember)

def score_session(request):
    return digest("rank-session:"+request.cookies.get(COOKIE,""))
@router.get("/api/me")
def me(request:Request):
    return {**profile(current(request)), "score_session":score_session(request)}
class Profile(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    name:str=Field(min_length=1,max_length=60)
    phone:str=Field(default="",max_length=30,pattern=r"^[0-9+() .-]*$")
@router.post("/api/me")
def update_profile(request:Request,data:Profile):
    if not data.name.strip() or any(ord(c)<32 or ord(c)==127 for c in data.name): raise HTTPException(422,"Enter a valid nickname")
    same_origin(request)
    user=current(request)
    with db() as conn:
        conn.execute("UPDATE portfolio_users SET display_name=%s,phone=%s,nickname_confirmed=true WHERE id=%s",(data.name,data.phone,user[0]))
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
    session:str|None=Field(default=None,max_length=64)
@router.get("/api/leaderboard/{game}")
def leaderboard(game:Game,request:Request,limit:int=Query(20,ge=1,le=50),offset:int=Query(0,ge=0,le=9223372036854775807)):
    user=current(request,False)
    uid=user[0] if user else None
    with db() as conn:
        rows=conn.execute("""WITH ranked AS (SELECT b.user_id,u.display_name,b.score,RANK() OVER(ORDER BY b.score DESC) AS rank FROM account_scores b JOIN portfolio_users u ON u.id=b.user_id WHERE b.game=%s) SELECT user_id,display_name,score,rank FROM ranked ORDER BY rank,user_id LIMIT %s OFFSET %s""",(game,limit+1,offset)).fetchall()
        own=conn.execute("""SELECT b.score,1+(SELECT count(*) FROM account_scores x WHERE x.game=b.game AND x.score>b.score) FROM account_scores b WHERE b.game=%s AND b.user_id=%s""",(game,uid)).fetchone() if user else None
    return {"game":game,"verified":False,"offset":offset,"next_offset":offset+limit if len(rows)>limit else None,"scores":[{"player":r[1],"score":r[2],"rank":r[3],"you":uid is not None and r[0]==uid} for r in rows[:limit]],"personal":({"score":own[0],"rank":own[1]} if own else None)}
@router.post("/api/leaderboard/{game}",status_code=201)
def score(game:Game,data:Score,request:Request):
    from main import limit
    same_origin(request)
    user=current(request)
    if len(user)>6 and not user[6]: raise HTTPException(403,"Choose your nickname before playing ranked games.")
    if data.session is not None and not secrets.compare_digest(data.session,score_session(request)):
        raise HTTPException(409,"Account changed. Restart the game to rank under your current account.")
    limit(request,"account-score",30)
    if game=="land-it-or-die" and data.score>100: raise HTTPException(422,"Landing score must be 0–100")
    with db() as conn:
        result=conn.execute("""INSERT INTO account_scores(game,user_id,score) VALUES (%s,%s,%s) ON CONFLICT(game,user_id) DO UPDATE SET score=GREATEST(account_scores.score,EXCLUDED.score) RETURNING score""",(game,user[0],data.score)).fetchone()
    return {"saved":True,"best":result[0],"verified":False}
