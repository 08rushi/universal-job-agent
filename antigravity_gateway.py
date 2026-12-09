"""Synthetic Antigravity connectivity probe using authenticated account CLI."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

def probe(run=subprocess.run):
    exe=Path(os.environ["LOCALAPPDATA"])/"agy"/"bin"/"agy.exe"
    env={k:v for k,v in os.environ.items() if k.upper() not in {"GEMINI_API_KEY","GOOGLE_API_KEY","OPENAI_API_KEY"}}
    args=[str(exe),"--sandbox","--disable-slash-commands",
          "--model","gemini-4-hydrogen-low","--output-format","json",
          "--print-timeout","90s","--print",
          'Do not use tools or inspect files. Respond only with the JSON object {"connection":"ok"}.' ]
    with tempfile.TemporaryDirectory(prefix="job-agent-probe-") as cwd:
        result=run(args,cwd=cwd,env=env,capture_output=True,text=True,encoding="utf-8",timeout=120,check=False)
    if result.returncode:
        raise RuntimeError("Antigravity CLI failed")
    data=json.loads(result.stdout)
    if data.get("status")!="SUCCESS" or json.loads(data["response"])!={"connection":"ok"}:
        raise RuntimeError("Antigravity probe failed")
    return {"provider":"antigravity","model":"gemini-4-hydrogen-low","answer":{"connection":"ok"},"usage":data.get("usage",{})}

if __name__=="__main__":
    print(json.dumps(probe()))
