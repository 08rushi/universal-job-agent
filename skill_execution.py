"""Synthetic shared skill contract; no candidate data or application actions."""
import json

FIXTURE={"candidate_skills":["react","javascript","css"],"required_skills":["react","javascript","typescript","node"]}
def prompt():
    return "Analyze this fictional fixture only: "+json.dumps(FIXTURE)+". Return JSON with exactly matched and missing arrays of skill strings. Do not use tools or inspect files."

def validate(provider,result):
    if provider not in ("gemini","antigravity","chatgpt"):
        raise ValueError("Unknown provider")
    if not isinstance(result,dict) or set(result)!={"matched","missing"}:
        raise ValueError("Invalid response schema")
    required=set(FIXTURE["required_skills"])
    expected=required & set(FIXTURE["candidate_skills"])
    for key,wanted in (("matched",expected),("missing",required-expected)):
        values=result[key]
        if not isinstance(values,list) or any(not isinstance(v,str) for v in values) or len(values)!=len(wanted) or set(values)!=wanted:
            raise ValueError("Incorrect skill evidence")
    score=len(expected)/len(required)
    return {"provider":provider,"score":score,"eligible":score>=0.55,"scope":"synthetic_skill_match_only"}

def run_gemini():
    from ai_gateway import gemini
    return validate("gemini",gemini(prompt())["answer"])

if __name__=="__main__":
    print(json.dumps(run_gemini()))
