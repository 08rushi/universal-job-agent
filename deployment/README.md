# Single-host operations

This runner performs discovery, screening, reservations, optional read-only mail sync and local reporting. It never sends mail or submits applications. Keep only one primary. An authenticated shared coordinator and verified zero-cost operation are prerequisites for adding a second host. No cloud resources are provisioned.

## Prepare a private trial

1. Use a reviewed checkout at ~/universal-job-agent inside Termux private storage. Install Python, Git, Cronie, procps, Termux:API tools as needed for termux-wake-lock and a compatible Termux:Boot. Open Termux:Boot once. Confirm the wake-lock command works and allow background execution. A wake lock consumes power.
2. From the checkout run `umask 077`, `mkdir -p private` and `chmod 700 private`. Start with synthetic skills in private/profile.json and an authorized test array in private/jobs.json. Never use shared Android storage or Git to move secrets or ledgers.
3. Copy deployment/scheduler.example.json to private/scheduler.json. Leave mail and providers off for the first trial. Set sources to `[{"kind":"json","path":"private/jobs.json"}]`. Approved public alternatives use kind greenhouse or lever, board and company, with optional Lever region us or eu. Enable the primary only after checking that no other host is running.
4. Run `python operations.py --check`. This checks local inputs and selected dependencies without contacting services. It cannot prove authentication, cost, source availability or background execution. Run `python operations.py` for a manual trial after 08:00 IST. Inspect `python scheduler.py --history` and reports/YYYY-MM-DD/consolidated.json. Each of the three worker reports and the final consolidated file is replaced atomically. Delivery is local only.
5. Review `crontab -l` and existing boot scripts. Run `python deployment/install.py` and then `sh deployment/termux-boot.sh`. The installer preserves unrelated entries, refuses custom tick lines and checks the managed boot file. Avoid editing cron concurrently. It schedules one tick every five minutes. Use operations.py as the only scheduled entry point.

## Device acceptance and recovery

- Lock the screen before 08:00 IST. Record the release, device model, OS, clock, actual start and finish times, worker states and report totals. Check private/scheduler.log and its rotated .1 file (256 KiB threshold). Record no secrets or job contents. Confirm three distinct claims, no repeated allocation, correct shortfalls and zero submissions.
- Reboot and verify Cronie restarts. Repeat the tick on the same day and check unchanged run counts. On a separate trial boot late and verify same-day catch-up. Earlier days are never backfilled. A busy tick exits quietly. A crash releases the cycle lock. A missing report is rebuilt on the next tick without repeating completed claims.
- Failed or partial workers get no automatic same-day retry. A running record blocks its owner across days. Inspect the ledger and establish that the worker has stopped before `python scheduler.py --acknowledge-stopped YYYY-MM-DD AGENT`. Never clear claims to force a rerun. Run `python reporting.py --date YYYY-MM-DD` to refresh a snapshot after local decisions.
- Keep ai_providers empty unless explicitly authorized for public text. Mapping gemini to gemini requires GEMINI_API_KEY, JOB_AGENT_GEMINI_MODEL and JOB_AGENT_GEMINI_FREE_TIER=confirmed in the actual cron environment. Never put secrets in crontab. Antigravity requires the authenticated Windows CLI. ChatGPT is an interactive identity. Check analysis counters for actual model success, failure and budget exhaustion. Worker completion alone proves no model access.

## Gmail and review

Install requirements-gmail.txt on the approved host. Configure a desktop OAuth client in private/gmail_client.json. Run `python gmail_client.py --authorize` interactively and check the read-only grant. Protect private/gmail_token.json with mode 600 and revoke access if compromised. Desktop authorization on Android remains unverified. Leave gmail false without an approved local token.

Run `python gmail_client.py` manually or enable gmail for daily sync. The first sync searches 30 days of selected subject terms. Subsequent windows overlap by one hour. The local cursor binds to the first mailbox. Verify any existing mail ledger belongs to that mailbox before upgrading. Up to five pages of 100 IDs are processed per call. A failed page replays with ID deduplication. Use `python operations.py --resume-mail` for today's failed or truncated sync. For an expired page token use `python gmail_client.py --restart-window` to reread that window. Review the next completed window for more recent mail. The filter may miss messages.

Use `python gmail_review.py --pending`, then --match MESSAGE JOB or --dismiss MESSAGE after inspection. --draft MESSAGE prints a local draft with no recipient. --prune-dismissed 90 deletes only local events dismissed more than 90 days ago. Pending and matched items remain. Protect backups and reports separately. No bodies or subject text are kept in the ledger. Treat classifications and reviewed confirmations as hints until an employer receipt is independently verified.

## Disable and roll back

Set enabled false, run `python deployment/install.py --remove` from the installed revision and wait for workers to stop. Check for other users of the wake lock before releasing it. The installer leaves Cronie and unrelated jobs alone. Before upgrade, stop all writers and back up private storage securely. This version adds daily_operations and gmail_cursor on demand, plus a separate cycle.sqlite lock file. Older code ignores the new tables. Roll back code while retaining current claims and provider budgets. Never restore a stale snapshot over newer activity or copy live SQLite files. Keep the old host stopped during recovery.
