---
name: universal-job-agent
description: Discover and reserve eligible jobs using the shared local job engine; report results without claiming submission.
---
# Universal Job Agent
Use the central engine rather than independent application lists.
Run from the repository root with Python 3.10+.
Use only verified candidate skills and experience in private/profile.json.
Use authorized JSON exports or public Greenhouse and Lever boards. Follow docs/DISCOVERY.md for local vacancy review. Never auto-approve model suggestions.
Pune and fully remote roles open to India first, followed by verified worldwide opportunities. Require full-time, minimum 55% skill match and INR 10 lakh annual minimum.
Unknown salary or eligibility must not be invented.
Run agent_cli.py with the assigned agent identity and approved sources.
Report reservations separately from actual submissions. Current engine cannot submit.
Do not bypass CAPTCHA, OTP, access controls or portal restrictions.
Keep resumes, tokens and candidate answers private. Do not send them to external AI services.
Use one shared database on one host. Do not synchronize SQLite files across active hosts.
Report shortages and source errors. Default reservation capacity is 15 per agent per IST day; explicit approved capacity may be higher.
For single-host scheduling see deployment/README.md. Agent labels are not proof of autonomous provider execution. Do not enable multiple independent hosts.
