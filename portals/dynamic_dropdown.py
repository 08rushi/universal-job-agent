"""Explicitly reviewed custom dropdown interaction for isolated fixtures."""
from portals.form_plan import schema

def select_local_option(page, control_id, option_label):
    if page.url!="about:blank":
        raise ValueError("Local fixture only")
    if not isinstance(control_id,str) or not control_id or not isinstance(option_label,str) or not option_label.strip():
        raise ValueError("Explicit control and option required")
    before=schema(page)
    control=page.get_by_role("combobox").and_(page.locator("[id]")).filter(visible=True)
    matches=[control.nth(i) for i in range(control.count()) if control.nth(i).get_attribute("id")==control_id]
    if len(matches)!=1:
        raise ValueError("Ambiguous dropdown")
    target=matches[0]
    target.click()
    popup_id=target.get_attribute("aria-controls")
    if not popup_id:
        raise ValueError("Unidentified dropdown popup")
    popups=page.get_by_role("listbox")
    matching=[popups.nth(i) for i in range(popups.count()) if popups.nth(i).get_attribute("id")==popup_id]
    if len(matching)!=1:
        raise ValueError("Ambiguous popup")
    option=matching[0].get_by_role("option",name=option_label,exact=True)
    if option.count()!=1 or not option.is_visible() or not option.is_enabled():
        raise ValueError("Unavailable or ambiguous option")
    option.click()
    after=schema(page)
    return {"schema_changed":before!=after,"review_required":True,"submitted":False}
