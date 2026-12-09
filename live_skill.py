"""Explicit synthetic skill execution, bounded retries, no candidate data."""
import argparse
import json
import re
import subprocess
import time
from skill_execution import prompt,validate
from coordination import Coordinator
from antigravity_gateway import generate,parse_response

def gemini_skill(call=None,sleep=time.sleep,coordinator=None,fixture=None):
    if call is None:
        coordinator=coordinator or Coordinator("private/provider_runs.sqlite")
        from ai_gateway import gemini
        schema={"type":"OBJECT","properties":{k:{"type":"ARRAY","items":{"type":"STRING"}} for k in ("matched","missing")},"required":["matched","missing"]}
        call=lambda text:gemini(text,schema=schema)
    request=prompt(fixture)
    def operation():
        response=call(request)
        return {**validate("gemini",response["answer"],fixture),"usage":response.get("usage",{})}
    for attempt in range(2):
        try:
            return coordinator.execute_attempt("gemini",operation) if coordinator else operation()
        except TimeoutError:
            if attempt:
                raise
            sleep(2)

def antigravity_skill(run=None,coordinator=None,fixture=None):
    if run is None:
        run=subprocess.run
        coordinator=coordinator or Coordinator("private/provider_runs.sqlite")
    prompt(fixture)
    operation=lambda:_antigravity_skill(run,fixture)
    return coordinator.execute_attempt("antigravity",operation) if coordinator else operation()

def _antigravity_skill(run,fixture):
    data=generate(prompt(fixture),run)
    return {**validate("antigravity",data["answer"],fixture),"usage":data.get("usage",{})}

def safe_error(exc):
    message=str(exc)
    if re.fullmatch(r"Gemini HTTP [0-9]{3}",message) or message in {"Incomplete model response","Confirm a free-tier-only project before enabling Gemini","Gemini key and verified free-tier model required","Antigravity skill failed","Invalid response schema","Incorrect skill evidence","Unknown provider","Provider daily attempt budget exhausted"}:
        return message
    if isinstance(exc,json.JSONDecodeError):
        return "Invalid JSON at character "+str(exc.pos)
    return type(exc).__name__

def main():
    p=argparse.ArgumentParser()
    p.add_argument("provider",choices=["gemini","antigravity","chatgpt"])
    p.add_argument("--response")
    a=p.parse_args()
    try:
        if a.provider=="chatgpt":
            result=validate("chatgpt",json.loads(a.response or "null"))
            result["transport"]="interactive_unverified_origin"
        else:
            result=(gemini_skill if a.provider=="gemini" else antigravity_skill)()
            result["transport"]="live"
        print(json.dumps(result))
    except Exception as exc:
        print(json.dumps({"provider":a.provider,"state":"failed","error_type":type(exc).__name__,"diagnostic":safe_error(exc)}))
        raise SystemExit(1)

if __name__=="__main__":
    main()
