"""Test the durable submission API and FormSubmit delivery status, without sending email."""
import json, socket, unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4
from urllib.error import URLError,HTTPError
from fastapi.testclient import TestClient
import main,formsubmit_queue

class ContactQueueTests(unittest.TestCase):
    def setUp(self):
        main.visits.clear()
        self.conn=MagicMock();self.conn.__enter__.return_value=self.conn
        self.client=TestClient(main.app,headers={"Origin":"https://tahirportfolio.com"})
        self.data={"receipt":str(uuid4()),"name":"Test","email":"example@example.com","subject":"Feedback","message":"Mock only"}
        self.fields=tuple(self.data[k] for k in ("name","email","subject","message"))
    def tearDown(self):self.client.close()
    def test_new_and_idempotent_retry(self):
        with patch("main.connect",return_value=self.conn),patch("formsubmit_queue.submit") as upstream:
            self.conn.execute.return_value.fetchone.side_effect=[None,(*self.fields,"queued"),(*self.fields,"queued")]
            first=self.client.post("/api/contact/submit",json=self.data)
            self.assertEqual(first.status_code,202);self.assertTrue(first.json()["saved"])
            second=self.client.post("/api/contact/submit",json=self.data)
            self.assertEqual(second.json(),first.json())
            calls=[c for c in self.conn.execute.call_args_list if "INSERT INTO formsubmit_outbox" in c.args[0]]
            self.assertEqual(len(calls),1);upstream.assert_not_called()
    def test_receipt_cannot_replace_other_message(self):
        self.conn.execute.return_value.fetchone.return_value=(*self.fields,"queued")
        with patch("main.connect",return_value=self.conn):
            r=self.client.post("/api/contact/submit",json={**self.data,"message":"Different"})
            self.assertEqual(r.status_code,409)
    def test_origin_and_honeypot(self):
        self.assertEqual(self.client.post("/api/contact/submit",json=self.data,headers={"Origin":"https://other.invalid"}).status_code,403)
        self.assertEqual(self.client.post("/api/contact/submit",json={**self.data,"website":"spam"}).status_code,400)
    def test_status_reveals_only_state(self):
        self.conn.execute.return_value.fetchone.return_value=("accepted",)
        with patch("main.connect",return_value=self.conn):
            self.assertEqual(self.client.get("/api/contact/status/"+self.data["receipt"]).json(),{"saved":True,"state":"accepted"})
    def test_provider_outcomes(self):
        row=(self.data["receipt"],*self.fields,1)
        with patch("formsubmit_queue.urllib.request.urlopen") as upstream:
            mock=upstream.return_value.__enter__.return_value
            mock.read.return_value=b'{"success":"true"}'
            self.assertEqual(formsubmit_queue.submit(row),"accepted")
            self.assertEqual(upstream.call_args.args[0].full_url,formsubmit_queue.URL)
            self.assertEqual(json.loads(upstream.call_args.args[0].data)["reference"],self.data["receipt"])
            mock.read.return_value=b'{"success":"true","message":"Please activate your form"}'
            self.assertEqual(formsubmit_queue.submit(row),"needs_activation")
            upstream.side_effect=TimeoutError()
            self.assertEqual(formsubmit_queue.submit(row),"unconfirmed")
            upstream.side_effect=URLError(socket.gaierror())
            self.assertEqual(formsubmit_queue.submit(row),"retry")
            upstream.side_effect=HTTPError("https://example.invalid",429,"rate limit",{},None)
            self.assertEqual(formsubmit_queue.submit(row),"retry")
    def test_worker_keeps_ambiguous_messages_without_resending(self):
        row=(self.data["receipt"],*self.fields,1)
        self.conn.execute.return_value.fetchone.return_value=row
        with patch("formsubmit_queue.submit",return_value="unconfirmed") as submit:
            self.assertTrue(formsubmit_queue.process_one(lambda:self.conn))
            self.assertEqual(submit.call_count,1)
            self.assertEqual(self.conn.execute.call_args.args[1],("unconfirmed",row[0]))
