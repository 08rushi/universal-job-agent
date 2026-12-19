# Discovery and screening

The agent reads authorized JSON exports and public Greenhouse or Lever boards. Only the agent runner records listing versions and review decisions. The standalone discovery CLI previews source data without modifying the ledger.

## Reproduce a review locally

Use a disposable working copy or a separate demo folder under private/. The following inputs are synthetic. Do not mix them with the production ledger.

Save private/demo/profile.json with this content.

```json
{"skills":["React","JavaScript"],"experience_years":2}
```

Save private/demo/jobs.json with this content.

```json
[{
  "company":"Example", "title":"Developer", "url":"https://example.invalid/jobs/42",
  "location":"Pune", "employment_type":"full-time", "minimum_experience":2,
  "description":"Required: React. Minimum salary INR 12 LPA."
}]
```

Run the following from the repository root. Replace SNAPSHOT with the identifier under review in the first result.

```sh
python agent_cli.py --agent gemini --profile private/demo/profile.json --db private/demo/jobs.sqlite --json private/demo/jobs.json --limit 0
python vacancy_review.py --db private/demo/jobs.sqlite --show SNAPSHOT
```

Read the full listing and verify the source. The text field combines the title, location, employment type and visible description. Copy exact quotes from that field. Save private/demo/decision.json with the real snapshot identifier in place of SNAPSHOT.

```json
{
  "snapshot":"SNAPSHOT", "reviewer":"demo-reviewer", "approved":true,
  "facts":{"required_skills":["React"], "annual_salary_min_inr":1200000},
  "evidence":{"required_skills":"Required: React", "annual_salary_min_inr":"Minimum salary INR 12 LPA"}
}
```

```sh
python vacancy_review.py --db private/demo/jobs.sqlite --profile private/demo/profile.json --approve private/demo/decision.json
python agent_cli.py --agent gemini --profile private/demo/profile.json --db private/demo/jobs.sqlite --json private/demo/jobs.json
python agent_cli.py --agent chatgpt --profile private/demo/profile.json --db private/demo/jobs.sqlite --json private/demo/jobs.json
python reporting.py --db private/demo/jobs.sqlite --output private/demo/reports
```

The first scan requires review. Approval re-screens the vacancy without claiming it. Gemini then reserves it and ChatGPT gets zero reservations. The consolidated report shows one reservation and zero submissions. A repeat run retains the existing reservation.

## Data and decisions

- Use `--greenhouse BOARD COMPANY` or `--lever BOARD COMPANY us` (or eu) in either discovery CLI. Use `--limit 0` with agent_cli.py to record and queue without allocating. Use discover.py for a read-only preview.
- Supply only verified structured facts in local exports. Imported facts are trusted assertions. Legacy JSON without minimum_experience means no stated minimum. An explicit null means unknown. The public adapters mark missing experience unknown. An employer minimum is binding. Three years is a preference.
- Require full-time employment, at least 55% of normalized required skills and a confirmed minimum annual INR salary of 1,000,000. Scores show matched and missing skills. Missing pay remains under review. A ceiling, foreign currency or monthly pay cannot establish the annual INR floor. A structured annual INR Lever range can supply the minimum.
- Prioritize Pune and fully remote jobs explicitly open to India. For remote roles, require fully_remote and india_eligible to be true. Other locations require location_eligible to be true. Check work authorization and geography yourself. A negative eligibility flag blocks selection. The rules detect common contradictory restrictions but cannot interpret every natural-language condition.
- Approve only missing facts. Allowed fields are required_skills, minimum_experience, annual_salary_min_inr, employment_type, location, fully_remote, india_eligible, location_eligible and employer_reference. Each needs a verbatim excerpt up to 2,000 characters. Use literal skill names, explicit years and an annual salary in INR or LPA. If the source lacks evidence, leave the field out. Unknowns stay in review. A new decision replaces the previous set of approved facts for that snapshot. The history is retained.
- A reviewer name is a local attribution, not a login. The reviewer is responsible for meaning, mandatory versus preferred qualifications, geographical restrictions and completeness. Optional Gemini or Antigravity output supplies hints only. Send only public descriptions to an explicitly enabled provider. No candidate profile is needed by the provider.
- A changed source payload creates a fresh snapshot. A stale decision cannot apply to the new version. A refreshed agent run allocates only current eligible results. Review does not release existing reservations or reset previous attempts.
- The queue checks stable employer and requisition keys, normalized listing and application URLs and a shared employer_reference scoped to the normalized company name. Supply the same employer-issued reference for copies on different sites. Similar titles alone are insufficient. Unrelated URLs without a shared identifier still need manual reconciliation.
- Daily reports count review, rejection and reviewed observations per run. Repeated scans can count the same vacancy more than once. Reservations and employer confirmations are separate.

## Storage and rollback

Back up the stopped single-host SQLite ledger before upgrading. New tables vacancy_snapshots, vacancy_decisions and vacancy_aliases are created automatically. Existing queue entries get alias records. Snapshots include public listing content and decisions, retained locally until the operator archives the database. Keep this database private. Stop scheduled work before rollback, retain the ledger and use the prior code only for offline inspection until reservations and attempts have been reconciled. Do not re-enable an older allocator against stale jobs.

## Validation on 19 December 2026

Read-only public checks used a synthetic profile, no provider calls and an allocation limit of zero. The final sample included 225 GitLab Greenhouse listings and 272 Zoox Lever listings. Of these, 468 needed review and 29 were rejected. No source errors occurred on those two boards. The earlier Sprinto and HighLevel Lever probes returned HTTP errors. Board availability and counts vary. Including Lever requirements sections increased listings with skill hints from 4 to 108 in the Zoox sample. This measures hint coverage only.

Run `python -m unittest test_phase2 -v` for controlled evidence, malformed data, duplicate prevention, stale approval, reporting, CLI and concurrent agent tests. Run `python -m unittest discover -v` with Playwright installed for the full suite.
