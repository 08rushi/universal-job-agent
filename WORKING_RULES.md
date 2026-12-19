# Development rules and terms

- Work only in this repository. Read the task, relevant code and tests. Reuse existing contracts and confine edits to the acceptance criteria.
- Synchronize from develop first. Use feature/lead-agent or feature/cloud-agent for assigned code and docs/agent-team for documentation. Keep develop as the integration branch. Commit tested changes and push only the assigned branch. Open a PR to develop naming the task, head SHA, checks, and blocker or limitation.
- Authors keep implementation and review evidence on the PR. The lead reviews exact head, requests specific fixes on the same branch, or approves and merges after required checks pass. Material new commits require re-review; authors need an independent reviewer.
- The architect also reviews changes affecting shared contracts, schemas, migrations, multiple subsystems, or batches too broad for a single routine review. On merged work, leave optimization findings on the original task or linked PR and open a follow-up with evidence if warranted.
- The author confirms acceptance and posts next task when approved. The lead marks the roadmap complete after merge; the author immediately branches from the updated develop for the next ready task. During review, handle independent review, diagnostics, or documentation already in scope.
- Use GitHub PR events and notifications for review, changes requested, merge, and check failure. A runner must be explicitly connected to invoke an agent on those events. Until verified, use GitHub notifications and a human relay. Acknowledge on the next active check, escalate unresolved blockers to the lead, and pick up independent approved work.
- Report in one line: task, status, SHA or PR, checks, blocker or next action. Put substantive review findings in PR comments with file and line. Use bounded commands and concise output; stop when acceptance checks pass.
- Consult ARCHITECTURE_RULES.md for data handling, product constraints and the submission gate. Keep secrets, private data and generated run artifacts out of Git. Escalate scope, cost and permission decisions to the owner.

## Dispatch and completion

- GPT 2 owns assignment and review routing. Keep one active implementation task per agent, plus independent reviews. Coordinate ownership before sharing a branch. Fast-forward it after merge.
- Track READY, IN PROGRESS, REVIEW, CHANGES REQUESTED, APPROVED, MERGED or BLOCKED in the task PR or linked issue. On approval the author records verification and the next candidate. After merge the lead reconciles the central list, and the author takes the next assigned task from fresh develop.
- Route requests to the active session promptly. During review or a runner outage, work on independent assigned tasks. Continuous event dispatch requires verified runners and credentials. Until then the handoff uses GitHub notifications and a human relay.
- Use short updates and bounded tool output. Read only task-relevant code once orientation is complete. Preserve full evidence only where needed to reproduce a result. Ask for an owner decision when authorization, privacy, cost or product scope is unresolved.

## Operational safeguards

Never force-push, expose private files, bypass portal controls or synchronize a live SQLite database across active hosts. Test with synthetic inputs and mocked network by default. Run python -m unittest discover -v and disclose skips. Record migration and rollback steps. Do not bypass protected branch checks. Preserve the separation between reservations, simulations, candidate statements and verified receipts.
