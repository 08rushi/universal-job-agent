# Phase 3 public form inspection

19 December 2026. Windows Edge, isolated sessions, public read-only requests. Both pages returned HTTP 200. No candidate inputs, account sessions, form fills, uploads, submissions or challenges were involved. Both schema digests matched across two successive inspections per URL.

| Public sample | Controls | Visible groups | Required groups |
|---|---:|---:|---:|
| [GitLab on Greenhouse](https://job-boards.greenhouse.io/gitlab/jobs/8478405002) | 36 | 23 | 15 |
| [Zoox on Lever](https://jobs.lever.co/zoox/00bede24-f74d-4447-ace1-48638965382e/apply) | 48 | 19 | 6 |

Grouping excludes hidden accessibility proxies and combines related radio or checkbox options for display. Raw controls include validation inputs. These are sample observations, not a count of candidate answers or proof of portal-wide compatibility. The earlier observations used different sample forms.

Greenhouse used unnamed fields, IDs, comboboxes with hidden validation inputs and repeated checkbox groups. Lever used repeated option names and employer-specific questions. Dynamic widgets and grouped choices can be acknowledged for candidate completion. They are never filled remotely. Unsupported or changed controls require a new review. [Operator instructions and pilot checklist](docs/APPLICATIONS.md).

## Historical observations

﻿### F09 live portal validation

Read-only Windows Edge inspection on NVEST-127, 2026-12-10.
- Lever: HTTP 200, 77 controls, 8 mapped candidate fields.
- Greenhouse: HTTP 200, 35 controls, 0 mapped candidate fields.
- Both have unresolved mandatory controls.
- Greenhouse mandatory controls returned empty names; inspect IDs and accessibility labels before extending mappings.
- Lever repeated field names represent custom question groups; do not count each option as a separate question.
- Candidate values were used only in local planning. No remote filling, uploads or submissions.
- These vacancies are inspection fixtures, not verified eligible application targets.
- Next: F10 semantic field mapping and grouped question handling, with regression tests.

### F16 revalidation
- Lever HTTP 200: 77 controls, 8 mapped, 22 grouped entries, 0 suggestions, 45 unresolved required controls.
- Greenhouse HTTP 200: 35 controls, 5 mapped, 34 grouped entries, 1 suggestion, 19 unresolved required controls.
- Counts are controls, not distinct mandatory questions.
- Read-only inspection; no candidate values sent, no upload or submission.
- Candidate handoff remains blocked by unresolved controls; hosted preparation integration not yet verified.
