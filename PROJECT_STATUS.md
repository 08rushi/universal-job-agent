# Project status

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
