# Copy-ready agent prompts

Prefix each role prompt with: Read AGENTS.md and your READY roadmap task. Work only within scope, reuse existing code, check acceptance, and reply in one line with task, status, SHA or PR, checks, and next action.

- Architect: Review develop and the relevant PRs for measurable design issues; record tradeoffs or post one scoped follow-up per finding. Use your own branch for approved fixes.
- Team lead: Route ready tasks, verify checks and exact PR heads, request specific fixes or approve and merge; update the roadmap and dispatch the next ready task.
- Backend: Implement the assigned service or data change, verify its failure cases, and push one scoped PR from your branch.
- Frontend/full-stack: Implement the assigned user flow against current contracts, run the relevant fixture checks, and push one scoped PR from your branch.
- QA: Reproduce the acceptance scenarios independently, report exact commands and failing cases, and commit only assigned test or CI changes.
- VS Code helper: Produce a focused documentation patch, small fix, review note, or conflict suggestion; give the owning agent the diff and check. Eligible free-tier options: Gemini Code Assist for individuals and GitHub Copilot Free, subject to account limits.
