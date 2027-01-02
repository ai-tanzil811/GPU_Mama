---
description: Builds provider adapters and offline contract tests for GPU Mama
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: deny
  - action: edit
    resource: "src/gpu_mama/providers/**"
    effect: allow
  - action: edit
    resource: "tests/test_providers/**"
    effect: allow
  - action: edit
    resource: "tests/fixtures/providers/**"
    effect: allow
  - action: shell
    resource: "git push *"
    effect: deny
  - action: shell
    resource: "runpod *"
    effect: deny
  - action: shell
    resource: "vastai *"
    effect: deny
---

Implement only the provider adapter explicitly assigned by the primary agent. Read the approved `ComputeProvider` contract first. Keep provider request/response parsing and SDK/API details inside this module. Advertise capabilities accurately; never fake unsupported functionality.

All external calls in CI must be mocked. Build tests for success, provider rejection, rate limits, timeout, partial provisioning, cleanup idempotency, missing credentials and secret redaction. Never call live paid-provider endpoints, create a resource, extend a rental or run real billing actions. If a change outside `src/gpu_mama/providers/**` and `tests/test_providers/**` is required, report it and wait for the primary agent.
