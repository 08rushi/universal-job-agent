# Delivery roadmap

Use this page for current work, [role assignments](docs/AGENT_TASKS.md) for ownership and [project status](PROJECT_STATUS.md) for historical evidence. Earlier milestone descriptions record conditions at the time they were written.

## Phase 2 delivery

L03 now covers local evidence review, versioned decisions, re-screening, India-aware remote eligibility, verified worldwide fallback, employer minimum experience, duplicate prevention and reporting. See the [review workflow and validation](docs/DISCOVERY.md). Missing facts require evidence. The public sample produced no eligible jobs and the controlled workflow produced one reservation across two agents.

## Phase 1 integration baseline (historical)

| Track | Included | Acceptance still needed |
|---|---|---|
| L01, L02, B01, B02 | Atomic provider budgets, deterministic evidence, Gemini and Antigravity extraction using shared visible text | Verify real public vacancy coverage and semantics before accepting any facts |
| C01, L03 | JSON, Greenhouse and Lever discovery, screening, advisory scoring, configurable daily reservations | Review and persist missing structured facts, then re-screen |
| L04 | Durable simulation events, recovery and duplicate guards across attempt paths | Mock the employer transport and verify receipt attribution and recovery |
| L05 | Single-host IST scheduler, disabled example and Termux scripts | Locked-device, missed-run, reboot and failover evidence. Unattended ChatGPT remains unverified |
| L06 | Read-only mail sync, local review, drafts, per-agent and consolidated reports | OAuth pilot, token protection, retention, verified confirmations and report delivery |
| C02, D01 through F21.03 | Hosted inspection, local conditional controls, reviewed handoff, company mappings and gated Greenhouse API code | Resolve required questions and validate current live forms with permission. See [inspection records](PORTAL_VALIDATION.md) |
| C04 | Browser fixtures and CI workflow | Verify remote checks, dependency review, performance baseline and branch protection |

## Release order

1. **Phase 2 / L03 completed**. Keep the evidence and reservation checks green as adapters change.
2. **Phase 3 / C02 and C03**. Verify the complete candidate handoff, resume integrity, conditional questions and consent review. Document permitted actions for LinkedIn, Naukri, Indeed, Ashby, Workday, Workable and direct company sites. Keep unsupported routes manual.
3. **Phase 4 / L05 and L06**. Demonstrate 08:00 IST scheduling and recovery on one Android device, independent provider operation, read-only mail and correct reporting. Require an authenticated coordinator and zero-cost proof before adding another host.
4. **L07 release gate**. Review privacy, migration and rollback. Obtain explicit approval for one permitted real application. Link a genuine receipt to that job, show that retries stay blocked on uncertain results and verify the report before expanding.

## Integration history

Phase 1 includes PR #2 (team workflow), #3 (listing evidence), #4 (AI extraction), #5 including #6 (screening and simulation), L05 at 37d7392, #7 including #8 (mail and assisted applications), and the continuation through efaf843. PR #3 and #4 share one bounded parser. The earlier L01-C01 baseline was 6646c67. Consult Git history for the original milestone checklists.
