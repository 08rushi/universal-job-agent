# Candidate application preparation

Use a single local ledger and verified candidate inputs. This workflow prepares a plan and records that a candidate took over. It never enters personal data into a hosted form, uploads a file, submits an application or verifies an employer receipt. The separate employer API is outside this workflow. Leave live submission disabled.

## Portal decisions

These are the capabilities enabled in this repository as of 19 December 2026. An available API does not establish authorization for a particular employer, account or vacancy. Always follow the current employer instructions and applicable portal terms. If an approved route is unavailable, use the official form yourself.

| Portal | Discovery and inspection | Handoff and limits |
|---|---|---|
| [Greenhouse](https://docs.greenhouse.io/job-board.html) | Public board JSON, job questions and exact hosted form inspection | Local plan using unique names or IDs. Complete dynamic widgets on the official site. Employer API credentials are outside the candidate flow. |
| [Lever](https://github.com/lever/postings-api) | Public US/EU postings and application link, read-only inspection | Use the exact posting's /apply path. Multi-choice questions may need manual completion. No applicant POST or API credentials. |
| [LinkedIn](https://www.linkedin.com/help/linkedin/answer/a1341543) | Authorized export or candidate-provided link only | Manual, including Easy Apply. No browser automation, session reuse or scraping. |
| Naukri | Authorized export or supplied link only | Manual. No third-party integration permission verified for this project. |
| [Indeed](https://www.indeed.com/legal?hl=en_US) | Authorized export or supplied link only | Manual. No automation of account actions or applications. |
| [Ashby](https://developers.ashbyhq.com/docs/public-job-posting-api) | Public listing API documented by the provider. This runner accepts supplied listings only. | Manual link. No employer integration configured. |
| [Workday](https://www.workday.com/en-us/legal/site-terms.html) | Authorized export or supplied link, including myworkdayjobs.com and myworkdaysite.com | Manual. Tenant permissions, accounts and employer forms vary. |
| [Workable](https://workable.readme.io/reference/job-candidates-index) | Authorized export or supplied link only | Manual. No authorized employer integration configured. |
| Direct employer | Candidate verifies ownership, career URL and exact HTTPS hostname. Optional read-only company inspection with scripts disabled. | Explicit manual handoff only. Never treat a matching domain as proof of ownership. |

Run `python portal_check.py "URL"` for routing. Supported ATS links may make a public read. Other routes return a direct candidate link. A manual link does not mean the employer was vetted. Stop for login, MFA, CAPTCHA, redirects, unexpected host changes or ambiguous controls. No challenge workarounds.

## Greenhouse and Lever

1. Follow [discovery and review](DISCOVERY.md). Record the reservation's exact job_key, agent and URL. Use the same private/jobs.sqlite and private/profile.json. If the vacancy has changed, reconcile the reservation before continuing.
2. Run `python -m portals.browser "URL" > private/fields.json` from the repository root. Windows uses installed Edge. With Playwright Chromium installed, use `--channel chromium`. Inspection uses a fresh browser context and read-only requests. No candidate answers are loaded. Discard results on a challenge, empty form, failed request or changed vacancy. The CLI refreshes the form before it records a handoff.
3. Check the employer's file rules and the exact resume. Store a PDF or DOCX in private/. Compute its SHA-256 locally with `python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('private/cv.pdf').read_bytes()).hexdigest())"`. Check the document content yourself. The inspector also enforces explicit resume format constraints from the file field. Signature and container checks do not verify the truth or completeness of a resume.
4. Save only verified answers to private/candidate_answers.json. Use the names below where applicable. The path is relative to the repository root. Replace all examples locally. Never commit these files.

```json
{
  "resume": "private/cv.pdf",
  "full_name": "Example Candidate",
  "first_name": "Example",
  "last_name": "Candidate",
  "email": "example@example.invalid"
}
```

5. Inspect each current field index, label, group and option in private/fields.json, including file restrictions. Create private/review.json. The values and indices below are illustrative. Replace both digests and the employer limits. Start with empty selections and manual_indices if you need the checklist first.

```json
{
  "schema_digest": "COPY_FROM_THE_CURRENT_INSPECTION",
  "attachment": {
    "expected_sha256": "SHA256_OF_THE_VERIFIED_RESUME",
    "allowed_formats": [".pdf"],
    "max_bytes": 2000000
  },
  "selections": {"3": "30", "5": true},
  "manual_indices": []
}
```

6. Run `python assisted_cli.py preview "JOB_KEY" --agent gemini --fields private/fields.json --review private/review.json`. Replace gemini with the reservation owner. The preview lists control indices and outstanding questions without printing the candidate's mapped values or a token. Inspect the actual private answer files yourself.
7. Answer text controls with strings and native selects with exact enabled option values. For radio groups select one true index. Checkboxes require explicit booleans. Never infer consent, sponsorship, disability, demographic information, voluntary disclosures or legal declarations. Leave optional questions unanswered when appropriate. Stop if you cannot truthfully answer a required question.
8. To acknowledge an unsupported custom dropdown or repeated named checkbox group for completion by the candidate on the official site, put its first visible index in manual_indices. Do not also supply choices for that group. The checklist records the remaining steps without filling the group. An adjacent hidden validation proxy may be grouped with its dropdown. Standalone required consent cannot be deferred this way. Review any new questions on the actual site.
9. A review_required result blocks handoff. A ready_for_review result still needs candidate confirmation. A manual_steps_required result lists explicit work remaining on the portal. After reviewing the answers and any manual steps run `python assisted_cli.py prepare "JOB_KEY" --agent gemini --fields private/fields.json --review private/review.json`. Only type HANDOFF when ready to take over. The command rechecks the hosted schema, local files, eligibility and resume and consumes a single-use token. If anything changes, inspect and review again. Complete the official application yourself only once.

## Direct company and unsupported sites

Use `python -m portals.company_inspection "CAREER_URL" "APPLICATION_URL" --reviewed-host careers.example.com` only for an approved public employer page. Both URLs must match the reviewed employer host. The optional company mapping API requires a reviewed alias dictionary. To record manual takeover use `python assisted_cli.py company "JOB_KEY" --agent gemini --career-url "CAREER_URL" --reviewed-host careers.example.com` after checking the vacancy and answers. This command only records manual takeover. Recognized manual-only platforms cannot use this company route.

## Recovery and pilot checklist

- Use `python assisted_cli.py pending --agent gemini` to list handoffs awaiting reconciliation.
- After a browser closure, connection failure or uncertain result, use `python assisted_cli.py interrupt "JOB_KEY" --agent gemini`. Do not retry. Check the employer's application history or confirmation with the correct job reference first.
- Only after personally completing an application use `python assisted_cli.py attest "JOB_KEY" --agent gemini`. Supply the receipt evidence at the hidden prompt. The ledger stores a digest. Candidate attestation and reviewed email hints do not count as independently verified submissions.
- Run `python reporting.py` to reconcile owner, job URL and current state. For a future approved pilot confirm the exact employer, job reference, role, timestamp, approved resume version, consent and genuine receipt. Keep evidence private. A pilot needs separate authorization. Follow the [single-use pilot workflow](RELEASE.md) before creating a handoff.

## Local tests and rollout

Run `python -m unittest test_phase3 test_phase3_browser -v` with browser dependencies and then `python -m unittest discover -v`. Local browser writes are limited to synthetic fixtures. The tests cover conditional dropdowns, fresh review after changes, radio groups, consent, resume replacement, changed source, interruption and ownership. See [public inspection results](../PORTAL_VALIDATION.md).

Stop workers and back up the offline ledger before upgrading. The additive assisted_resume_bindings table stores a local path and digest for a pending preparation. Token consumption removes the binding. Older tokens without the new binding require preparation again. For rollback stop workers, retain the full ledger and reconcile all handoffs before resuming any allocator. Never roll back by erasing application history.
