# GPU Mama — AI coding-agent rules

## Project intent

GPU Mama is a local-first, IDE-first control plane for running and managing ML workloads. The current stable path is Kaggle-based. The next release must preserve the working Kaggle experience while introducing a provider-neutral run contract in small, testable increments.

Read `docs/PRODUCT_RESEARCH_AND_ROADMAP.md` before proposing broad architectural changes.

## Non-negotiable rules

1. **Inspect before editing.** Read the relevant modules, tests, README and current Git state before making changes.
2. **Preserve compatibility.** Existing commands such as `gpu-mama push`, `status`, `fetch`, `watch`, `logs`, `op` and `kaggle` must keep working unless a deliberate migration is documented and tested.
3. **No big-bang rewrite.** Do not replace the CLI, Textual TUI, local web UI or pipeline just to make the design look cleaner. Introduce boundaries incrementally.
4. **Tests first for contracts.** Every provider must have offline contract tests with mocked external calls. Real paid-provider tests must be opt-in and spend-capped.
5. **No surprise spending.** Never provision, start or extend paid compute unless the user explicitly approves the provider, hardware, estimate and maximum spend.
6. **No unsafe network server.** Keep the local web server bound to loopback unless authentication and origin/CSRF protections are implemented and tested. Never recommend exposing the current unauthenticated API to a LAN/public network.
7. **Protect secrets.** Never print, commit, return from an API, add to test snapshots or place into command-line URLs any API token or credential. Use environment/keyring references and structured redaction.
8. **No policy bypass.** Do not automate browser interactions to bypass Kaggle/Colab limits, quotas or provider protections.
9. **Never push or publish.** Do not run `git push`, create a release, publish to PyPI or deploy. Prepare local commits only when asked; ask before destructive Git operations.
10. **Report honestly.** State exact files changed and tests actually executed. Do not say tests pass when they were not run.

## Engineering conventions

- Keep provider-specific request/response types inside `src/gpu_mama/providers/`.
- Keep domain models and application services provider-neutral.
- UI code must call application services; do not place provider API logic in `cli.py`, `tui/` or `web.py`.
- Model optional features as explicit provider capabilities. Do not fake support with no-op success.
- Use subprocess argument arrays, not shell-concatenated commands, for external programs.
- Write migrations and backups before changing persistent job storage.
- Prefer small modules and focused tests. Avoid unrelated refactors.
- Add docs and `--help` updates for user-visible behaviour.

## Workflow

1. `git status --short` and inspect the current branch.
2. Read the relevant code and tests.
3. State the intended scope and files before editing.
4. Implement one vertical slice.
5. Run focused tests, then the full suite and smoke test where practical.
6. Review the diff for secret leakage, compatibility and accidental generated files.
7. Summarize what changed, what remains and which tests were run.

## Repository guardrails

- Do not rewrite Git history to remove old artifacts without an explicit, backed-up plan.
- Do not delete or migrate `.gpu-mama/jobs.json` history without a tested importer and backup.
- Do not store API tokens in `gpu-mama.toml`.
- Do not make provider integrations mandatory dependencies unless the user approves that product decision.
- Do not use current provider prices as constants; fetch and timestamp them when estimating.
