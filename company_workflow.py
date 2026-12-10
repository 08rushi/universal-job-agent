import json
from contextlib import closing
from application_queue import ApplicationQueue
from screening import screen
from portals.permissions import permission
from candidate_intro import draft_intro
from resume_attachment import prepare_attachment

def prepare_company(db,key,agent,profile,*,career_url,reviewed_host,resume,attachment_policy):
    queue=ApplicationQueue(db)
    with closing(queue.ledger.connect()) as conn:
        row=conn.execute('SELECT payload,state,agent FROM application_queue WHERE job_key=?',(key,)).fetchone()
        if not row or row[2]!=agent or row[1] not in ('reserved','prepared'):
            raise ValueError('Owned pending reservation required')
        for table in ('assisted_attempts','simulated_attempts'):
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone() and conn.execute('SELECT 1 FROM '+table+' WHERE job_key=?',(key,)).fetchone():
                raise ValueError('Existing attempt requires reconciliation')
    job=json.loads(row[0])
    if not screen(profile,job)['eligible']:
        raise ValueError('Job no longer eligible')
    policy=permission(job['url'],career_url=career_url,reviewed_host=reviewed_host)
    if policy['portal']!='company' or not policy.get('inspection_allowed'):
        raise ValueError('Reviewed company URL required')
    introduction=draft_intro(profile,job)
    attachment=prepare_attachment(resume,**attachment_policy)
    with closing(queue.ledger.connect()) as conn:
        if conn.execute('SELECT payload,state,agent FROM application_queue WHERE job_key=?',(key,)).fetchone()!=row:
            raise ValueError('Reservation changed')
    return dict(job_key=key,agent=agent,policy=policy,introduction=introduction,attachment=attachment,review_required=True,submitted=False,state='local_preview',handoff_created=False)


def prepare_company_form(db,key,agent,profile,*,browser,answers,reviewed_aliases,career_url,reviewed_host,resume,attachment_policy):
    from portals.company_inspection import inspect_company
    from portals.form_plan import plan
    preview=prepare_company(db,key,agent,profile,career_url=career_url,reviewed_host=reviewed_host,resume=resume,attachment_policy=attachment_policy)
    inspection=inspect_company(browser,career_url,preview['policy']['application_url'],reviewed_host)
    if not inspection['form_found']:
        raise ValueError('No inspectable form; manual review required')
    values={**answers,'introduction':preview['introduction']['draft']}
    mapping=plan(inspection['fields'],'company',values,preview['attachment']['path'],reviewed_aliases=reviewed_aliases)
    return {**preview,'form_plan':mapping,'inspection_url':inspection['url'],'ready_for_review':bool(mapping['actions']) and mapping['ready'],'submitted':False}
