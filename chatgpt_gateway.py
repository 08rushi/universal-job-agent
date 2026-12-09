"""One-time synthetic challenge bridge; not an OpenAI API client."""
from contextlib import contextmanager
import argparse
import hashlib
import json
import secrets
import sqlite3
import time
from pathlib import Path

@contextmanager
def connect(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=15)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS cloud_probes (nonce TEXT PRIMARY KEY, expires INTEGER NOT NULL, accepted INTEGER)")
            yield db
    finally:
        db.close()

def issue(path):
    nonce=secrets.token_hex(24)
    with connect(path) as db:
        db.execute("INSERT INTO cloud_probes VALUES (?, ?, NULL)",(nonce,int(time.time())+600))
    return {"provider":"chatgpt","nonce":nonce,"task":"synthetic_probe","challenge":"Return connection ok and the exact nonce; no tools or candidate data."}

def accept(path,response):
    if not isinstance(response,dict) or set(response)!={"provider","nonce","connection"} or response["provider"]!="chatgpt" or response["connection"]!="ok" or not isinstance(response["nonce"],str):
        raise ValueError("Invalid probe response")
    now=int(time.time())
    with connect(path) as db:
        cursor=db.execute("UPDATE cloud_probes SET accepted=? WHERE nonce=? AND accepted IS NULL AND expires>=?",(now,response["nonce"],now))
        if cursor.rowcount!=1:
            raise ValueError("Unknown, expired or replayed challenge")
    return {"provider":"chatgpt","answer":{"connection":"ok"},"verification":"challenge_roundtrip_only","cloud_execution_verified":False,"receipt":hashlib.sha256(response["nonce"].encode()).hexdigest()}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default="private/cloud_probes.sqlite")
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("issue")
    receive=sub.add_parser("accept")
    receive.add_argument("response")
    args=parser.parse_args()
    print(json.dumps(issue(args.db) if args.action=="issue" else accept(args.db,json.loads(args.response))))

if __name__=="__main__":
    main()
