"""Explicit local OAuth setup; no send scope and no automatic consent."""
import argparse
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

def sync(api,tracker,max_pages=5):
    if type(max_pages) is not int or not 1<=max_pages<=50:
        raise ValueError("Invalid page limit")
    page=None
    added=0
    skipped=0
    seen=set()
    for _ in range(max_pages):
        result=api.users().messages().list(userId="me",q="newer_than:30d {subject:application subject:interview subject:recruiter subject:follow-up}",maxResults=100,pageToken=page).execute()
        for item in result.get("messages",[]):
            if tracker.contains(item["id"]):
                skipped+=1
                continue
            msg=api.users().messages().get(userId="me",id=item["id"],format="metadata",metadataHeaders=["Subject"]).execute()
            added+=tracker.ingest(msg)
        page=result.get("nextPageToken")
        if not page:
            break
        if page in seen:
            raise RuntimeError("Repeated Gmail page token")
        seen.add(page)
    return {"added":added,"skipped_existing":skipped,"truncated":bool(page),"summary":tracker.summary()}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--authorize",action="store_true")
    a=p.parse_args()
    root=Path(__file__).resolve().parent/"private"
    root.mkdir(exist_ok=True)
    api=service(root,a.authorize)
    if a.authorize:
        print("Read-only OAuth configured")
    else:
        print(json.dumps(sync(api,MailTracker(root/"jobs.sqlite")),indent=2))
if __name__=="__main__":
    main()
