"""Conservative suggestions for exact, reviewed application questions."""
import re

def normalize(label):
    return re.sub(r"\s+", " ", label.strip().rstrip("*").strip().casefold())

def suggest(label, answers, *, overseas=None):
    q=normalize(label)
    rules={
        "notice period (days)":("notice_period_days",int),
        "current annual ctc (inr)":("current_ctc_inr",int),
        "minimum expected annual ctc (inr)":("minimum_expected_ctc_inr",int),
        "are you open to relocation for this role?":("willing_to_relocate",bool),
    }
    if q=="do you require visa sponsorship?" and overseas is True:
        rule=("overseas_sponsorship_required",bool)
    else:
        rule=rules.get(q)
    if rule is None:
        return None
    key,kind=rule
    value=answers.get(key)
    if type(value) is not kind or (kind is int and value<0):
        return None
    return {"answer":value,"source":key,"review_required":True}

def grouped_questions(fields):
    groups={}
    for f in fields:
        if f.get("disabled") or not f.get("visible") or f.get("ariaHidden"):
            continue
        name=f.get("name")
        kind=f.get("type")
        key=("choice",name,f.get("group",""),kind) if name and kind in ("radio","checkbox") else ("field",f["index"])
        g=groups.setdefault(key,{"group":f.get("group",""),"indices":[],"labels":[],"required":False,"options":[]})
        g["indices"].append(f["index"])
        if f.get("label") and f["label"] not in g["labels"]:
            g["labels"].append(f["label"])
        g["required"] |= bool(f.get("required"))
        if kind in ("radio","checkbox"):
            g["options"].append({"value":f.get("choice"),"label":f.get("label")})
        elif kind=="select-one":
            g["options"].extend(f.get("options",[]))
    return list(groups.values())

def review_questions(fields, answers, *, overseas=None):
    result=[]
    for group in grouped_questions(fields):
        candidates=[suggest(label,answers,overseas=overseas) for label in group["labels"]]
        known=[c for c in candidates if c is not None]
        suggestion=known[0] if len(known)==1 else None
        result.append({**group,"suggestion":suggestion,"review_required":True})
    return result
