# Release and pilot runbook

## Phase 5 / L07

Status remains **awaiting a real candidate-approved trial**. Tests use synthetic identities, ephemeral reviewer keys and mocked transport. Keep live automation off. No application is transmitted by the pilot commands. The candidate controls the employer site.

### Before the handoff

1. Install requirements.txt and requirements-browser.txt in the reviewed Python 3.12 environment. Keep private/ owner-only. Use the single existing ledger. Review [deployment prerequisites](../deployment/README.md), check storage space and take an offline backup. Do not use an empty ledger to bypass historical attempts. A prior assisted or employer API attempt requires a separate history review and blocks this first-pilot path.
2. Verify a current eligible vacancy, the application URL, employer permission, profile, resume version, field mappings, manual questions and consent with the candidate. Follow [application preparation](APPLICATIONS.md) through preview. Stop if any required information is uncertain. Do not share answers, account credentials, keys or employer evidence in GitHub.
3. Identify an independent reviewer authorized to witness the candidate's employer portal. On their separate private installation the reviewer runs `python receipt_review.py init` and protects the encrypted private/reviewer.pem and passphrase. Verify the printed public key directly with that person through a trusted channel. Save only the 64 lowercase hex characters in the candidate's private/reviewer.pub. Independence depends on this check. No software check proves that the reviewer is independent or that a portal is genuine.
4. Use the existing prepare command with the additional --pilot flag. Check the displayed identity, owner, destination, resume digest, review digest and key. Only the candidate approving this exact application should enter `APPROVE ONE PILOT`. The latest form and local inputs are checked again. The transaction records the approved handoff and blocks all further attempts in this ledger, including after verification. The owner must use the pilot flag for this trial. Ordinary preparation cannot retrospectively create pilot approval.

### One candidate action and independent review

- Complete the approved form personally on the official site once. Record an interruption with assisted_cli.py interrupt when uncertain. Check the existing application with the employer before taking any further action. Never repeat submission to obtain evidence.
- Only after confirming submission use assisted_cli.py attest and enter the exact employer reference at the hidden prompt. Run `python pilot.py challenge` and securely provide its JSON as private/challenge.json on the reviewer's installation. The challenge contains private job metadata and digests. Never post it publicly.
- The reviewer must witness the correct candidate, employer, posting, submitted state, reference and exact timestamp in the authentic employer portal. The candidate can display this without sharing credentials. If any of these are missing, leave the outcome unverified. Run `python receipt_review.py sign` on the reviewer's machine. Check the challenge, type VERIFIED and enter the independently observed reference and timestamp with UTC offset. Return only private/receipt.json securely.
- Run `python pilot.py reconcile` on the candidate installation with that file in private/. This validates the pinned reviewer's Ed25519 signature, exact job, owner, handoff nonce, resume, review, reference digest and time. The private ledger stores the signed statement for revalidation. No raw reference, resume or answers enter the proof. Protect the original evidence separately. A reviewer signature documents a human check. It does not represent an employer-issued digital signature.
- If cron is busy or writing reports fails, repeat only reconciliation with the same document. Replaying identical proof refreshes reports without adding a submission. Conflicting evidence requires investigation. The report counts independently reviewed receipts by actual IST submission day. Job details remain on the allocation day. The direct employer_verified flag stays false. Email, candidate statements, HTTP success and simulation alone count zero. Never treat synthetic evidence as a real pilot.

## Phase 6 follow-on / offline recovery

Run `python recovery.py backup --writers-stopped` only after disabling cron and stopping every writer, including provider processes. Existing jobs.sqlite and optional provider_runs.sqlite are locked and backed up using SQLite into private/recovery-backup. Ensure the provider ledger is present if providers have run. The manifest detects accidental changes. It cannot authenticate an untrusted backup. Protect backups like the original databases. Keep separately encrypted copies of necessary profile files and credentials. No tokens, resumes or separate private files are copied by this command.

Run `python recovery.py drill` to validate and stage into a new private/recovery-drill. It rebuilds the receipt reports under recovery-drill/reports and checks them against the restored ledger. It never activates a host. Existing destinations are refused. Securely archive prior runs before repeating. Check outstanding attempts, provider budget and schedule claims before any manual recovery. Never restore an older snapshot over newer activity. Keep both hosts stopped if history is uncertain. The original primary remains the sole authority.

## Phase 7 follow-on / operational checks

Run `python recovery.py audit` against the active private ledger. It checks database integrity, outstanding attempts, the signed proof and agreement of the consolidated and three worker reports on both relevant dates. Exit 1 indicates an unresolved attempt or missing or inconsistent pilot reports. Exit 2 means the check could not complete. A clean audit only establishes local consistency. External acceptance still needs device and restart evidence, authorized provider and mail trials, and separate review before expansion. The tool never authorizes expansion. Keep secondary hosts disabled until a shared authenticated coordinator and zero-cost operation are demonstrated.

## Migration and rollback

The pilot adds pilot_approval and pilot_receipts on demand. Existing attempts never gain verification automatically. The pilot guard is scoped to one ledger. Stop all workers before downgrading. Earlier software cannot enforce the pilot lock or interpret receipt counts. Preserve the current ledger, signed evidence and provider budgets, keep application paths disabled, and reconcile outstanding outcomes before resuming on a compatible release. Code rollback cannot retract an application.
