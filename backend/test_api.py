"""Local API tests with a simulated database; no real PostgreSQL claimed."""
import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone
from fastapi.testclient import TestClient
import main

class ApiTests(unittest.TestCase):
    def setUp(self):
        main.visits.clear()
        self.conn=MagicMock()
        self.conn.__enter__.return_value=self.conn
        self.conn.execute.return_value.fetchone.return_value=(1,)
        self.conn.execute.return_value.fetchall.return_value=[("Player1",42,datetime.now(timezone.utc))]
        self.patcher=patch("main.connect",return_value=self.conn)
        self.patcher.start()
        self.client=TestClient(main.app)

    def tearDown(self):
        self.client.close()
        self.patcher.stop()
        
    def test_contact(self):
        data={"name":"Test","email":"test@example.com","subject":"General","message":"Hello"}
        r=self.client.post("/api/contact",json=data)
        self.assertEqual(r.status_code,201)
        self.assertTrue(r.json()["saved"])
        self.assertIn("%s",self.conn.execute.call_args.args[0])
        self.assertEqual(self.client.post("/api/contact",json={**data,"email":"bad"}).status_code,422)
        self.assertEqual(self.client.post("/api/contact",json={**data,"website":"bot"}).status_code,400)

    def test_scores(self):
        r=self.client.post("/api/leaderboard/land-it-or-die",json={"player":"Player1","score":42})
        self.assertEqual(r.status_code,201)
        self.assertFalse(r.json()["verified"])
        self.assertEqual(self.client.post("/api/leaderboard/land-it-or-die",json={"player":"P","score":-1}).status_code,422)
        self.assertEqual(self.client.get("/api/leaderboard/land-it-or-die").json()["scores"][0]["score"],42)
        self.assertEqual(self.client.get("/api/leaderboard/unknown").status_code,422)
        self.assertEqual(self.client.post("/api/leaderboard/land-it-or-die",json={"player":"P","score":101}).status_code,422)

    def test_rate_limit(self):
        for i in range(10):
            self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"player":"P","score":i}).status_code,201)
        self.assertEqual(self.client.post("/api/leaderboard/blockcraft",json={"player":"P","score":99}).status_code,429)

if __name__=="__main__":
    unittest.main()
