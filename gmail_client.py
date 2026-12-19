"""Explicit local OAuth setup; no send scope and no automatic consent."""
import argparse
import hashlib
import time
from contextlib import closing
import json
import os
import tempfile
from pathlib import Path
from gmail_tracking import MailTracker

SCOPES=["https://www.googleapis.com/auth/gmail.readonly"]

def service(root,authorize=False):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    root=Path(root)
    token=root/"gmail_token.json"
    if token.is_symlink() or (os.name == "posix" and token.exists() and token.stat().st_mode & 0o077):
        raise ValueError("Gmail token must be a private local file")
    creds=Credentials.from_authorized_user_file(str(token)) if token.exists() else None
    if creds and set(creds.scopes or [])!=set(SCOPES):
        raise ValueError("Token must have only Gmail read-only scope")
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not authorize:
            raise RuntimeError("Run explicit OAuth setup first")
        creds=InstalledAppFlow.from_client_secrets_file(str(root/"gmail_client.json"),SCOPES).run_local_server(port=0)
    if set(creds.granted_scopes or creds.scopes or [])!=set(SCOPES):
        raise ValueError("Unexpected OAuth scopes")
    fd,name=tempfile.mkstemp(prefix=".gmail-token-",dir=root)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            stream.write(creds.to_json())
        os.replace(name,token)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return build("gmail","v1",credentials=creds,cache_discovery=False)

FILTER = "{subject:application subject:interview subject:recruiter subject:follow-up}"

def sync(api,tracker,max_pages=5, *, query="newer_than:30d " + FILTER, page=None, checkpoint=None):
    if type(max_pages) is not int or not 1<=max_pages<=50:
        raise ValueError("Invalid page limit")
    added=0
    skipped=0
    seen={page}
    for _ in range(max_pages):
        result=api.users().messages().list(userId="me",q=query,maxResults=100,pageToken=page).execute()
        for item in result.get("messages",[]):
            if tracker.contains(item["id"]):
                skipped+=1
                continue
            msg=api.users().messages().get(userId="me",id=item["id"],format="metadata",metadataHeaders=["Subject"]).execute()
            added+=tracker.ingest(msg)
        page=result.get("nextPageToken")
        if page and page in seen:
            raise RuntimeError("Repeated Gmail page token")
        if checkpoint:
            checkpoint(page)
        if not page:
            break
        seen.add(page)
    return {"added":added,"skipped_existing":skipped,"truncated":bool(page),"summary":tracker.summary()}

def incremental(api, tracker, max_pages=5, *, restart=False, confirm_existing=False):
    """Checkpoint complete filtered pages only. Replayed messages deduplicate by id."""
    address = api.users().getProfile(userId="me").execute()["emailAddress"]
    owner = hashlib.sha256(address.strip().casefold().encode()).hexdigest()
    now = int(time.time())
    with closing(tracker.ledger.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS gmail_cursor(
            id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT, since INTEGER,
            until_ts INTEGER, page TEXT, revision INTEGER)""")
        if (not confirm_existing and not db.execute("SELECT 1 FROM gmail_cursor").fetchone()
                and db.execute("SELECT 1 FROM mail_events LIMIT 1").fetchone()):
            raise ValueError("Verify mailbox ownership before using --confirm-existing-mailbox")
        db.execute("INSERT OR IGNORE INTO gmail_cursor VALUES(1,?,?,NULL,NULL,0)",
                   (owner, now - 30 * 86400))
        account, since, until, page, revision = db.execute(
            "SELECT owner,since,until_ts,page,revision FROM gmail_cursor").fetchone()
        if account != owner:
            raise ValueError("Mailbox changed")
        if restart:
            page = None
        until = until or now
        if until <= since or until > now:
            raise ValueError("Check device clock")
        db.execute("UPDATE gmail_cursor SET until_ts=?, page=?, revision=revision+1", (until, page))
        revision += 1

    def checkpoint(token):
        nonlocal revision
        with closing(tracker.ledger.connect()) as db, db:
            updated = db.execute("""UPDATE gmail_cursor SET since=?, until_ts=?, page=?,
                revision=revision+1 WHERE revision=?""",
                (since if token else until - 3600, until if token else None, token, revision))
            if updated.rowcount != 1:
                raise RuntimeError("Concurrent Gmail sync")
            revision += 1

    return sync(api, tracker, max_pages, query=f"after:{since} before:{until} {FILTER}",
                page=page, checkpoint=checkpoint)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--authorize",action="store_true")
    p.add_argument("--confirm-existing-mailbox", action="store_true")
    p.add_argument("--restart-window", action="store_true")
    a=p.parse_args()
    root=Path(__file__).resolve().parent/"private"
    root.mkdir(mode=0o700, exist_ok=True)
    api=service(root,a.authorize)
    if a.authorize:
        print("Read-only OAuth configured")
    else:
        print(json.dumps(incremental(api,MailTracker(root/"jobs.sqlite"),restart=a.restart_window, confirm_existing=a.confirm_existing_mailbox),indent=2))
if __name__=="__main__":
    main()
