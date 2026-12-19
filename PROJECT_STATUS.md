# Project status

## Phase 9 - 19 December 2026

The isolated deployment rehearsal exercised the 08:00 IST boundary and same-day replay. A duplicate fixture yielded one reservation. Public reads produced 497 distinct observations per worker, no eligible matches for the synthetic profile and zero submissions. The software checks use a simulated clock. No connected Android target, private ledger, verified application inputs or employer receipt were available. No device or employer acceptance is claimed.

## Phase 8 - 19 December 2026

Live public reads returned 225 distinct GitLab openings and 272 Zoox openings. Three duplicate records were grouped. The isolated dry run used a synthetic profile with React, JavaScript and three years of experience. All three workers processed the same 497 distinct openings, with zero eligible jobs, reservations or submissions. A second tick reused the published report. These results do not establish a real candidate match. No private workflow ran on GitHub.

## Release readiness - 19 December 2026

The [release runbook](docs/RELEASE.md) documents the controlled pilot, signed reviewer evidence, private recovery drill and consistency audit. Synthetic fixtures cover a single receipt across concurrent reconciliations, day boundaries, failed publication and transport interruption. No real candidate submission, reviewer verification, secondary deployment or employer-issued receipt has been demonstrated.

## Phase 4 operations - 19 December 2026

A temporary Windows workspace exercised the scheduled path at a simulated 08:00 IST with a synthetic profile. Each worker observed 225 GitLab Greenhouse listings with zero eligible jobs, reservations or submissions. The second tick reused the report. The three observations cover the same board. Controlled fixtures exercised boot commands, log rotation, provider failure isolation, mail pagination and report recovery. No connected Android device, approved mailbox token or authenticated provider configuration was available for this trial. See the [device checklist](deployment/README.md).

## Phase 3 application preparation - 19 December 2026

The [application guide](docs/APPLICATIONS.md) describes the candidate-operated workflow and current portal boundaries. Both public form fingerprints were stable across repeated read-only visits. Synthetic tests cover the CLI, browser preparation, consent, file integrity and single-use handoff. No private answers were sent to employers. No real submission or employer confirmation was attempted.

## Phase 2 discovery and screening - 19 December 2026

The [review guide](docs/DISCOVERY.md) covers the new evidence store, authorized inputs, location policy and upgrade procedure. The local full suite passed 136 tests including 19 Phase 2 tests. Public previews processed 497 listings with zero reservations. Controlled CLI and concurrent runs each proved single reservation and no submission. No production application or live AI execution was part of this validation.

## Phase 1 integration - 19 December 2026

The integrated code includes the scheduler, read-only mail review, evidence extraction, browser fixtures, assisted handoffs and cross-path attempt guard. Production submission, verified employer receipts, unattended ChatGPT, Android deployment and cloud fallback remain unverified. Follow the [current roadmap](DEVELOPMENT_ROADMAP.md) for remaining work and [README](README.md) for test commands.

## Historical milestones

The dated and incremental notes below describe earlier snapshots. Their pending lists and test counts are historical.


- Android Termux, Termux:Boot, Python, Git, tmux and Cronie installed per user.
- Cron daemon and boot recovery not yet verified.
- PC workspace recreated.
- Pending: resume, discovery, matching, application adapters, shared database, Gmail OAuth, reports, scheduler, cloud fallback, tests and Git remote.
- Original requested agents: ChatGPT, Antigravity, Gemini. Claude not confirmed.

## Core foundation milestone
- Implemented Python SQLite job ledger, atomic claims by stable job key, exact normalized skill matching, agent validation and dry-run history.
- Three unit tests passed on Windows Python 3.13.2, including concurrent claims. CLI dry run passed.
- Run: python -m unittest -v; python main.py --agent chatgpt (from job-agent).
- Existing memory REST routes inspected; live adapter and authentication tests pending.
- Cross-portal identity resolution, cross-host database coordination, salary/location filtering, resume ingestion and live submissions remain pending. No applications submitted.

## Memory adapter and profile milestone
- Added opt-in authenticated UAM REST adapter for briefing and non-sensitive run summaries. Contract tested with mock; live server and credentials not configured.
- Added explicit JSON profile validation, skill aliases and experience eligibility helper. Not yet wired into ledger claims or CLI. PDF parsing pending.
- Six unit tests passed. Keep real profile under private/; example intentionally empty.
- Cross-host coordination, cross-portal identity, salary/location filtering and live applications remain pending.

## Independent repository: screening milestone
- Source of truth: 08rushi/universal-job-agent, develop. Do not modify universal-ai-memory.
- Added resume extraction for PDF/DOCX/TXT and review-required skill suggestions; experience is never inferred. TXT tested; PDF/DOCX dependency installation and format tests pending.
- Added screening and reservation helper, alias-aware ledger matching, full-time and salary checks, location priority and shared employer requisition identity. Unknown salary excluded from automatic reservation; cross-portal dedup requires a shared verified requisition ID. Global scheduling and CLI integration pending.
- Eight unit tests passed. No live applications or external memory calls.

