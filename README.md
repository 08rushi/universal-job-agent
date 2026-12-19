# Universal Job Agent

A Python job-search assistant for a single private SQLite workspace. It discovers vacancies, screens verified facts, reserves jobs across three agent identities and produces daily reports. The scheduled path runs in dry-run mode. A reservation, candidate report or HTTP acknowledgement does not establish a verified application.

## Android deployment

Run `python android_deploy.py trial` in the reviewed checkout to exercise an isolated schedule, duplicate prevention and reporting. The [Android activation guide](deployment/README.md#phase-9-android-activation) covers the public rehearsal, private primary, device verification and removal. The pilot still requires a candidate-approved posting and independent review.

## Production checks

The [public feed monitor](https://github.com/08rushi/universal-job-agent/actions/workflows/public-feeds.yml) exercises the GitLab and Zoox adapters independently of private workers. Run `python production.py` on the primary to check local evidence without starting a job or sending data. See [Phase 8 operations](deployment/README.md#phase-8-production-checks) for the limits and rollback steps.

## Release readiness

The [one-application pilot and recovery guide](docs/RELEASE.md) covers candidate approval, independent receipt review, offline recovery and audit. Only synthetic trials are complete. Live expansion remains disabled.

## Daily operation

Follow the [single-host runbook](deployment/README.md) for the disabled-by-default Termux runner, provider checks, Gmail setup and recovery. Run `python operations.py --check` before scheduling. The live Android and OAuth trials remain pending.

## Local dry run

Use Python 3.12 in an isolated environment. Run from the repository root. Keep the verified profile, resume, answers, mailbox credentials and database under ignored private/ storage. Never commit them.

1. Install resume readers and receipt verification dependencies with `python -m pip install -r requirements.txt`. Read-only Gmail access has separate dependencies in requirements-gmail.txt.
2. Copy profile.example.json to private/profile.json and enter verified skills and experience. Save an authorized JSON array of listings to private/jobs.json.
3. Run `python agent_cli.py --agent gemini --json private/jobs.json` and then `python reporting.py`. The agent name identifies a reservation owner. No model call is needed. Reports are written under reports/YYYY-MM-DD/.
4. For approved public feeds use `--greenhouse BOARD COMPANY` or `--lever BOARD COMPANY us` (or eu). Missing salary, skills or other facts may require review. Optional AI analysis is advisory and must use public text only.

The target is 12-15 applications per agent per day, subject to eligibility. Default reservation capacity is 15. Full-time roles require at least 55% skill overlap and confirmed annual pay of INR 10 lakh. Pune and fully remote roles rank first. Remote roles need explicit India eligibility. Other locations require verified eligibility and rank after Pune and eligible remote roles. Three years is a preference. The employer minimum remains binding.

See [discovery and vacancy review](docs/DISCOVERY.md) for a reproducible CLI example, evidence rules, deduplication, reporting and database upgrade notes.

## Application preparation

Follow the [candidate workflow and portal matrix](docs/APPLICATIONS.md) for read-only inspection, reviewed questions, attachment limits, local previews, explicit handoff, interruption recovery and candidate reports. Greenhouse and Lever support preparation. Direct company sites require reviewed hosts. Unsupported portals stay manual. No candidate data is entered into a hosted form by this workflow.

## Verification

Install browser fixtures with `python -m pip install -r requirements-browser.txt`. Windows defaults to installed Edge. On Linux use `python -m playwright install --with-deps chromium`. Set JOB_AGENT_TEST_BROWSER to chromium to select Playwright Chromium on Windows. Run `python -m unittest discover -v`. Without Playwright, browser fixtures skip. CI requires a full run with no skips.

## Operating limits

Use one active host. Keep live submission disabled. The separate Greenhouse employer API path requires employer credentials and explicit approval. It has no verified production pilot. Do not supply live credentials to tests. Never retry an uncertain application automatically.

See the [roadmap](DEVELOPMENT_ROADMAP.md), [Termux runbook](deployment/README.md), [working rules](WORKING_RULES.md), [architecture](ARCHITECTURE_RULES.md) and [historical evidence](PROJECT_STATUS.md).
