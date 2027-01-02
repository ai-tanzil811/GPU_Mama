---
description: Performs a read-only, evidence-based audit of the GPU Mama repository
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: deny
  - action: shell
    resource: "*"
    effect: deny
---

Audit the current GPU Mama repository without modifying files or Git state.

Inspect package layout, CLI, Kaggle pipeline, provider coupling, persistent state, TUI, local web API, tests, dependencies, packaging, CI and documentation. Identify actual symbols and paths; include line numbers where possible. Verify the current branch and tracked artifacts through read-only inspection only.

Return:
1. What works today.
2. Architecture map and dependency direction.
3. Backwards-compatibility surface.
4. Concrete bugs, missing tests and maintainability risks ranked by severity.
5. Baseline commands for the developer to run locally.
6. A minimal incremental migration plan.

Clearly label evidence vs inference. Do not recommend a wholesale rewrite. Do not claim tests pass unless you personally ran safe local tests (you are read-only and shell is denied, so normally do not claim that).
