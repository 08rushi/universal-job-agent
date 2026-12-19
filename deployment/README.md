# Single-host operations

This runner performs discovery, screening, reservations, optional read-only mail sync and local reporting. It never sends mail or submits applications. Keep only one primary. An authenticated shared coordinator and verified zero-cost operation are prerequisites for adding a second host. No cloud resources are provisioned.

## Phase 9 Android activation

Use the reviewed develop checkout under Termux home. Do not unpack a release over a running checkout. Preserve the original ledger and stop other writers before upgrading. See the [recovery runbook](../docs/RELEASE.md). If this is the first installation, prepare the device and private configuration below before activation.

1. Run `python android_deploy.py trial`. The temporary fixture exercises the pre-08:00 boundary, one due run, duplicate handling, all four report files and replay protection. It needs no account or network connection.
2. Optionally run `python android_deploy.py public-trial` to use the public GitLab and Zoox sources with a temporary synthetic profile. Both rehearsals use a simulated IST clock and delete temporary state. Neither authorizes an application.
3. On the single primary with its own reviewed, enabled configuration, run `python android_deploy.py activate`. For a genuinely new primary only, append `--first-install` to initialize the ledger. If the primary has ever run, restore its original ledger instead. Scheduled ticks refuse to create a missing ledger. This checks the target and commands, configuration and existing ledger, runs the isolated fixture, invokes the boot script and verifies the managed entry and daemon. It does not supply missing private files. Avoid concurrent cron edits. If verification fails, the installer restores the previous crontab when unchanged since installation. Inspect the daemon and wake lock separately. Never stop a shared daemon to undo one entry.
4. After the next five-minute boundary run `python production.py`. The last_tick field contains only the most recent wrapper state, IST time and freshness within 15 minutes. A manual wrapper run also writes private/last_tick.json. This record alone cannot prove automatic execution, screen lock or reboot. Check the actual timestamps and report counts using the acceptance steps below. Missing mail, provider or pilot evidence keeps the full production check nonzero.
5. For the real application follow [the pilot runbook](../docs/RELEASE.md). The private scheduler does not submit. The browser inspection workflow requires a supported browser environment. The rehearsal does not establish Playwright availability on Android. Keep a single authoritative ledger and never synchronize a running database.

No ledger migration is required. To undo activation, follow Disable and roll back below. A previous release will ignore last_tick.json. Discard unconsumed preparation tokens across versions and preview again. Never reapply after an existing handoff.

## Prepare a private trial

1. Use a reviewed checkout at ~/universal-job-agent inside Termux private storage. Install Python, Git, Cronie, procps, Termux:API tools as needed for termux-wake-lock and a compatible Termux:Boot. Open Termux:Boot once. Confirm the wake-lock command works and allow background execution. A wake lock consumes power.
2. From the checkout run `umask 077`, `mkdir -p private` and `chmod 700 private`. Start with synthetic skills in private/profile.json and an authorized test array in private/jobs.json. Never use shared Android storage or Git to move secrets or ledgers.
3. Copy deployment/scheduler.example.json to private/scheduler.json. Leave mail and providers off for the first trial. Set sources to `[{"kind":"json","path":"private/jobs.json"}]`. Approved public alternatives use kind greenhouse or lever, board and company, with optional Lever region us or eu. Enable the primary only after checking that no other host is running.
4. Run `python operations.py --check`. This checks local inputs and selected dependencies without contacting services. It cannot prove authentication, cost, source availability or background execution. Run `python android_deploy.py trial` for an isolated trial. After activation, inspect `python scheduler.py --history` and reports/YYYY-MM-DD/consolidated.json. History is read-only. Manual and cron scheduler entry points require an existing ledger. Each of the three worker reports and the final consolidated file is replaced atomically. Delivery is local only.
5. Review `crontab -l` and existing boot scripts. Follow the activation procedure above. The installer preserves unrelated entries, refuses custom tick lines and checks the managed boot file. Avoid editing cron concurrently. It schedules one tick every five minutes. Use operations.py as the only scheduled entry point.

## Device acceptance and recovery

- Lock the screen before 08:00 IST. Record the release, device model, OS, clock, actual start and finish times, worker states and report totals. Check private/scheduler.log and its rotated .1 file (256 KiB threshold). Record no secrets or job contents. Confirm three distinct claims, no repeated allocation, correct shortfalls and zero submissions.
- Reboot and verify Cronie restarts. Repeat the tick on the same day and check unchanged run counts. On a separate trial boot late and verify same-day catch-up. Earlier days are never backfilled. A busy tick exits quietly. A crash releases the cycle lock. A missing report is rebuilt on the next tick without repeating completed claims.
- Failed or partial workers get no automatic same-day retry. A running record blocks its owner across days. Inspect the ledger and establish that the worker has stopped before `python scheduler.py --acknowledge-stopped YYYY-MM-DD AGENT`. Never clear claims to force a rerun. Run `python reporting.py --date YYYY-MM-DD` to refresh a snapshot after local decisions.
- Keep ai_providers empty unless explicitly authorized for public text. Mapping gemini to gemini requires GEMINI_API_KEY, JOB_AGENT_GEMINI_MODEL and JOB_AGENT_GEMINI_FREE_TIER=confirmed in the actual cron environment. Never put secrets in crontab. Antigravity requires the authenticated Windows CLI. ChatGPT is an interactive identity. Check analysis counters for actual model success, failure and budget exhaustion. Worker completion alone proves no model access.

