"""Synthetic Antigravity connectivity probe using authenticated account CLI."""
import json
import re
import os
from pathlib import Path
import subprocess
import tempfile

def generate(prompt,run=subprocess.run):
    if run is subprocess.run:
        from coordination import require_attempt
        require_attempt("antigravity")
    exe=Path(os.environ["LOCALAPPDATA"])/"agy"/"bin"/"agy.exe"
    env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","PATHEXT","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA","HOMEDRIVE","HOMEPATH","USERNAME","COMSPEC"}}
    args=[str(exe),"--sandbox","--disable-slash-commands",
          "--model","gemini-4-hydrogen-low","--output-format","json",
          "--print-timeout","90s","--print",
          prompt]
    with tempfile.TemporaryDirectory(prefix="job-agent-probe-") as cwd:
        result=run(args,cwd=cwd,env=env,capture_output=True,text=True,encoding="utf-8",timeout=120,check=False)
    if result.returncode:
        raise RuntimeError("Antigravity CLI failed")
    data=json.loads(result.stdout)
    if data.get("status")!="SUCCESS":
        raise RuntimeError("Antigravity probe failed")
    return {"provider":"antigravity","model":"gemini-4-hydrogen-low","answer":parse_response(data["response"]),"usage":data.get("usage",{})}

def parse_response(raw):
    if not isinstance(raw,str):
        raise ValueError("Expected response text")
    raw=raw.strip()
    fenced=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",raw,re.DOTALL|re.IGNORECASE)
    return json.loads(fenced.group(1) if fenced else raw)

def probe(run=subprocess.run):
    result=generate('Do not use tools or inspect files. Respond only with the JSON object {"connection":"ok"}.',run)
    if result["answer"]!={"connection":"ok"}:
        raise RuntimeError("Antigravity probe failed")
    return result

if __name__=="__main__":
    from coordination import Coordinator
    print(json.dumps(Coordinator("private/provider_runs.sqlite").run("antigravity",probe)))
