"""Mock DB and provider tests; no live credentials or mail are used."""
import unittest, os
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
import main, accounts
ORIGIN="https://tahirportfolio.com"
USER=(7,"Tahir","tahir@example.com","","")
class ApiTests(unittest.TestCase):
    def setUp(self):
        main.visits.clear()
        self.conn=MagicMock()
        self.conn.__enter__.return_value=self.conn
        self.conn.execute.return_value.fetchone.return_value=(42,)
        self.conn.execute.return_value.fetchall.return_value=[(7,"Tahir",42,1)]
        self.patcher=patch("main.connect",return_value=self.conn)
        self.patcher.start()
        self.client=TestClient(main.app,headers={"Origin":ORIGIN},follow_redirects=False)
    def tearDown(self):
        self.client.close()
        self.patcher.stop()
    def test_gate(self):
        self.assertEqual(self.client.get("/auth/check").status_code,303)
        self.assertEqual(self.client.get("/api/me").status_code,401)
        self.assertEqual(self.client.get("/api/leaderboard/blockcraft").status_code,200)
        self.assertIsNone(self.client.get("/api/leaderboard/blockcraft").json()["personal"])
        self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"score":42}).status_code,401)
    @patch("accounts.current",return_value=USER)
    def test_account_scoring(self,_):
        self.conn.execute.return_value.fetchone.return_value=(42,1)
        for game in ("blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock"):
            r=self.client.post("/api/leaderboard/"+game,json={"score":42})
            self.assertEqual(r.status_code,201)
            self.assertEqual(self.conn.execute.call_args.args[1],(game,7,42))
            self.assertIn("GREATEST",self.conn.execute.call_args.args[0])
            r=self.client.get("/api/leaderboard/"+game)
            self.assertEqual(r.json()["scores"][0]["rank"],1)
            self.assertNotIn("email",r.json()["scores"][0])
        self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"player":"Imposter","score":42}).status_code,422)
        self.assertEqual(self.client.post("/api/leaderboard/land-it-or-die",json={"score":101}).status_code,422)
        self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"score":42},headers={"Origin":"https://evil.example"}).status_code,403)
    @patch("accounts.current",return_value=USER)
    def test_profile(self,_):
        self.assertEqual(self.client.get("/api/me").json()["email"],USER[2])
        self.assertEqual(self.client.post("/api/me",json={"name":"Pilot","phone":""}).status_code,200)
    @patch("main.current",return_value=USER)
    def test_formsubmit(self,_):
        with patch("main.urllib.request.urlopen") as upstream:
            upstream.return_value.__enter__.return_value.read.return_value=b'{"success":"true"}'
            r=self.client.post("/api/formsubmit",json={"name":"Test","email":"test@example.com","subject":"Test","message":"Hello"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(upstream.call_args.args[0].full_url,main.FORMSUBMIT_URL)
    def test_oauth_start(self):
        with patch.dict(os.environ,{"GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"test-secret"}):
            r=self.client.get("/auth/google")
            self.assertEqual(r.status_code,303)
            self.assertTrue(r.headers["location"].startswith("https://accounts.google.com/"))
            self.assertIn("code_challenge_method=S256",r.headers["location"])
            self.assertIn("HttpOnly",r.headers["set-cookie"])
            self.assertEqual(self.client.get("/auth/callback?code=x&state=wrong").headers["location"],"/login.html?error=session")
    def test_local_password(self):
        salt=b"test-salt-123456"
        key=accounts.derive_password("my unique test phrase",salt)
        self.assertEqual(key,accounts.derive_password("my unique test phrase",salt))
        self.assertNotEqual(key,accounts.derive_password("another test phrase!",salt))
    def test_local_login(self):
        data={"username":"Player01","password":"my unique test phrase"}
        salt=b"test-salt-123456"
        key=accounts.derive_password(data["password"],salt)
        self.conn.execute.return_value.fetchone.return_value=(7,salt,key)
        result=self.client.post("/auth/local/login",json=data)
        self.assertEqual(result.status_code,204)
        self.assertIn("HttpOnly",result.headers["set-cookie"])
        self.assertIn("Secure",result.headers["set-cookie"])
        self.assertEqual(self.client.post("/auth/local/login",json={**data,"password":"incorrect passphrase"}).status_code,401)
        self.assertEqual(self.client.post("/auth/local/login",json=data,headers={"Origin":"https://evil.example"}).status_code,403)
    def test_local_register(self):
        data={"username":"Player01","password":"my unique test phrase","name":"Pilot"}
        self.conn.execute.return_value.fetchone.return_value=(7,)
        result=self.client.post("/auth/local/register",json=data)
        self.assertEqual(result.status_code,204)
        self.assertNotIn(data["password"],str(self.conn.execute.call_args_list))
        self.assertEqual(self.client.post("/auth/local/register",json={**data,"password":"short"}).status_code,422)
    def test_google_failure_types(self):
        self.assertEqual(self.client.get("/auth/callback?error=access_denied").headers["location"],"/login.html?error=cancelled")
        with patch.dict(os.environ,{"GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"test-secret"}):
            self.client.cookies.set("tahir_oauth","state",domain="testserver.local")
            self.conn.execute.return_value.fetchone.return_value=("nonce","verifier")
            with patch("accounts.exchange",side_effect=TimeoutError()):
                r=self.client.get("/auth/callback?code=x&state=state")
                self.assertEqual(r.headers["location"],"/login.html?error=network")
    def test_email_registration(self):
        self.conn.execute.return_value.fetchone.return_value=(7,)
        result=self.client.post("/auth/local/register",json={"username":"Player@Example.com","password":"my unique test phrase","name":"Pilot"})
        self.assertEqual(result.status_code,204)
        self.assertIn("player@example.com",str(self.conn.execute.call_args_list))
        self.assertEqual(self.client.post("/auth/local/register",json={"username":"not@valid","password":"my unique test phrase","name":"Pilot"}).status_code,422)
    @patch("accounts.current",return_value=USER)
    def test_session_switch_rejected(self,_):
        result=self.client.post("/api/leaderboard/blockcraft",json={"score":42,"session":"wrong"})
        self.assertEqual(result.status_code,409)
    @patch("accounts.current",return_value=(7,"Player","test@example.com","","",True,False))
    def test_nickname_required(self,_):
        self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"score":42}).status_code,403)
        self.assertFalse(self.client.get("/api/me").json()["nickname_confirmed"])
        self.assertEqual(self.client.post("/api/me",json={"name":"SkyPilot","phone":""}).status_code,200)
    def test_shorter_password_registration(self):
        self.conn.execute.return_value.fetchone.return_value=(7,)
        self.assertEqual(self.client.post("/auth/local/register",json={"username":"pilot@example.com","password":"Beam9sky","name":"Pilot"}).status_code,204)
        self.assertEqual(self.client.post("/auth/local/register",json={"username":"pilot2@example.com","password":"x","name":"Pilot"}).status_code,422)
    def test_oauth_provider_diagnostics(self):
        from io import BytesIO
        from urllib.error import HTTPError
        with patch.dict(os.environ,{"GOOGLE_CLIENT_ID":"test-client","GOOGLE_CLIENT_SECRET":"test-secret"}):
            for error,expected in [("invalid_client","google-client"),("invalid_grant","google-grant"),("redirect_uri_mismatch","google-redirect"),("unrecognized-secret-value","exchange")]:
                self.client.cookies.set("tahir_oauth","state",domain="testserver.local")
                self.conn.execute.return_value.fetchone.return_value=("nonce","verifier")
                exc=HTTPError("https://oauth2.googleapis.com/token",400,"Bad request",{},BytesIO(("{\"error\":\""+error+"\"}").encode()))
                with patch("accounts.exchange",side_effect=exc):
                    r=self.client.get("/auth/callback?code=x&state=state")
                    self.assertEqual(r.headers["location"],"/login.html?error="+expected)
    def test_firebase_config_and_session(self):
        env={"FIREBASE_API_KEY":"example-key","FIREBASE_AUTH_DOMAIN":"example.firebaseapp.com","FIREBASE_PROJECT_ID":"example","FIREBASE_APP_ID":"1:123:web:abc"}
        with patch.dict(os.environ,env):
            cfg=self.client.get("/auth/firebase/config")
            self.assertEqual(cfg.status_code,200)
            self.assertEqual(cfg.json()["projectId"],"example")
            self.assertNotIn("client_secret",cfg.json())
            with patch("accounts.verify_firebase_identity",return_value=("uid","player@example.com",None,"")),patch("accounts.firebase_user",return_value=7):
                r=self.client.post("/auth/firebase/session",json={"id_token":"fake-token-for-testing-only"})
                self.assertEqual(r.status_code,204)
                self.assertIn("HttpOnly",r.headers["set-cookie"])
                self.assertIn("Secure",r.headers["set-cookie"])
            with patch("accounts.verify_firebase_identity",side_effect=ValueError("Rejected")):
                self.assertEqual(self.client.post("/auth/firebase/session",json={"id_token":"fake-token-for-testing-only"}).status_code,401)
            self.assertEqual(self.client.post("/auth/firebase/session",json={"id_token":"fake-token-for-testing-only"},headers={"Origin":"https://evil.example"}).status_code,403)
    def test_remembered_session_lifetime_and_logout(self):
        env={"FIREBASE_API_KEY":"example-key","FIREBASE_AUTH_DOMAIN":"example.firebaseapp.com","FIREBASE_PROJECT_ID":"example","FIREBASE_APP_ID":"1:123:web:abc"}
        with patch.dict(os.environ,env),patch("accounts.verify_firebase_identity",return_value=("uid","player@example.com",None,"")),patch("accounts.firebase_user",return_value=7):
            for remember,seconds in ((False,86400),(True,604800)):
                self.conn.reset_mock()
                r=self.client.post("/auth/firebase/session",json={"id_token":"fake-token-for-testing-only","remember":remember})
                self.assertEqual(r.status_code,204)
                cookie=r.headers["set-cookie"]
                self.assertIn("HttpOnly",cookie)
                self.assertIn("Secure",cookie)
                if remember:self.assertIn("Max-Age=604800",cookie)
                else:self.assertNotIn("Max-Age",cookie)
                insert=[c for c in self.conn.execute.call_args_list if "INSERT INTO portfolio_sessions" in c.args[0]][0]
                self.assertEqual(insert.args[1][1:],(7,seconds))
                self.assertNotIn("fake-token",str(insert.args[1]))
            r=self.client.post("/auth/logout",headers={"Cookie":cookie.split(";",1)[0]})
            self.assertEqual(r.status_code,204)
            self.assertIn("Max-Age=0",r.headers["set-cookie"])
            self.assertTrue(any("DELETE FROM portfolio_sessions WHERE token_hash" in c.args[0] for c in self.conn.execute.call_args_list))
    def test_firebase_claims(self):
        import time
        from fastapi import HTTPException
        claims={"iss":"https://securetoken.google.com/example","aud":"example","sub":"uid","auth_time":int(time.time()),"email":"player@example.com","email_verified":True,"firebase":{"sign_in_provider":"google.com","identities":{"google.com":["123456789012345678901"]}}}
        self.assertEqual(accounts.validated_firebase_claims(claims,"example")[2],"123456789012345678901")
        with self.assertRaises(ValueError): accounts.validated_firebase_claims(claims,"other")
        with self.assertRaises(HTTPException): accounts.validated_firebase_claims({**claims,"email_verified":False},"example")
        with self.assertRaises(ValueError): accounts.validated_firebase_claims({**claims,"auth_time":int(time.time())-1000},"example")
        self.assertIsNone(accounts.validated_firebase_claims({**claims,"firebase":{"sign_in_provider":"password","identities":{"google.com":["123456789012345678901"]}}},"example")[2])
    def test_firebase_google_migration(self):
        self.conn.execute.return_value.fetchone.side_effect=[None,(7,),None,(7,)]
        self.assertEqual(accounts.firebase_user(self.conn,"example","uid","player@example.com","123456789012345678901",""),7)
        self.assertTrue(any("WHERE google_sub=%s" in x.args[0] for x in self.conn.execute.call_args_list))
        self.assertFalse(any("WHERE email=%s" in x.args[0] for x in self.conn.execute.call_args_list))
if __name__=="__main__": unittest.main()


class SharedLeaderboardPaginationTests(unittest.TestCase):
    """Exercise the actual rank query against an isolated SQL database.
    SQLite supports the same ranking/window and pagination operators; VPS stage
    testing is still required for PostgreSQL itself.
    """
    def test_all_pages_shared_between_accounts_and_guest(self):
        import sqlite3
        class Adapter:
            def __init__(self):
                self.db=sqlite3.connect(":memory:",check_same_thread=False)
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def execute(self,sql,args=()): return self.db.execute(sql.replace("%s","?"),args)
        conn=Adapter()
        conn.db.executescript("CREATE TABLE portfolio_users(id INTEGER PRIMARY KEY,display_name TEXT); CREATE TABLE account_scores(game TEXT,user_id INTEGER,score INTEGER);")
        games=("blockcraft","land-it-or-die","castle-tower-fight","mathnova","chopper","neon-rainbow-clock")
        conn.db.executemany("INSERT INTO portfolio_users VALUES (?,?)",[(i,"Pilot "+str(i)) for i in range(1,124)])
        conn.db.executemany("INSERT INTO account_scores VALUES (?,?,?)",[(game,i,(124-i)//2) for game in games for i in range(1,124)])
        conn.db.commit()
        client=TestClient(main.app,follow_redirects=False)
        try:
            with patch("main.connect",return_value=conn):
                for game in games:
                    canonical=None
                    for uid in (None,1,123):
                        viewer=(uid,"Pilot "+str(uid),"", "", "") if uid else None
                        with patch("accounts.current",return_value=viewer):
                            offset=0;rows=[];own=None
                            while offset is not None:
                                r=client.get(f"/api/leaderboard/{game}?limit=50&offset={offset}")
                                self.assertEqual(r.status_code,200)
                                d=r.json();rows+=d["scores"];own=d["personal"];offset=d["next_offset"]
                            self.assertEqual(len(rows),123)
                            self.assertEqual(len({row["player"] for row in rows}),123)
                            normalized=[(r["player"],r["score"],r["rank"]) for r in rows]
                            if canonical is None:canonical=normalized
                            else:self.assertEqual(canonical,normalized)
                            self.assertEqual([r["player"] for r in rows if r["you"]],["Pilot "+str(uid)] if uid else [])
                            if uid:self.assertEqual(own["rank"],next(r["rank"] for r in rows if r["you"]))
                            else:self.assertIsNone(own)
        finally:
            client.close();conn.db.close()
