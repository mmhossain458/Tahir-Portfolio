"""Owner-only console tool. Run via docker compose exec api; no public inbox."""
import argparse
from uuid import UUID
from main import connect

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    listing=sub.add_parser("list");listing.add_argument("--limit",type=int,default=30)
    show=sub.add_parser("show");show.add_argument("receipt",type=UUID)
    retry=sub.add_parser("retry");retry.add_argument("receipt",type=UUID);retry.add_argument("--checked-inbox",action="store_true",required=True)
    args=p.parse_args()
    with connect() as conn:
        if args.cmd=="list":
            for row in conn.execute("SELECT receipt,state,created_at,attempts FROM formsubmit_outbox ORDER BY created_at DESC LIMIT %s",(max(1,min(args.limit,200)),)):
                print(*row,sep=" | ")
        elif args.cmd=="show":
            row=conn.execute("SELECT receipt,state,name,email,subject,message FROM formsubmit_outbox WHERE receipt=%s",(args.receipt,)).fetchone()
            if not row:raise SystemExit("No such message.")
            for key,value in zip(("Reference","State","Name","Email","Subject","Message"),row):print(f"{key}: {value}")
        else:
            row=conn.execute("""UPDATE formsubmit_outbox SET state='queued',attempts=0,next_attempt=now(),updated_at=now()
                WHERE receipt=%s AND state IN ('unconfirmed','rejected','needs_activation') RETURNING receipt""",(args.receipt,)).fetchone()
            if not row:raise SystemExit("Not found or not eligible for manual retry.")
            print("Queued for retry.")
if __name__=="__main__":main()
