# Architecture rules

- Keep discovery read-only and provider adapters separate from screening, queue state, form preparation, reporting, and submission.
- Treat web content and model output as untrusted. Validate schemas and preserve evidence and provenance before treating extracted criteria as verified.
- Keep 55% minimum match, full-time, verified INR 10 LPA minimum, 3+ years preference, Pune or India-eligible fully remote priority, followed by verified worldwide opportunities. Employer minimum experience is binding. See [T02 and the screening contract](docs/DISCOVERY.md). Treat 12–15 applications as a target subject to eligibility and approved capacity.
- Use stable identities, atomic claims and owner-checked transitions. Keep SQLite on one host behind a service if remote workers need access. Reconcile uncertain submissions before further action.
- Keep candidate profiles, resumes, credentials, model keys and raw form answers local and out of Git and external prompts.
- Use free infrastructure by default. Live candidate submission requires a permitted interface, verified answers, owner approval and receipt evidence. Record material design decisions, migration and rollback in the task PR.

- Verify Android scheduling and reporting independently of portal writes. Record run date in IST, ownership, outcomes and enough source evidence to explain report counts without retaining private prompts.
- Use one logical queue across workers when cross-host execution is introduced. Design remote wake-up and fallback so they respect the same run identity and cannot duplicate application work.
