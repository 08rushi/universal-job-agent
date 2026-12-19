"""Combine standard mappings and explicit candidate choices without remote writes."""
from portals.browser_validation import fingerprint
from portals.form_plan import plan
from portals.reviewed_answers import compile_reviewed


def manual_groups(fields, indices, selections):
    """Only acknowledge controls that must be answered by the person on site."""
    if not isinstance(indices, (list, tuple)) or any(type(i) is not int or not 0 <= i < len(fields) for i in indices):
        raise ValueError("Invalid manual control indices")
    steps, occupied = [], set()
    for i in indices:
        f = fields[i]
        group = [i]
        if not f["visible"] or f["disabled"] or f.get("ariaHidden"):
            raise ValueError("Unavailable manual control")
        if f.get("role") == "combobox":
            if i + 1 < len(fields):
                proxy = fields[i + 1]
                if (proxy.get("ariaHidden") and proxy["type"] == "text"
                        and not proxy.get("name") and not proxy.get("id") and not proxy.get("label")):
                    group.append(i + 1)
        elif f["type"] == "checkbox" and f["name"] and f.get("group"):
            group = [g["index"] for g in fields if g["type"] == "checkbox" and g["visible"]
                     and not g["disabled"] and g["name"] == f["name"] and g.get("group") == f["group"]]
            if len(group) < 2 or group[0] != i:
                raise ValueError("Use the first index of a multi-choice group")
        else:
            raise ValueError("This control needs an explicit answer")
        if occupied.intersection(group) or set(selections).intersection(group):
            raise ValueError("Conflicting manual and reviewed choices")
        occupied.update(group)
        steps.append({"indices":group,"label":f.get("group") or f.get("label") or f["name"]})
    return steps, occupied


def combine(fields, standard, selections, reviewed_schema, *, manual_indices=(), completed=()):
    if not fields or len(fields) > 300 or fingerprint(fields) != reviewed_schema:
        raise ValueError("Review the current application schema")
    if any(type(f.get("index")) is not int or f["index"] != i for i, f in enumerate(fields)):
        raise ValueError("Invalid control order")
    custom = compile_reviewed(fields, selections, reviewed_schema=reviewed_schema)
    occupied = {a["index"] for a in standard}
    if any(a["index"] in occupied for a in custom):
        raise ValueError("Conflicting field mappings")
    steps, deferred = manual_groups(fields, manual_indices, selections)
    actions = standard + custom
    if deferred.intersection(occupied):
        raise ValueError("Conflicting standard and manual controls")
    values = {a["index"]: a["value"] for a in actions}
    chosen = {a["name"] for a in custom if a["type"] == "radio" and a["value"]}
    missing, optional = [], []
    radios = set()
    checked_groups = {(f["name"], f.get("group","")) for f in fields
                      if f["type"] == "checkbox" and values.get(f["index"]) is True and f["name"]}
    for f in fields:
        kind = f["type"]
        if f["disabled"] or kind in ("hidden", "submit", "reset", "button"):
            continue
        index = f["index"]
        if index in deferred or index in completed:
            continue
        if (kind == "checkbox" and f.get("ariaRequired") and not f.get("nativeRequired")
                and (f["name"],f.get("group","")) in checked_groups):
            continue
        if kind == "radio" and f["name"] in chosen:
            continue
        if index in values and (kind not in ("checkbox", "radio") or values[index] is True):
            continue
        if kind == "radio" and f["name"]:
            if f["name"] in radios:
                continue
            radios.add(f["name"])
            group = [r for r in fields if r["type"] == kind and r["name"] == f["name"] and not r["disabled"]]
        else:
            group = [f]
        required = any(r.get("required") for r in group)
        if not required and not any(r["visible"] for r in group):
            continue
        item = {"index": index, "indices": [r["index"] for r in group],
                "name": f["name"] or f.get("id") or str(index),
                "label": f.get("group") or f.get("label") or f.get("id") or f["name"],
                "type":kind, "required":required}
        (missing if required else optional).append(item)
    return {"actions":actions, "manual_steps":steps, "review":missing + optional, "missing_required":missing,
            "ready":bool(actions) and not missing, "submitted":False}


def build_plan(fields, portal, answers, resume, *, reviewed_schema, selections, reviewed_aliases=None, manual_indices=()):
    mapped = plan(fields, portal, answers, resume, reviewed_aliases=reviewed_aliases)
    return combine(fields, mapped["actions"], selections, reviewed_schema, manual_indices=manual_indices)
