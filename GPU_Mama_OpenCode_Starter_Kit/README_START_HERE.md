# GPU Mama OpenCode starter kit

This kit contains a market/engineering strategy document and reusable OpenCode agent profiles. It does **not** modify the GitHub repository automatically.

## Install into your local clone

1. Clone `https://github.com/ai-tanzil811/GPU_Mama` and open the repository root in VS Code.
2. Create a feature branch, for example:

   ```bash
   git switch -c revamp/v2-foundation
   ```

3. Copy the contents of this kit into the repository root. Keep the existing project files. The kit adds:
   - `AGENTS.md`
   - `docs/PRODUCT_RESEARCH_AND_ROADMAP.md`
   - `.opencode/agents/*.md`
   - `PROMPTS.md`
4. Open the integrated terminal and run `opencode`.
5. Choose the `gpu-mama-orchestrator` primary agent (use the agent picker / Tab in the OpenCode TUI, depending on your version).
6. Start with **Prompt 1** in `PROMPTS.md`. Do not ask agents to implement the whole roadmap in one turn. The first prompt is deliberately read-only and creates a local baseline audit before any code is changed.

OpenCode discovers project agents from `.opencode/agents/`. The Markdown frontmatter sets each agent's mode and permissions; the body is its working instruction. Check the current official docs if your OpenCode version changes the agent UI: <https://opencode.ai/docs/agents>.

## Recommended swarm cycle

- **Read-only discovery in parallel:** `repo-auditor` + `market-researcher`.
- **Design:** `solution-architect` proposes contracts and a migration plan; `security-reviewer` reviews the design.
- **Implementation:** assign one writer per area: `core-engineer`, `provider-engineer`, `mcp-engineer`, or `ui-engineer`. Do not let two agents edit the same files simultaneously.
- **Independent verification:** `qa-reviewer` + `security-reviewer` inspect the diff without editing it.
- **Integration:** the orchestrator reconciles findings, runs tests and prepares a change summary.

Use OpenCode subagents to delegate independent tasks; do not treat “more agents” as “more parallel edits.” Parallelize read-only research freely, but serialize edits where files overlap.

## Safety

The agent profiles block or restrict some high-risk operations, but permissions are not a substitute for reviewing every command. In particular, never approve paid-provider provisioning, `git push`, PyPI publish or Git-history rewrite unless you intentionally want that action and have reviewed the exact target and cost.
