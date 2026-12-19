# Single-host deployment (dry-run only)
Not installed or verified on Android. Do not enable two hosts concurrently.
1. Clone the reviewed release into ~/universal-job-agent in Termux. Install python, git, cronie and Termux:Boot from compatible trusted distributions.
2. Create private/ with mode 700. Transfer verified profile securely, never via Git. Copy deployment/scheduler.example.json to private/scheduler.json, choose authorized sources and set enabled true only after review. JSON source: kind=json,path=private/jobs.json; Greenhouse: kind=greenhouse,board,company; Lever: kind=lever,board,company,region=us or eu.
3. Keep ai_providers empty initially. Gemini requires the existing free-tier attestation, model and key in the cron process environment. Antigravity Windows CLI has no verified Android runtime. ChatGPT agent label is not autonomous ChatGPT execution.
4. Run python scheduler.py manually after 08:00 IST, then python scheduler.py --history. This reserves jobs only. Use a test profile and fixture first.
5. Install boot script in ~/.termux/boot/ with executable permission; open Termux:Boot once. Add the following line using crontab -e, preserving other jobs:
   */5 * * * * sh "$HOME/universal-job-agent/deployment/termux-tick.sh"
6. Start crond if not running; verify locked-screen and reboot behavior, unrestricted battery settings and background permissions. Wake lock uses battery. Rotate private/scheduler.log locally; no secrets should be written.
7. Same-day missed ticks catch up after 08:00 IST; no historical backfill. Failed/partial runs are not retried automatically. Running records survive restart and block that agent until operator confirms old worker stopped, then python scheduler.py --acknowledge-stopped YYYY-MM-DD AGENT. No same-day rerun. Other agents can continue.
8. Disable by setting enabled false and removing the cron entry. Stop active worker before transferring host ownership. Never copy an active SQLite database. No automatic failover: independent cloud host needs a shared transactional coordinator, authorized transport, durable secrets, zero-cost verification and offline acceptance. No cloud resources provisioned.