## Discovery milestone
- Added concurrent read-only discovery, JSON imports and public Greenhouse board adapter, normalization, screening, deterministic ranking and exact URL/requisition deduplication.
- Nine unit tests passed; live Anthropic Greenhouse feed returned 681 raw listings after increasing response cap from 10 MB to 25 MB.
- Run: python discover.py --profile private/profile.json --greenhouse anthropic Anthropic (or --json private/jobs.json).
- Greenhouse descriptions are retained, not interpreted as verified skills/salary/employment. Unknown requirements remain ineligible. No live submissions. CLI returns JSON, not yet a persistent queue. Dynamic search, portal adapters, fuzzy dedup, and scheduler pending.

## Analysis and queue milestone
- Added review-only description hints for skills, experience, salary and employment; no inferred facts promoted to verified requirements.
- Persistent SQLite queue shares existing ledger claims; atomic allocation by agent, priority and skill score; daily cap 15 reservations per agent in IST. Exact URL and requisition deduplication only.
- CLI: python queue_cli.py --profile private/profile.json --results private/discovery.json --allocate chatgpt
- Eleven unit tests passed including concurrent allocation. No submission, remote worker connection, fuzzy deduplication, status transitions or cross-host queue service yet. Additional career sources pending.

## Application execution foundation
- Added explicit field mapping, missing/manual field review, local resume path check, owner-checked atomic state transitions and persistent audit history.
- Dry-run completion is distinct from submission; no live transport or confirmation implemented. Resume check verifies existence and extension only, not contents. No personal answers persisted by execution module.
- Thirteen tests passed including manual field handling, ownership, review recovery and repeated execution rejection. Portal adapters, retry policies, actual confirmation and CLI orchestration pending.

## Portal integration foundation
- HTTPS portal routing for LinkedIn, Naukri, Indeed, Greenhouse, Lever and company sites. Only Greenhouse has a real read-only question adapter; other routes are manual placeholders.
- Live Greenhouse question discovery returned 23 question groups from an Anthropic listing. All discovered questions require review; no form submission.
- Outcome classifier distinguishes read retry, review, unknown submission and verified receipt; not wired to a live transport. No automatic retry of uncertain submissions.
- Sixteen tests passed. Portal-specific authorization, submission adapters, field mapping and orchestration pending.

## Universal skill foundation
- Added portable SKILL.md, platform identity manifest and provider-neutral CLI joining discovery, screening, queue reservation and run summary.
- Run from repo root: python agent_cli.py --agent chatgpt --profile private/profile.json --json private/jobs.json
- Seventeen tests passed, including shared database duplicate prevention across agent labels. No native platform installation, API authentication or remote worker connectivity verified. CLI runs locally and does not invoke AI platforms or submit applications. Daily scheduling and shared discovery cache pending.

## Gmail tracking foundation
- Added explicit desktop OAuth setup with Gmail read-only scope, bounded metadata retrieval (30 days, up to 500 messages), subject-based classification and unique company/title matching. All events require review; no application status automatically changed. Message bodies and subjects not persisted.
- Setup: install requirements-gmail.txt; enable Gmail API in Google Cloud, configure desktop OAuth client and place credentials at private/gmail_client.json; run python gmail_client.py --authorize, then python gmail_client.py. Tokens stay in ignored private directory. Desktop OAuth only; Android/headless setup pending.
- Nineteen tests passed using synthetic mail. Google dependencies not installed in checked Python environment; live OAuth and sync unverified. No email sent or accessed. Follow-up drafting and report integration pending.

## Daily reporting foundation
- Persisted per-run discovery metrics and added IST daily consolidated and per-agent JSON reports. Run python reporting.py --db private/jobs.sqlite; outputs under ignored reports/YYYY-MM-DD/.
- Reports include reservation and submission shortfalls, job details, source, current state, within-run duplicates, errors and unverified daily email hints. Unknown contacts/application URLs remain null. Discovery counts are observations, not globally unique counts; historical states are current snapshots. Older runs lack metrics. No automatic delivery or live submission.
- Twenty tests passed including synthetic report generation logic. Daily scheduler and Android deployment pending.

## Priority change: portal feasibility before scheduler
- Added public Lever posting lookup with identity and hosted apply URL validation, and portal_check.py for Greenhouse/Lever inspection and unsupported portal handoff.
- Live Palantir Lever board returned 308 listings; one posting lookup returned a verified hosted apply URL. 22 unit tests passed. No candidate data transmitted or application submitted.
- Employer-authorized API credentials or permitted candidate browser workflows are required for actual submission. Prioritize end-to-end authorized application proof before scheduler/deployment. LinkedIn/Naukri/Indeed submission unsupported; no bypass. Resume and verified candidate answers still needed.

