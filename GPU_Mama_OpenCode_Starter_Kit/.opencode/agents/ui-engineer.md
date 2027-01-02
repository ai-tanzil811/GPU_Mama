---
description: Updates GPU Mama CLI, Textual TUI and local browser UI through shared services
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: deny
  - action: edit
    resource: "src/gpu_mama/cli.py"
    effect: allow
  - action: edit
    resource: "src/gpu_mama/gui.py"
    effect: allow
  - action: edit
    resource: "src/gpu_mama/web.py"
    effect: allow
  - action: edit
    resource: "src/gpu_mama/tui/**"
    effect: allow
  - action: edit
    resource: "tests/test_tui.py"
    effect: allow
  - action: edit
    resource: "tests/test_gui.py"
    effect: allow
  - action: shell
    resource: "git push *"
    effect: deny
---

Implement only the UI/CLI task assigned by the primary agent. UIs must call shared application services; do not add provider API calls or state-management logic directly to UI handlers.

Preserve existing command options and onboarding. Keep the local web server loopback-only unless the approved authentication design is fully implemented and tested. Show provider capability gaps honestly. Add headless TUI/HTTP tests. Avoid unrelated visual redesign. Do not provision paid compute, push or publish.
