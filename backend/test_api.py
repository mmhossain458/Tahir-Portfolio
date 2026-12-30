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
        self.assertEqual(self.client.get("/api/leaderboard/blockcraft").status_code,401)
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
            self.assertEqual(self.client.get("/auth/callback?code=x&state=wrong").headers["location"],"/login.html?error=login")
if __name__=="__main__": unittest.main()
