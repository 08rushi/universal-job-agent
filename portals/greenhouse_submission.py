"""Employer-authorized API request builder. No network execution."""
import base64
import json
from pathlib import Path
from hashlib import sha256
from urllib.request import Request
from portals.adapters import greenhouse_endpoint
from resume_attachment import prepare_attachment

def build_request(url,*,authorized_board,api_key,answers,resume,attachment_policy,reviewed_fields):
    endpoint=greenhouse_endpoint(url).split("?")[0]
    board=endpoint.split("/")[-3]
    if board!=authorized_board or not isinstance(api_key,str) or not api_key.strip() or ":" in api_key or any(c.isspace() for c in api_key):
        raise ValueError("Employer-issued board credential required")
    if not isinstance(reviewed_fields,(list,tuple)) or not set(reviewed_fields)<= {"first_name","last_name","email","phone"}:
        raise ValueError("Unsupported application questions require review")
    required={"first_name","last_name","email"}
    if not required<=set(reviewed_fields) or set(answers)-set(reviewed_fields):
        raise ValueError("Reviewed field mismatch")
    if any(not isinstance(answers.get(k),str) or not answers[k].strip() or len(answers[k])>255 for k in required):
        raise ValueError("Missing required candidate fields")
    if any(not isinstance(v,str) or len(v)>255 for v in answers.values()):
        raise ValueError("Invalid candidate field")
    attachment=prepare_attachment(resume,**attachment_policy)
    with Path(attachment["path"]).open("rb") as stream:
        data=stream.read(attachment["size_bytes"]+1)
    if sha256(data).hexdigest()!=attachment["sha256"]:
        raise ValueError("Resume changed")
    payload={**answers,"resume_content":base64.b64encode(data).decode("ascii"),
             "resume_content_filename":"resume"+attachment["format"]}
    auth=base64.b64encode((api_key+":").encode()).decode("ascii")
    return Request(endpoint,data=json.dumps(payload).encode(),method="POST",
                   headers={"Authorization":"Basic "+auth,"Content-Type":"application/json"})