## Browser portal feasibility
- Installed Playwright 1.65.3 into ignored private/browser_deps; used existing Edge Chromium. Set PYTHONPATH to that directory or install requirements-browser.txt in an isolated environment.
- Added read-only hosted ATS inspection, local synthetic field filling and file attachment test. 23 tests passed with browser dependency enabled. Live Lever and Greenhouse pages returned HTTP 200 and exposed form controls (Greenhouse 36). No remote fields filled, no candidate data uploaded, no submissions.
- Run python -m portals.browser URL. Inspector enumerates controls, not complete question semantics; custom groups, iframes, consent and remote submission remain pending. Browser permission and verified candidate details required before actual application.

## Dynamic form planning
- Added form schema extraction, conservative Lever/Greenhouse aliases, review queue for unknown controls, local-only text/select/radio/checkbox/file execution and native validation. PDF/DOCX extensions accepted; real synthetic DOCX attachment tested. No remote writes or submission.
- Installed python-docx in private/browser_deps after initial missing dependency failure. All 24 tests passed. Live read-only planning: Lever HTTP 200, 77 controls, 59 review entries; Greenhouse HTTP 200, 35 controls, 35 review entries. Empty candidate answers produced zero actions on both.
- Custom question semantics, explicit candidate answer mapping, PDF attachment test, multi-step workflow and submission permission/confirmation remain pending. Review entries include optional controls; readiness is conservative. Plan values contain candidate data and must remain private.

## Submission lifecycle simulation
- Added submission.py with durable simulated attempt reservation, owner validation, atomic duplicate prevention and simulated confirmation/unknown outcomes. Receipt hash only; no live transport, no genuine confirmation, no changes to actual application status or reporting counts.
- 26 tests passed including concurrent attempt prevention and uncertain outcome handling. In-flight attempts remain blocked after interruption; reconciliation UI not implemented.
- P0 acceptance remains a permitted real application using verified candidate details and resume. Do not mistake simulation for production submission.

## AI gateway phase 1
Added Gemini HTTPS generateContent transport, explicit free-tier configuration gate, synthetic connectivity probe and token usage metadata. Two mocked tests; 28 total tests passed. No API credentials detected; no live model call, no billing verification, no candidate data sent. Antigravity CLI and OpenAI connection pending. Free-tier confirmation is operator attestation, not a provider-enforced spending cap.

## Live AI connectivity
Gemini 3.1 Flash-Lite synthetic probe succeeded (19 tokens) with confirmed free-tier project. Antigravity CLI 1.5.27 account quota and model listing succeeded; headless synthetic probe using Gemini 4 Hydrogen Low returned SUCCESS (26618 tokens), API keys removed from child environment. Added isolated synthetic probe adapter and mocked tests. CLI warned plan mode ineffective with slash expansion disabled; sandbox is not a guarantee of isolation. No candidate data intentionally sent. ChatGPT Cloud and actual skill/task integration remain pending.

## ChatGPT challenge bridge
Added expiring single-use synthetic challenge and response validation backed by private SQLite. This is a local roundtrip protocol, not a provider-authenticated API or autonomous cloud transport. Scheduled task status retrieval returned action-not-found; cloud execution remains unverified. Updated provider manifest to distinguish live synthetic probes from pending cloud verification.

## Synthetic provider coordination
Added Coordinator with atomic per-provider IST daily attempt budgets (default one probe), durable run states, allowlisted usage counters, and failure isolation. ChatGPT responses remain bridge_only, not cloud-authenticated. Tests use fixtures; no new live provider calls. This is probe coordination only, not job allocation or provider-enforced quota monitoring.

## Unified live provider CLI
Added explicit opt-in provider_cli.py and tests. All 35 tests passed. Live coordinated Gemini and Antigravity probes validated on 2026-12-09, persisted run IDs 1 and 2 with 19 and 26469 total tokens respectively. ChatGPT unavailable without challenge response; scheduled cloud execution remains unverified. No candidate data intentionally transmitted or applications submitted.

## Synthetic shared skill contract
Added skill_execution.py and tests; 37 tests passed. Fixed fictional skill fixture validates exact matched/missing evidence and computes 50% below 55% threshold. Gemini live skill call timed out; no successful live skill execution claimed. Antigravity and ChatGPT skill transport still pending. No real candidate data sent.

## Live synthetic skill adapters
Added live_skill.py with at most two Gemini attempts on TimeoutError, restricted Antigravity subprocess environment, structured failure output and interactive ChatGPT validation. 39 tests passed. Interactive ChatGPT fixture validated 50%; Gemini live skill returned RuntimeError, Antigravity returned JSONDecodeError. Neither live skill is verified. Error diagnostics need refinement; no production task allocation or candidate data transmission. Skill calls are separate from probe budget ledger.

## Provider diagnostics and parsing
Added strict fenced JSON parsing and allowlisted diagnostics. Full suite 40 tests passed before diagnostic allowlist expansion; targeted tests rerun. Live Antigravity skill validated 50 percent; Gemini returned ValueError, exact cause remains unknown. Skill quota integration pending.

## Gemini structured output and dynamic skill validation
Gemini responseSchema enforced; live synthetic skill validated 50 percent. Dynamic explicit skill lists supported by local prompt and validator, not yet wired into live adapters. No candidate data sent. Shared skill quota integration pending.