## Gmail and review

Install requirements-gmail.txt on the approved host. Configure a desktop OAuth client in private/gmail_client.json. Run `python gmail_client.py --authorize` interactively and check the read-only grant. Protect private/gmail_token.json with mode 600 and revoke access if compromised. Desktop authorization on Android remains unverified. Leave gmail false without an approved local token.

Run `python gmail_client.py` manually or enable gmail for daily sync. The first sync searches 30 days of selected subject terms. Subsequent windows overlap by one hour. The local cursor binds to the first mailbox. For an existing ledger with mail, independently verify that it belongs to the authorized account before running `python gmail_client.py --confirm-existing-mailbox` once. The scheduled runner refuses to bind legacy mail automatically. Up to five pages of 100 IDs are processed per call. A failed page replays with ID deduplication. Use `python operations.py --resume-mail` for today's failed or truncated sync. For an expired page token use `python gmail_client.py --restart-window` to reread that window. Review the next completed window for more recent mail. The filter may miss messages. The report separates newly_imported_hints by import day from email_hints by receipt day. These counts can overlap.

Use `python gmail_review.py --pending`, then --match MESSAGE JOB or --dismiss MESSAGE after inspection. --draft MESSAGE prints a local draft with no recipient. --prune-dismissed 90 deletes only local events dismissed more than 90 days ago. Pending and matched items remain. Protect backups and reports separately. No bodies or subject text are kept in the ledger. Treat classifications and reviewed confirmations as hints until an employer receipt is independently verified.

## Disable and roll back

Set enabled false, run `python deployment/install.py --remove` from the installed revision and wait for workers to stop. Check for other users of the wake lock before releasing it. The installer leaves Cronie and unrelated jobs alone. Before upgrade, stop all writers and back up private storage securely. This version adds daily_operations, mail_imports and gmail_cursor on demand, plus a separate cycle.sqlite lock file. Older code ignores the new tables. Roll back code while retaining current claims and provider budgets. Never restore a stale snapshot over newer activity or copy live SQLite files. Keep the old host stopped during recovery.

## Phase 8 production checks

### Public sources

The public-feeds workflow runs on relevant develop pushes, manual dispatch from develop and a daily schedule requested for 01:47 UTC (07:17 IST). GitHub can delay scheduled runs. It is limited to the public upstream repository, a standard Ubuntu runner and read-only repository access. It uses the GitLab Greenhouse and Zoox Lever public boards. No credentials, candidate profile, application ledger, artifacts or model calls are needed. This workflow cannot take over the private worker. See [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) before changing runner type or repository visibility.

Run `python public_feeds.py` to reproduce it. Empty results, a malformed response or a rate limit produce a failing check. Inspect source availability before retrying. A failed monitor never authorizes another application attempt. Disable Public feed health in Actions to stop future runs. The private scheduler fetches each configured public source once per worker pass and shares that result. A failed fetch marks the affected pass partial.

### Primary host

Run `python production.py` from the primary checkout. It reads local evidence without invoking OAuth, provider calls or submission. It prints dates, flags, and validated provider labels only. Nonzero exit indicates missing evidence or pending reconciliation. It cannot witness a locked screen, prove reboot behavior, establish reviewer identity or authorize expansion.

- scheduler_configured covers local settings and selected dependencies. termux_installed checks the expected boot file, cron entry and running daemon. Verify locked-screen and reboot behavior separately using the checklist above.
- today_complete compares today's three worker states and published metadata with the daily reports. Disabled mail can coexist with a completed dry run. gmail_synced needs a completed sync and a closed cursor.
- validated_today lists actual response_validated records. The current interactive ChatGPT bridge cannot establish autonomous operation. The Antigravity adapter still requires Windows. All-provider verification remains open on Android.
- private_resume_present and reviewer_key_present check local presence and format only. pilot_verified requires the signed evidence and matching reports described in the [release runbook](../docs/RELEASE.md). A real trial still requires the exact approved posting, candidate-controlled handoff and independent review. Never copy test data into the primary ledger.

If an authorized free-tier Gemini project is available but Cronie lacks the interactive environment, set gemini_credentials to private_file in private/scheduler.json and enable the existing gemini mapping. Create private/gemini.json locally with exactly three string fields named GEMINI_API_KEY, JOB_AGENT_GEMINI_MODEL and JOB_AGENT_GEMINI_FREE_TIER. Set the last to confirmed only after verifying the cost constraint. Protect the directory with mode 700 and the file with mode 600. Both operations.py and scheduler.py scope this file to the Gemini worker. No credentials are copied to crontab or other workers. To roll back, remove the provider mapping, restore environment mode and revoke unused credentials. No database migration is needed.
