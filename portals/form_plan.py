"""Conservative field mapping; live inspection only, local fixture writes."""
from pathlib import Path
from collections import Counter

ALIASES={"lever":{"name":"full_name","email":"email","phone":"phone","location":"location","org":"current_company","urls[LinkedIn]":"linkedin","urls[GitHub]":"github","urls[Portfolio]":"portfolio","resume":"resume"},
"greenhouse":{"first_name":"first_name","last_name":"last_name","email":"email","phone":"phone","resume":"resume","resume_file":"resume"}}
TEXT_TYPES={"text","email","tel","url","textarea"}

def schema(page):
    return page.locator("form input, form textarea, form select").evaluate_all("""els => els.map((e,index)=>({
      index,name:e.name,id:e.id,type:e.type,required:e.required || e.getAttribute('aria-required')==='true',
      label:Array.from(e.labels || []).map(l=>l.innerText).join(' '),
      group:e.closest('fieldset')?.querySelector('legend')?.innerText || '',
      disabled:e.disabled,visible:!!e.getClientRects().length,
      options:e.options ? Array.from(e.options).map(o=>({value:o.value,label:o.text,disabled:o.disabled})) : [],
      choice:['radio','checkbox'].includes(e.type)?e.value:null
    }))""")

def plan(fields,portal,answers,resume=None,*,reviewed_aliases=None):
    if portal=='company':
        allowed={'full_name','first_name','last_name','email','phone','location','current_company','linkedin','github','portfolio','resume','introduction'}
        if not isinstance(reviewed_aliases,dict) or any(not isinstance(k,str) or not isinstance(v,str) or v not in allowed for k,v in reviewed_aliases.items()):
            raise ValueError('Explicit reviewed company field mapping required')
        aliases=reviewed_aliases
    else:
        aliases=ALIASES[portal]
    counts=Counter(f["name"] for f in fields if f["visible"] and not f["disabled"])
    actions,review=[],[]
    for f in fields:
        if f["disabled"] or f["type"] in ("hidden","submit","button","reset"):
            continue
        key=aliases.get(f["name"])
        value=answers.get(key) if key else None
        if key=="resume" and f["type"]=="file":
            value=str(resume) if resume and Path(resume).is_file() and Path(resume).suffix.lower() in (".pdf",".docx") else None
        supported=(f["type"] in TEXT_TYPES and key!="resume") or (f["type"]=="file" and key=="resume")
        if key and supported and counts[f["name"]]==1 and f["visible"] and isinstance(value,str) and value.strip():
            actions.append({"index":f["index"],"name":f["name"],"type":f["type"],"value":value})
        else:
            review.append({"index":f["index"],"name":f["name"],"label":f["label"],"group":f["group"],"required":f["required"],"options":f["options"],"choice":f["choice"]})
    return {"actions":actions,"review":review,"ready":not review,"submitted":False}

def apply_local(page,actions):
    if page.url!="about:blank":
        raise ValueError("Remote form writes disabled")
    fields=page.locator("form input, form textarea, form select")
    for action in actions:
        el=fields.nth(action["index"])
        if el.get_attribute("name")!=action["name"] or el.evaluate("e=>e.type")!=action["type"]:
            raise ValueError("Form changed")
        if action["type"]=="file":
            el.set_input_files(action["value"])
        elif action["type"] in TEXT_TYPES:
            el.fill(action["value"])
        elif action["type"]=="select-one":
            el.select_option(value=action["value"])
        elif action["type"] in ("checkbox","radio"):
            if type(action["value"]) is not bool:
                raise ValueError("Expected explicit boolean")
            el.set_checked(action["value"])
        else:
            raise ValueError("Unsupported control")
    return page.locator("form").evaluate("f=>f.checkValidity()")
