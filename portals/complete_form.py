"""Combine standard and explicitly reviewed actions in a local browser fixture."""
from portals.browser_validation import validate_preview, fingerprint
from portals.preparation import combine
from portals.form_plan import schema, apply_local

def prepare_complete_local(page,portal,answers,resume,selections,*,attachment_policy,reviewed_schema,conditional_steps=()):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    fields=schema(page)
    preview=validate_preview(page,portal,answers,resume,attachment_policy=attachment_policy,reviewed_schema=reviewed_schema)
    if fingerprint(schema(page))!=reviewed_schema:
        raise ValueError("Form changed")
    completed = set()
    for step in conditional_steps:
        matches = [f for f in fields if f.get("role") == "combobox" and f.get("id") == step["control_id"]
                   and f["visible"] and not f["disabled"]]
        if len(matches) != 1:
            raise ValueError("Conditional selector changed")
        index = matches[0]["index"]
        selector = page.locator("form input, form textarea, form select").nth(index)
        if selector.input_value() != step["option_label"]:
            raise ValueError("Conditional selection was not retained")
        completed.add(index)
    prepared = combine(fields, preview["plan"]["actions"], selections, reviewed_schema, completed=completed)
    actions = prepared["actions"]
    if not actions:
        raise ValueError("Empty application plan")
    if prepared["missing_required"]:
        return {"valid":False, "mapped_controls":len(actions), "review_required":True,
                "missing_required":prepared["missing_required"], "submitted":False}
    valid = apply_local(page, actions)
    if fingerprint(schema(page)) != reviewed_schema:
        raise ValueError("Conditional form changed. Review the new schema.")
    for step in conditional_steps:
        target = next(f for f in fields if f.get("id") == step["control_id"] and f.get("role") == "combobox")
        if page.locator("form input, form textarea, form select").nth(target["index"]).input_value() != step["option_label"]:
            raise ValueError("Conditional selection changed")
    return {"valid":bool(valid),"mapped_controls":len(actions),"review_required":True,"submitted":False}
