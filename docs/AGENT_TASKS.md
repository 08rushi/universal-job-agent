# Role task lists

READY means dependencies are available for assignment. NEXT means wait for the listed work or decision. REVIEW means work has a PR. Only the lead dispatches scope, and the author records completion evidence before handoff.

Role IDs below are separate from the historical F-series commit numbers. The [delivery roadmap](../DEVELOPMENT_ROADMAP.md) tracks remaining acceptance work.

## GPT 1 · Software architect

- [ ] A01 READY — Map discovery, queue, provider and reporting boundaries. Record where state lives and which contracts callers rely on.
- [ ] A02 NEXT after A01 — Compare single-host SQLite with an authenticated queue service. Record concurrency, backup, rollback and zero-cost tradeoffs.
- [ ] A03 RECURRING — Review broad PRs and idle-time develop changes. Comment on the original task with evidence and propose a small follow-up. Implement on the assigned development branch when assigned and independently reviewed.

## GPT 2 · Team lead

- [ ] T01 READY — Assign the first tasks, identify independent reviewers and verify accounts and notification routes. Post owner, branch and acceptance checks.
- [ ] T02 READY — Resolve whether worldwide fallback is allowed and confirm whether 12–15 is a target or a limit. Keep stricter location scope while pending.
- [ ] T03 NEXT after Q02 — Verify required checks and the review path on a test PR. Record who can merge and how to escalate when agents share a GitHub identity.
- [ ] T04 NEXT after F05, B04 and Q04 — Assemble pilot evidence and request the owner's decision for one permitted submission.

## Codex · Backend developer

- [x] B01 IMPLEMENTED — Finish the evidence slice in PR #3. Verify offsets and preserve existing output keys and review-only status.
- [x] B02 IMPLEMENTED — Add an optional provider-backed extraction path with bounded inputs, schema and evidence validation, and local review fallback.
- [ ] B03 NEXT after A02 — Expose atomic claim and owner-checked transition operations to authorized workers. Test races, failure and repeat requests.
- [ ] B04 NEXT after B03 — Reconcile interrupted attempts and persist verified receipt evidence. Prevent ambiguous attempts from triggering an automatic repeat submission.

## Antigravity · Frontend and full-stack developer

- [ ] F01 READY — Extend local ATS form fixtures for required fields, optional controls, file selection and consent handoffs.
- [ ] F02 NEXT after F01 and B01 — Show why each application needs review and surface the quoted evidence, direct application URL and missing fields.
- [ ] F03 READY — Document the permitted discovery and handoff paths for LinkedIn, Naukri, Indeed and hosted ATS platforms. Record unsupported operations.
- [ ] F04 NEXT after Q02 — Wire an Android read-only runner to existing CLIs and preserve a durable run status. Exercise reboot and missed-run behavior on the device.
- [ ] F05 NEXT after F02 and F03 — Prepare one pilot handoff with truthful candidate inputs and a receipt verification checklist.
- [ ] F06 NEXT after F04 — Verify approved read-only Gmail OAuth and wire unambiguous tracking into the daily report.

## Gemini · QA and tester

- [x] Q01 IMPLEMENTED — Replace hardcoded Edge in fixture tests with reproducible Playwright Chromium setup. Verify on Linux and Windows where available.
- [x] Q02 IMPLEMENTED — Add CI for unit and browser fixtures without private credentials or paid dependencies.
- [ ] Q03 NEXT after F04 — Witness the locked-device 08:00 IST run, restart recovery, duplicate prevention and report shortfalls. Record device and timestamps.
- [ ] Q04 NEXT after B03, B04 and F05 — Independently test races, unknown attempts, consent handoffs and receipt attribution. Verify free fallback before claiming it works.

## GitHub Copilot Free · VS Code helper

- [ ] H01 READY — Verify setup commands and links or propose a focused documentation patch.
- [ ] H02 AS ASSIGNED — Summarize CI failures, suggest a small fix, review a diff hunk, or propose conflict resolution. The owning agent tests and commits the result.
