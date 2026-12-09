# Copy-ready prompts

Prefix each prompt with: Read AGENTS.md and only your assigned task, relevant files and tests. Reuse existing contracts, avoid unrelated edits, run acceptance checks and report in one line with task, status, PR or SHA, checks and next action.

- GPT 1 architect — Review develop and applicable PRs for boundary, state or recovery issues. Cite evidence, propose the smallest fix and use your own branch for assigned work.
- GPT 2 lead — Assign ready work, review the exact PR head, request actionable changes or merge after independent approval and checks, then dispatch the next task.
- Codex backend — Implement one assigned service or data change, verify failure paths, and push one scoped PR from your task branch.
- Antigravity frontend/full-stack — Implement one assigned form, report or device workflow against existing contracts, verify fixtures and push your task PR.
- Gemini QA — Verify independently, report the exact command and result, and commit only assigned test or CI changes.
- VS Code helper — Return one focused patch or review note and its validation command. Let the owning agent apply and test it.

Use [Copilot Free](https://code.visualstudio.com/docs/setup/copilot/) for quota-limited help or a [local Ollama model provider](https://code.visualstudio.com/docs/agent-customization/model-providers) for offline chat on a compatible host. Workspace recommendations are optional installs. Keep model access scoped to the task and exclude private inputs.
