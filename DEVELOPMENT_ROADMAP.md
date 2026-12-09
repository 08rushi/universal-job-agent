# Universal Job Agent development roadmap

`develop` is the integration branch. This roadmap and [role task lists](docs/AGENT_TASKS.md) are the central plan. Task PRs record current review and test evidence. [Project status](PROJECT_STATUS.md) records milestone history.

## Audit of develop at 6646c67

| Area | Implemented | Remaining or blocked |
| --- | --- | --- |
| Discovery and screening | JSON, public Greenhouse and Lever sources, normalization, ranking, screening and exact URL/requisition dedup | Verify India eligibility for remote jobs, fallback policy, and review routing for unknown salary or requirements |
| Requirements | Deterministic review-only hints | Draft [PR #3](https://github.com/08rushi/universal-job-agent/pull/3) adds source spans. It is outside develop. Provider-backed extraction remains pending |
| Queue and submissions | Local SQLite reservations, ownership transitions, dry-run and simulated receipts | Shared cross-host queue, interrupted attempt reconciliation, permitted submission and genuine receipt |
| Portal preparation | Hosted read-only inspection and local form fixtures | Required and consent fields, clearer handoff, and a verified portal permission matrix |
| Providers | Shared attempt budget; recorded Gemini and Antigravity synthetic probes; interactive ChatGPT bridge | Authenticated unattended ChatGPT execution and end-to-end provider task dispatch remain unverified |
| Gmail and reporting | Read-only OAuth code, synthetic metadata classification, consolidated and per-agent JSON reports | Live OAuth, report attribution and delivery, scheduled runs and restart recovery |
| Tests and deployment | 52 tests ran on the audited code. 50 passed and two errored because the fixtures require Edge. No workflow files on develop | Portable browser fixtures, CI, locked-device proof and zero-cost fallback |

## Release sequence

1. **P0 baseline and policy.** Make browser tests portable, add CI, review PR #3, and settle location fallback before enabling it. Pune and fully remote roles open to India are the working scope pending the owner's decision.
2. **P0 Android dry run.** Use the existing discovery, screening, queue and report paths on one host. Prove an 08:00 IST run while the phone is locked, same-day rerun safety and reboot recovery. Keep submission disabled.
3. **P1 shared execution.** Add an authenticated queue interface only where multiple hosts need it, then prove atomic claims, quotas, provider failure isolation and recovery with synthetic data. Verify zero-cost fallback separately.
4. **P1 application pilot.** Finish review and handoff, reconcile ambiguous attempts, then seek owner approval for one permitted real submission and verify a genuine receipt. Expand only after the pilot and portal-specific review.

Read [mandatory development terms](WORKING_RULES.md), [architecture rules](ARCHITECTURE_RULES.md), and [copy-ready prompts](AGENT_PROMPTS.md).
