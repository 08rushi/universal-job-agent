# F09 live portal validation

Read-only Windows Edge inspection on NVEST-127, 2026-12-10.
- Lever: HTTP 200, 77 controls, 8 mapped candidate fields.
- Greenhouse: HTTP 200, 35 controls, 0 mapped candidate fields.
- Both have unresolved mandatory controls.
- Greenhouse mandatory controls returned empty names; inspect IDs and accessibility labels before extending mappings.
- Lever repeated field names represent custom question groups; do not count each option as a separate question.
- Candidate values were used only in local planning. No remote filling, uploads or submissions.
- These vacancies are inspection fixtures, not verified eligible application targets.
- Next: F10 semantic field mapping and grouped question handling, with regression tests.
