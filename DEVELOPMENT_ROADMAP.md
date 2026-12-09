# Universal Job Agent development roadmap

This is the canonical task queue on develop. Read [AGENTS.md](AGENTS.md), [WORKING_RULES.md](WORKING_RULES.md), and [ARCHITECTURE_RULES.md](ARCHITECTURE_RULES.md). PROJECT_STATUS.md retains milestone history. Use the task ID in each PR, and keep review conversations and evidence on that PR.

## Baseline at 6646c67

- Completed foundations: Greenhouse and Lever read-only discovery, screening and ranking, local SQLite dedup and reservations, hosted form inspection and local fixtures, simulated submission, Gmail metadata classification, and JSON reporting.
- L01 foundation and C01 are landed: live skill adapters use the shared attempt coordinator and accept fixtures, and Lever discovery is present. Gemini and Antigravity have recorded synthetic successes. ChatGPT cloud execution remains unverified.
- C02 is partial: browser form planning and local execution exist; required-field and consent coverage remains to verify. Full suite ran 52 tests: 50 passed, two browser tests errored because the hardcoded Edge channel was missing.
- Blockers: real submissions require a permitted workflow, verified candidate data, and owner approval. Cross-host coordination, live Gmail OAuth, Android boot scheduling, and free fallback remain unverified.

## Gemini — software architect

- [ ] A01 READY — Record current module and data boundaries, then choose a cross-host queue design that preserves atomic claims and zero-cost deployment.
- [ ] A02 after A01 — Review integrated develop for duplicate matching rules, unsafe retries, and cross-module coupling. Comment on the originating task with evidence and create a scoped follow-up.
- [ ] A03 after B03 — Review deployment and recovery design against queue and scheduler failure cases. Take a measured optimization on an architect branch when unassigned, or route it to the owning agent.

## ChatGPT — team lead

- [ ] T01 READY — Set up the first assignment and review queue; confirm GitHub access, independent reviewers, and event delivery for each agent.
- [ ] T02 after Q01 — Require the portable checks for develop once green and document who handles review when an agent is unavailable.
- [ ] T03 after F02, B03, and QA approval — Assemble release evidence and request the owner's decision on a permitted pilot.

## Codex — backend developer

- [ ] B01 READY — Extract public listing requirements with evidence spans. Keep model suggestions in review until verified and exercise malformed and injected fixture text.
- [ ] B02 after A01 and B01 — Implement the smallest shared queue interface with atomic ownership, daily budgets, and durable state across worker hosts.
- [ ] B03 after B02 — Add reconciliation for interrupted or unknown attempts. Keep simulation and verified receipt states distinct and prevent retries of ambiguous submissions.
- [ ] B04 after B03 — Validate Android 08:00 IST scheduling, restart recovery, and no-cost fallback on available infrastructure. Capture device and offline test evidence.

## Antigravity — frontend and full-stack developer

- [ ] F01 READY — Complete hosted form planning against local Greenhouse and Lever fixtures. Cover required fields, manual consent, and navigation boundaries.
- [ ] F02 after F01 and B01 — Connect reviewed requirements to the local profile and manual preparation flow; surface why a listing needs review and keep candidate values local.
- [ ] F03 after F02 — Record permitted pathways for other portals and provide manual handoffs where needed. Integrate read-only Gmail results into reports after approved OAuth validation.

## QA — Gemini in a separate session, with extension helpers

- [ ] Q01 READY — Make browser fixtures portable on Windows and Linux and add CI for the standard suite and browser tests. Own the browser test launch setup; coordinate with F01.
- [ ] Q02 after B02 and F01 — Verify concurrency, threshold boundaries, required fields, and duplicate/unknown outcomes with synthetic data.
- [ ] Q03 after B04 and F03 — Run deployment and recovery checks, verify report counts, and document remaining pilot gates.

## VS Code helper queue

- [ ] H01 READY — Review setup instructions and error messages for accuracy, then propose a tiny docs-only patch if needed.
- [ ] H02 as assigned — Summarize CI logs or review a conflict hunk. The owning agent validates and applies the patch.

Dependency-free tasks can start in parallel when their owners have repository access. One active implementation task per agent; while waiting for review, triage or review independent work. The lead refreshes READY items and marks completion after merge.
