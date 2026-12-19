"""Compile explicitly reviewed answers into local fixture actions."""
from portals.browser_validation import fingerprint

def compile_reviewed(fields, selections, *, reviewed_schema):
    if fingerprint(fields)!=reviewed_schema:
        raise ValueError("Form changed")
    if not isinstance(selections, dict) or any(type(i) is not int for i in selections):
        raise ValueError("Explicit control indices required")
    by_index={f["index"]:f for f in fields}
    if len(by_index)!=len(fields):
        raise ValueError("Duplicate control index")
    actions=[]
    for index,value in selections.items():
        f=by_index.get(index)
        if not f or f.get("ariaHidden") or not f["visible"] or f["disabled"] or f.get("readonly") or f.get("role")=="combobox":
            raise ValueError("Unavailable control")
        kind=f["type"]
        if kind=="select-one":
            if not isinstance(value,str) or not value.strip() or sum(o["value"]==value and not o["disabled"] for o in f["options"]) != 1:
                raise ValueError("Invalid option")
        elif kind in ("radio","checkbox"):
            if type(value) is not bool:
                raise ValueError("Explicit boolean required")
        elif kind in ("text","textarea","email","tel","url"):
            if not isinstance(value,str) or not value.strip() or len(value)>10000:
                raise ValueError("Invalid text")
        else:
            raise ValueError("Unsupported control")
        actions.append(dict(index=index,name=f["name"],id=f.get("id",""),type=kind,value=value))
    chosen=set()
    for a in actions:
        if a["type"]=="radio" and a["value"]:
            name=a["name"]
            if not name or name in chosen:
                raise ValueError("Ambiguous radio selection")
            chosen.add(name)
    return actions
