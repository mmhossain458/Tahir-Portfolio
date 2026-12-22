"""Deliver stored contact messages using server-side SMTP credentials.
Retries use a persistent database outbox; rare duplicate email after a crash is possible.
"""
import os, smtplib, ssl, time, logging
from email.message import EmailMessage
from main import connect

logging.basicConfig(level=logging.INFO)
def deliver(row):
    ident,name,email,subject,message=row
    msg=EmailMessage()
    msg["From"]=os.environ["SMTP_FROM"]
    msg["To"]=os.environ["CONTACT_TO"]
    msg["Reply-To"]=email
    msg["Subject"]="Tahir Portfolio contact #"+str(ident)
    msg.set_content(f"Name: {name}\nEmail: {email}\nTopic: {subject}\n\n{message}")
    with smtplib.SMTP_SSL(os.environ["SMTP_HOST"],int(os.getenv("SMTP_PORT","465")),context=ssl.create_default_context(),timeout=15) as smtp:
        smtp.login(os.environ["SMTP_USER"],os.environ["SMTP_PASSWORD"])
        smtp.send_message(msg)

def work():
    with connect() as conn:
        row=conn.execute("SELECT id,name,email,subject,message FROM messages WHERE emailed_at IS NULL AND next_attempt<=now() ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED").fetchone()
        if not row: return False
        try:
            deliver(row)
        except Exception:
            logging.warning("Email delivery failed for message id=%s; will retry.",row[0])
            conn.execute("UPDATE messages SET attempts=attempts+1,next_attempt=now()+interval '5 minutes' WHERE id=%s",(row[0],))
        else:
            conn.execute("UPDATE messages SET emailed_at=now(),attempts=attempts+1 WHERE id=%s",(row[0],))
        return True

if __name__=="__main__":
    while True:
        try:
            if not work(): time.sleep(5)
        except Exception:
            logging.warning("Outbox unavailable; retrying.")
            time.sleep(10)
