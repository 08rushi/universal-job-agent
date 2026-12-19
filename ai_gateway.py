"""Real Gemini transport; fail closed until free-tier configuration is confirmed."""
import argparse
from contextvars import ContextVar

import json
import os
import re
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError

scheduled_credentials = ContextVar('scheduled_credentials', default=None)

class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def gemini(prompt, transport=None, schema=None):
    if not isinstance(prompt,str) or not prompt.strip() or len(prompt)>50000:
        raise ValueError("Invalid provider prompt")
    if transport is None:
        from coordination import require_attempt
        require_attempt("gemini")
        transport=build_opener(NoRedirects()).open
    credentials = scheduled_credentials.get()
    if credentials is None:
        credentials = os.environ
    if credentials.get("JOB_AGENT_GEMINI_FREE_TIER") != "confirmed":
        raise RuntimeError("Confirm a free-tier-only project before enabling Gemini")
    key = credentials.get("GEMINI_API_KEY")
    model = credentials.get("JOB_AGENT_GEMINI_MODEL", "")
    if not key or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", model):
        raise RuntimeError("Gemini key and verified free-tier model required")
    body = {"contents":[{"parts":[{"text":prompt}]}],
            "generationConfig":{"maxOutputTokens":512,"responseMimeType":"application/json"}}
    if schema is not None:
        body["generationConfig"]["responseSchema"]=schema
    req = Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",
                  data=json.dumps(body).encode(), headers={"Content-Type":"application/json","x-goog-api-key":key},method="POST")
    try:
        with transport(req,timeout=30) as response:
            raw=response.read(2_000_001)
            if len(raw)>2_000_000:
                raise ValueError("Provider response too large")
            result=json.loads(raw)
    except HTTPError as exc:
        raise RuntimeError("Gemini HTTP "+str(exc.code)) from None
    if not isinstance(result,dict) or not isinstance(result.get("candidates"),list) or not result["candidates"] or not isinstance(result["candidates"][0],dict):
        raise ValueError("Invalid provider response")
    candidate=result["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        raise RuntimeError("Incomplete model response")
    answer=json.loads("".join(p.get("text","") for p in candidate["content"]["parts"] if not p.get("thought")))
    return {"provider":"gemini","model":model,"answer":answer,"usage":result.get("usageMetadata",{})}

def probe():
    result=gemini('Return JSON with exactly one field: {"connection":"ok"}.')
    if result["answer"] != {"connection":"ok"}:
        raise RuntimeError("Unexpected probe response")
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--probe",action="store_true",required=True)
    parser.parse_args()
    from coordination import Coordinator
    print(json.dumps(Coordinator().run("gemini",probe)))

if __name__=="__main__":
    main()
