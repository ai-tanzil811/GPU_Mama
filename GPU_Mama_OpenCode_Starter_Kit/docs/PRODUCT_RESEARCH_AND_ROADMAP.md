# GPU Mama 2.0 — Product Market Research, Gap Analysis & Engineering Roadmap

**Research snapshot:** 3 January 2027  
**Repository audited:** `ai-tanzil811/GPU_Mama`, default branch `main`  
**Current product version in source/changelog:** `1.0.0`  
**Document purpose:** a decision document for the next product release, not a claim that every competitor or customer segment has been exhaustively researched.

---

## 1. Executive decision

### The product should become

**GPU Mama — the local-first, agent-ready ML workbench that gives developers one safe, reproducible workflow across Kaggle, local compute and selected remote GPU backends.**

A user should be able to stay in VS Code (or another IDE), describe a run once, choose a policy such as `free-first`, `lowest-cost` or `fastest`, and then launch the workload on an eligible provider. GPU Mama should standardize the run lifecycle, logs, environment record, output collection and cost visibility while the user keeps ownership of provider accounts and credentials.

### The product should not become

- Another GPU cloud or GPU marketplace. Do not buy or resell GPU capacity.
- A new notebook editor. Kaggle and Colab already own that interaction, and Colab is actively adding AI-assisted notebook workflows.
- A full Kubernetes or enterprise MLOps platform. dstack, SkyPilot, ClearML and MLflow already have substantial scope in those areas.
- A system that silently rents paid compute. Any action that can create spend must show the provider, resource, estimate, budget and require explicit user approval.

### The recommended market wedge

Start with **students, independent ML researchers, solo AI engineers and small research teams** who write code locally but run experiments across a mix of free/limited hosted compute and low-cost rented GPUs. Their pain is not simply “find a GPU.” It is the repeated operational work around getting code onto compute, setting up the runtime, remembering what ran, retrieving outputs, reproducing an experiment, and knowing what it actually cost.

The existing Kaggle integration is a useful acquisition wedge. It should remain a first-class provider, not be discarded during the rewrite.

### Product promise

> **Write in your IDE. Run on the right compute. Keep every experiment reproducible.**

The differentiation to test is **one personal experiment ledger plus one human-approved agent interface across fragmented compute providers**. Kaggle already has an official MCP server, dstack has repo-defined task/dev-environment flows and agent-oriented integrations, and SkyPilot offers broad infrastructure placement. GPU Mama should not claim to be first at agentic GPU execution. It should make the local project, run provenance, artifacts, provider choice and spend approval consistent—while preserving Kaggle as its easy on-ramp and delegating advanced provisioning to one proven engine. This is a hypothesis to validate through interviews and pilots, not a claim that no competitor offers orchestration.

---

## 2. What exists today: repository audit

This is a static audit of the public GitHub repository and its tracked files. The code was inspected through GitHub; the test suite was **not executed in a local checkout** as part of this market-research pass. Run the baseline commands in section 8 before changing anything.

### 2.1 Current product surface

| Area | What is already implemented | Main files |
|---|---|---|
| Python package | `gpu-mama` package, `pyproject.toml`, CLI entry points | `pyproject.toml`, `src/gpu_mama/__init__.py` |
| CLI | `push`, `status`, `fetch`, `watch`, `logs`, `op`, `kaggle`, `gui`, `onboard`, `about` | `src/gpu_mama/cli.py` |
| Terminal UI | Textual onboarding and Ship / Runs / Toolbox / About / Guide surfaces | `src/gpu_mama/tui/` |
| Local browser UI | Embedded single-page HTML and a Python `ThreadingHTTPServer` JSON API | `src/gpu_mama/web.py`, `src/gpu_mama/gui.py` |
| Compute execution | Kaggle GPU / TPU / CPU kernel upload, launch, polling, log retrieval and output download | `src/gpu_mama/pipeline.py`, `src/gpu_mama/kaggle_cli.py` |
| Kaggle toolbox | README/changelog describe 42 catalogued operations across kernels, datasets, competitions, models, search, quota and config; raw CLI passthrough also exists | `src/gpu_mama/ops.py` |
| Data and environment | Local folder to Kaggle dataset upload; temporary metadata handling; `requirements.txt` injection into uploaded copies | `src/gpu_mama/ops.py`, `src/gpu_mama/pipeline.py` |
| Run history | Per-workspace JSON job store, logs, status recovery and versioned local outputs | `src/gpu_mama/pipeline.py`, `.gpu-mama/jobs.json` at runtime |
| Git workflow | Optional staging/commit/push of the shipped file to GitHub | `src/gpu_mama/git_ops.py` |
| Notifications | Desktop notification adapters for Windows, macOS and Linux | `src/gpu_mama/notify.py` |
| Distribution | PyPI metadata, zipapp, Windows/macOS packaging scripts and release workflow | `pyproject.toml`, `build_exe.py`, `build_zipapp.py`, `.github/workflows/publish.yml` |
| Tests | Fake Kaggle executable, local fake Git remote, pipeline tests, toolbox tests, headless Textual tests and a smoke test | `tests/` |

This is already a meaningful v1. Do not throw it away and rewrite from zero.

### 2.2 Current architecture and constraints

- The execution backend is **Kaggle-specific**. The current pipeline packages a `.py` or `.ipynb`, uploads a Kaggle kernel version, optionally uploads datasets, polls the remote kernel, and retrieves outputs.
- `ShipManager` owns a workspace, stores jobs in a JSON file, starts background threads for jobs, and has a background poller. This is suitable for a single-user desktop tool but is not yet a provider-neutral job service.
- The browser UI is delivered from an embedded HTML string. It calls a local HTTP JSON API. The TUI has its own UI code but shares the Python pipeline and operation catalogue.
- Settings and job records are local files. There is no shared hosted control plane, team database, cloud artifact service or account system.
- The existing job lifecycle does not expose a general provider-neutral cancellation, retry policy, queue or budget system.
- The current UI exposes execution state and logs, but not a normalized metrics/telemetry view, workload-aware cost estimate or cross-provider run comparison.
- The repo does not yet have a formal provider capability contract, canonical run manifest, provider-neutral resource model or GPU Mama MCP server. Kaggle itself now provides an official MCP server, so the 42-operation toolbox is a convenience layer—not a unique API moat. Any README claim that it covers “the whole Kaggle API” should be softened to “42 curated operations plus raw Kaggle CLI passthrough.”

### 2.3 Specific engineering findings to address

| Finding | Evidence in the repository | Priority | Action |
|---|---|---:|---|
| Python 3.9 support is stale | `pyproject.toml` says `requires-python = ">=3.9"`; publish workflow tests 3.9, 3.12 and 3.13 | P0 | Set a supported minimum (recommend `>=3.11`), update CI and packaging docs. Test any newer interpreter before advertising it. Python 3.9 reached EOL on 31 Oct 2025; Python 3.10 reached EOL in Oct 2026. |
| Local web API can be exposed without auth | `gpu-mama gui --host` accepts a host; `gui.py` has no authentication on API routes. Default is `127.0.0.1`, which is appropriate for local use. | P0 | Keep loopback-only by default. Refuse non-loopback binding unless an explicit secure mode is implemented with authentication, origin/CSRF controls and warnings. Do not expose the current server to a LAN or public interface. |
| Secrets are stored in local config | `config.save_config` applies restrictive file permissions, but `github_token` is a config value; Kaggle credentials are stored in the standard `kaggle.json` path. | P0 | Add OS keyring support or environment-variable-only fallback; migrate existing tokens safely; redact values from logs, command output and diagnostics. File permissions are helpful but are not encryption. |
| Tracked generated Python bytecode | Repository tree contains `__pycache__` directories and `.pyc` files even though `.gitignore` includes ignore rules. | P0 | Remove already-tracked bytecode from Git; keep ignore rules. Do not rewrite Git history until large-object history is measured. |
| README references a workflow absent from tree | README says `.github/workflows/installers.yml` runs; repository tree shows only `publish.yml`, which already contains Windows/macOS installer jobs. | P0 | Correct the documentation to match the actual workflow. |
| Release/CI lacks static quality gates | The publish workflow runs pytest and smoke tests; `pyproject.toml` has no Ruff/mypy/security audit configuration. | P1 | Add formatting/lint, type checks for key modules, dependency audit and coverage trend. Do not block v2 on perfect typing. |
| HTTP API has no dedicated tests | `tests/` covers pipeline, ops, TUI and smoke test; no GUI/API test module is present in the tree. | P1 | Add tests for loopback restrictions, auth, path handling, JSON body limits, status codes and unauthenticated requests. |
| Job store is JSON-only | `ShipManager` writes `.gpu-mama/jobs.json`; this is simple but becomes fragile for concurrent updates, many events and migration. | P1 | Move to SQLite with explicit migrations and a one-time backup/import from `jobs.json`. Preserve the user's run history. |
| Generated zipapp is committed | `release/gpu-mama.pyz` appears in the tree even though `.gitignore` now ignores `release/*.pyz`. | P1 | Decide whether release artifacts belong only in GitHub Releases/PyPI. Prefer generated assets and avoid committing build outputs unless there is a documented reason. |
| Repository size deserves investigation | GitHub repository metadata reports `size: 168551` KB. | P1 | Run `git count-objects -vH` and identify large historical blobs. Do not use history-rewriting commands on the default branch without a separate backup and explicit decision. |

### 2.4 Baseline before work

Run these from a fresh clone and record the output in `docs/engineering/baseline.md`:

```bash
git status --short
git log -8 --oneline
python --version
python -m pip install -e ".[dev]"
python -m pytest
python tests/smoke_test.py
gpu-mama --version
gpu-mama op --list
```

Also inspect:

```bash
git count-objects -vH
git ls-files | grep -E '(__pycache__/|\\.py[cod]$|^release/)' || true
```

Do not publish a release while the baseline is unknown.

---

## 3. Market landscape: what has already been done

The market is not empty. There are strong products in adjacent categories. GPU Mama must integrate with or deliberately differentiate from them rather than recreate their core functionality.

| Product/category | What it already does well | Implication for GPU Mama |
|---|---|---|
| **Kaggle** | Hosted notebook/script execution, GPU/TPU/CPU selection, versioned notebook environments, datasets, competitions, models, official CLI/API, `kagglehub`, and a Jupyter Server connection for external editors such as VS Code. Kaggle also publishes an official MCP server for managing notebooks (including start/cancel/output retrieval), competitions, datasets, models and benchmarking. API rate limits are dynamic. | Preserve Kaggle as the free/low-friction provider, but stop treating IDE access or a Kaggle-only agent toolbox as a moat. Integrate with the supported CLI/MCP surface, respect rate limits and focus on the cross-provider run ledger, provenance and safe approvals. |
| **Google Colab** | Hosted notebooks and GPU/TPU access with dynamic resource availability and limits. Colab's FAQ says free resources are not guaranteed and usage limits fluctuate; its managed runtimes also have explicit use restrictions. Its AI-first experience includes a Data Science Agent that can plan and execute analysis and transform notebook code. | Do not build a competing notebook editor or market “unlimited free GPU”. Keep Colab as a user workflow/import/export target unless Google provides a supported automation interface. Never automate browser interaction to bypass limits or policies. |
| **Lightning AI** | Hosted Studios and Jobs, persistent storage, paid CPU/GPU/TPU options, multi-GPU/cluster offerings and team/cost-control plans. | Competing as a complete hosted platform is not realistic for a solo product. Position GPU Mama as a local-first client that can work across user-owned providers and existing hosted services. |
| **Vast.ai** | GPU marketplace with on-demand, reserved, interruptible and serverless models. Pricing is market-driven and varies by GPU, host, region and demand. Billing can include compute, storage and bandwidth. It exposes a REST API. | A useful future adapter and a strong reason to model total run cost—not just GPU hourly price. Interruptible workloads require checkpoint-aware handling. |
| **RunPod** | Pods, Serverless, storage/network volumes, batch jobs, GPU types, account/billing and team APIs, exposed through the current REST API v2. Stopping a Pod releases GPU compute but volume storage can remain billable. | A possible direct adapter only if users prefer it to setting up dstack/SkyPilot. Keep the lifecycle small and make storage charges and terminate-vs-stop behaviour explicit. |
| **dstack** | Open-source GPU provisioning/orchestration control plane across GPU clouds, Kubernetes and on-prem. It defines fleets, IDE/agent-accessible dev environments, tasks, services, presets and persistent volumes in repo-local YAML; its CLI/API provisions and schedules infrastructure. | A direct competitor and a strong integration candidate. Do not duplicate fleet provisioning, job scheduling, networking or volumes. Evaluate a dstack-backed execution adapter before writing multiple cloud APIs. |
| **SkyPilot** | Open-source unified compute across clouds, regions, Kubernetes, Slurm and existing machines. It has clusters, jobs and services, cost/capacity-aware placement, queueing, fallback and managed-job recovery; its docs list RunPod as an infrastructure target. | Also a direct competitor. Compare dstack and SkyPilot with the intended user's setup friction, platform support, supported providers and lifecycle needs. Integrate one first; do not build a parallel scheduler. |
| **ClearML** | Experiment reproducibility, workers and queues, remote execution agents that set up environments and distribute workloads, parameter overrides and hyperparameter optimization. | Do not recreate a full experiment/queue platform. Integrate with ClearML where useful, or offer a simpler single-user workflow. |
| **MLflow** | Experiment tracking for parameters, code versions, metrics and artifacts, plus a model registry with lineage and versioning. | Integrate with MLflow rather than build a full experiment-tracking and model-registry system. GPU Mama should own compute handoff and a lightweight local run journal. |
| **Weights & Biases (W&B)** | Hosted experiment tracking, hyperparameters, metrics, system telemetry, artifacts, comparisons and sweeps; it offers personal and team plans. | Treat it as another optional experiment-tracking destination. Do not recreate dashboards/model tracking; provide export/integration and keep core metadata usable offline. |
| **Ray / KubeRay** | Distributed tasks and actors, GPU-aware scheduling, autoscaling and Kubernetes-native jobs/services. | Treat multi-node/distributed training as a later advanced integration. Do not put Ray in the v2 MVP. |

### 3.1 Main competitive conclusion

The high-end market already has sophisticated GPU orchestration and MLOps products. dstack and SkyPilot compete in the control-plane layer; ClearML covers queues/workers; MLflow and W&B cover experiment tracking; and Kaggle has introduced an official MCP workflow for its own platform. GPU Mama should therefore own the narrower end-to-end personal workflow:

1. A friendly, Kaggle-first setup for an individual researcher.
2. One durable local project/run history across the backends a user actually connects.
3. A provider-neutral MCP interface for coding agents to inspect projects, validate plans, submit approved runs, read logs and fetch outputs.
4. A smooth transition from Kaggle/free-first work to a paid backend without rewriting the project.
5. Reproducibility, artifact capture and run comparisons without imposing a full MLOps stack.
6. Transparent cost and stop/cleanup guidance before paid provisioning.
7. A simple IDE/CLI/TUI experience that can optionally delegate advanced scheduling to dstack or SkyPilot.

**Do not claim “first multi-cloud GPU orchestrator”, “first AI-agent GPU workflow”, or “the only GPU management platform.”** Kaggle MCP, dstack, SkyPilot, ClearML, W&B and hosted platforms already cover overlapping pieces.

**Strategic consequence:** dstack is the most important newly surfaced comparator for the proposed “all GPUs under one umbrella” idea. Before building a provider-by-provider marketplace, benchmark GPU Mama against dstack and SkyPilot on a Windows developer machine using the same project, the same manifest-style task, and a real (mocked for CI) launch/collect/cleanup cycle. GPU Mama must win on setup time, Kaggle/free-first flow, run provenance or usability—not by duplicating cloud primitives.

---

## 4. User problems and product gaps

The following is a product hypothesis map based on repository inspection and competitor documentation. Validate the frequency and willingness to pay through interviews before treating every gap as a must-build feature.

| User problem | Current GPU Mama | Market coverage | Opportunity / priority |
|---|---|---|---|
| “I want my coding agent to run and manage ML jobs safely.” | No GPU Mama MCP server; current tools are CLI/TUI/local web UI | Kaggle has official MCP; dstack and SkyPilot expose agent-oriented workflows/skills | Build a provider-neutral MCP gateway over the same run service, with read-only discovery and explicit approval for paid actions. **P1/P2** |
| “I want to move from free compute to paid compute without rewriting my project.” | Kaggle-specific workflow | dstack and SkyPilot already provide broad portability, including cloud/cluster backends | Keep a stable project/run contract, then integrate one orchestration engine instead of duplicating their scheduler. **P1** |
| “I don't know which GPU is cheapest for this particular training job.” | No cost estimator | Marketplaces show hourly rates; SkyPilot optimizes price/capacity | Estimate cost per completed workload using measured runtime/throughput, VRAM fit, startup, storage, bandwidth and interruption risk. **P2** |
| “I lose progress when a cheap GPU is interrupted.” | No provider-neutral checkpoint/recovery policy | SkyPilot handles spot recovery; Vast interruptible instances expect fault-tolerant/checkpointed workloads | Checkpoint-aware retry and explicit recovery policy. **P2/P3** |
| “I don't remember which code, packages, data and parameters produced this result.” | Job metadata and `run-summary.txt`, but no universal manifest | MLflow, ClearML and W&B have mature tracking/lineage | Capture commit/diff hash, manifest, dependency lock, provider hardware, dataset references and output hashes. Integrate rather than clone tracking platforms. **P1/P2** |
| “I cannot compare outcomes across runs/providers.” | Run list and logs | MLflow and hosted platforms do better | Metrics + artifacts + run comparison. **P2** |
| “I don't know if the GPU was actually used.” | No normalized GPU telemetry | Provider-specific dashboards and profilers exist | Optional telemetry/metrics capture; start with `nvidia-smi` where available and explicit `gpu-mama.track()` records. **P2** |
| “The app may spend money without me noticing.” | No budget policy/cost approval layer | Some providers have spend controls; Lightning advertises real-time controls and spending limits | Hard budget ceiling, user confirmation for paid launches, idle teardown, and clear storage/egress disclosure. **P0/P2** |
| “I want queued jobs and a small parameter sweep.” | Independent background submissions; no user-facing queue/sweep model | dstack, SkyPilot, ClearML and Ray cover advanced scheduling | Start with a lightweight personal queue and bounded concurrency; delegate cluster-scale scheduling/sweeps to an optional engine. **P2** |
| “I want my team to share runs.” | Single-user local state | ClearML, Lightning, SkyPilot teams cover this | Do not build team cloud in v2; keep as future option. **P3** |
| “I want to use Colab programmatically.” | No Colab integration | Colab is a notebook service, not a general public cloud-provider API | Avoid unsupported UI automation; offer notebook import/export and local-runtime guidance instead. **Not a v2 goal** |

---

## 5. Target users and first release use cases

### Primary persona: independent ML builder

- Uses VS Code, Jupyter, Cursor or another IDE.
- Works on Python scripts and notebooks, commonly PyTorch/Transformers/scikit-learn.
- Has limited or inconsistent access to GPU compute.
- Uses Kaggle/Colab for some experiments and may rent a GPU for heavier runs.
- Wants predictable workflow and reproducibility without learning Kubernetes, SSH orchestration and cloud IAM first.

### Secondary persona: small academic/research team

- Has several members with different local machines and provider accounts.
- Needs reproducible experiment runs and easy output sharing.
- May already use MLflow; wants compute launch and run capture rather than a complete MLOps replacement.

### The three demo workflows to build around

1. **Free-first baseline:** configure a project once, run it on Kaggle, close the local app, reopen later, inspect the run and fetch outputs.
2. **Scale-up path:** same project manifest, launch on a paid GPU provider with an explicit maximum spend, fetch artifacts and keep the same local run history.
3. **Evidence-based choice:** run a small benchmark on two eligible GPU options, compare measured throughput and estimated total cost, then choose the best fit for the real training job.

These are more compelling than a screen full of provider logos. The hero demo should be: an OpenCode agent inspects a project, proposes a run plan and expected cost, asks for approval where spend is possible, submits through the chosen backend, then retrieves logs and artifacts into the same local run record.

---

## 6. Proposed v2 product model

### 6.1 One umbrella, eight capabilities

1. **Project** — a local project root, entry points, dependency lock and dataset references.
2. **Compute** — connected providers, capability inventory and hardware profiles.
3. **Run** — a canonical run specification submitted to a selected provider.
4. **Queue** — bounded local scheduling, concurrency and explicit retry rules.
5. **Observe** — status, logs, metrics, hardware telemetry and events.
6. **Artifacts** — output collection, hashes, local storage and optional external object storage later.
7. **Optimize** — total-cost estimate and measured cost/performance comparisons.
8. **Agent gateway** — MCP tools that call the same application services; separate read-only tools from mutating tools and require human approval for paid provisioning.

### 6.2 Architecture: local-first control plane

Keep the first major release desktop/local-first. A hosted GPU Mama account system would add security, hosting, billing and support burden before the product has proven demand.

```text
VS Code / IDE / terminal
          |
          v
     GPU Mama CLI / TUI / local Web UI / MCP
          |
          v
       Application services
  (Run service, queue, estimator, artifacts)
          |
          v
   Canonical domain contracts
  (RunSpec, RunRecord, ProviderCapabilities)
          |
          +-------------------+-------------------+---------------------+
          |                   |                   |                     |
          v                   v                   v                     v
      Kaggle adapter      Local adapter     dstack / SkyPilot    Direct provider
                                                adapter            (conditional)
          |                   |                   |
          +-------------------+-------------------+
                              |
                              v
                     Local SQLite run registry
                     logs / events / metrics index
                              |
                              v
                 Local artifacts + optional MLflow
```

### 6.3 Core domain contract

Create typed, provider-neutral models before adding another backend. Use dataclasses or the project's chosen validation library; do not let provider-specific response JSON leak into the UI.

- `RunSpec`: name, project path, entry point/command, dependency strategy, inputs, outputs, compute constraints, timeout, environment references, budget ceiling and retry policy.
- `ProviderCapabilities`: supported accelerators, GPU types, VRAM, GPU count, max duration, persistent storage, internet support, preemption behavior, cancellation support and cost-estimate support.
- `RunRecord`: stable ID, normalized state, provider ID, remote ID, submitted spec, timestamps, source commit, effective hardware, logs, metrics, artifact references, estimated/actual cost and failure details.
- `RunEvent`: append-only event record for transitions, retries, logs and artifact collection.
- `CostEstimate`: compute estimate, startup estimate, storage, bandwidth/egress assumptions, expected duration, uncertainty range and pricing timestamp.

### 6.4 Provider adapter contract

Keep provider operations explicit and capability-aware. A possible interface:

```python
class ComputeProvider(Protocol):
    provider_id: str

    def validate_credentials(self) -> ProviderHealth: ...
    def capabilities(self) -> ProviderCapabilities: ...
    def estimate(self, spec: RunSpec) -> CostEstimate | None: ...
    def submit(self, spec: RunSpec) -> RemoteRun: ...
    def get_status(self, remote_id: str) -> ProviderRunStatus: ...
    def fetch_logs(self, remote_id: str, cursor: str | None = None) -> LogPage: ...
    def cancel(self, remote_id: str) -> CancelResult: ...
    def collect_outputs(self, remote_id: str, destination: Path) -> list[Artifact]: ...
```

Not every provider supports every method. Model unsupported features as capabilities, not fake no-op success. For example, a provider may not support cancellation, exact GPU telemetry or a price estimate.

### 6.5 Provider rollout order

| Order | Backend | Reason | Scope |
|---:|---|---|---|
| 1 | Kaggle | Existing product strength and no new paid provider credentials | Extract current pipeline behind the provider interface without changing visible behaviour. |
| 2 | Local CPU/CUDA | A no-cloud development/test backend and useful local fallback | Execute a command in a subprocess, capture logs, status, exit code and artifacts. GPU support is optional and detected, not required. |
| 3 | Choose **one** orchestrator integration: dstack **or** SkyPilot | Both already span multiple compute backends; SkyPilot docs include RunPod as an infra choice, while dstack exposes a control plane and YAML task/dev-environment model | Build an adapter/launcher that delegates the remote lifecycle and normalizes run status/logs/artifacts. Compare Windows/WSL2 friction, supported providers, install footprint and reliability before choosing. |
| 4 | Direct RunPod v2 adapter (only if justified) | A narrower API path may be simpler for a personal product than asking users to deploy a full orchestration control plane | If pilot users want direct RunPod, implement one Pod lifecycle with explicit spend approval, cleanup and storage-charge visibility. Do not also implement a broad scheduler in parallel. |
| 5 | Vast.ai (later) | Marketplace pricing and interruptible offers can add useful low-cost choice, but reliability/storage/bandwidth trade-offs are nontrivial | Add only after total-cost model and checkpoint-aware recovery exist; account for storage billing while stopped and host variability. |
| Later | MLflow / ClearML integrations | Use existing tracking/queue ecosystems instead of cloning them | Optional logging/export and launch hooks. |

**Do not start with 10 provider integrations.** One thoroughly tested paid provider is more valuable than five unreliable adapters.

### 6.6 Run manifest example

Use TOML initially to avoid adding a YAML parser; Python 3.11+ has `tomllib`. For earlier Python versions, either use `tomli` or raise the minimum interpreter version before introducing the manifest.

```toml
schema_version = 1
name = "baseline-train"
entrypoint = "train.py"

[compute]
provider = "kaggle"          # kaggle | local | dstack | skypilot | runpod | vastai | auto
policy = "free-first"        # free-first | lowest-cost | fastest | balanced
accelerator = "gpu"
gpu_count = 1
min_vram_gb = 16

[execution]
timeout_seconds = 7200
max_retries = 0
checkpoint_path = "checkpoints/last.pt"

[environment]
lockfile = "requirements.txt"
install = true

[inputs]
datasets = ["owner/dataset-slug"]

[outputs]
paths = ["checkpoints", "metrics", "predictions"]

[budget]
max_estimated_usd = 2.50
require_confirmation_for_paid = true
```

The manifest must never contain API tokens. Secret values should be referenced by name, such as `GPU_MAMA_RUNPOD_API_KEY`.

### 6.7 Scheduling policy

Expose understandable policies, not an opaque “AI decides” button:

- `free-first`: try eligible free/owned compute first, then stop and ask before paid compute.
- `lowest-cost`: choose the lowest estimated total cost among providers that meet the constraints and budget.
- `fastest`: choose the best measured/estimated wall-clock completion time within the budget.
- `balanced`: a transparent weighted score combining total estimated cost, expected duration, availability/startup time and interruption risk.

Every recommendation should show *why* it selected that option. Never compare hourly price alone. Calculate cost per estimated completed job where enough benchmark/history data exists. Show uncertainty when runtime or price data is incomplete.

---

## 7. Feature priorities

### P0 — Trust and maintenance (do these before new provider features)

- Fix Python support policy and CI matrix; remove unsupported Python 3.9/3.10 claims.
- Remove tracked bytecode and decide release artifact policy.
- Correct README/workflow mismatch.
- Add a strict loopback-only default and reject unsafe non-loopback binding until authentication is implemented.
- Move GitHub tokens to OS keyring or environment-backed secret references; redact all secrets.
- Add API tests, path traversal tests, request-size limits and safe error responses.
- Record an initial `pytest`/smoke baseline and inspect repository Git object sizes.

**Acceptance:** no secrets returned from config/API; no unauthenticated network-bound server; CI tests supported Python versions; no tracked `.pyc`; install/publish documentation matches actual workflows.

### P1 — Provider-neutral foundation

- Introduce canonical run models and provider interface.
- Wrap the existing Kaggle implementation as `KaggleProvider` with contract tests.
- Add `LocalProvider` so the interface can be tested without network or paid APIs.
- Introduce a versioned run manifest and validation command (`gpu-mama validate`).
- Add an optional provider-neutral MCP server exposing project inspection, provider capabilities, manifest validation, run planning, approved submission, status/log retrieval and artifact fetching. Use the same services as the CLI/TUI; paid actions must require a human approval gate.
- Add SQLite with schema migrations and a safe JSON-history import.
- Normalize run states and persist append-only run events.
- Preserve existing CLI commands; keep `gpu-mama push` working as a backward-compatible Kaggle shortcut.

**Acceptance:** existing Kaggle flow passes the provider contract; local sample job runs from manifest; old `jobs.json` histories import without loss; an MCP client can inspect and validate a project and retrieve run status/logs; paid actions cannot run without explicit approval; no UI code calls provider-specific CLI directly.

### P2 — Reliability, artifacts and observability

- Implement cancellation where supported and clear unsupported-capability messaging elsewhere.
- Add retry only for explicitly idempotent work or jobs with a valid checkpoint strategy.
- Capture Git commit SHA plus a dirty-worktree fingerprint; do not upload secrets or silently push uncommitted code.
- Record dependency lockfile, input references, provider hardware and exact run options.
- Add standard artifacts manifest with path, size, SHA-256 and source run ID.
- Add `gpu-mama.track()` for local JSONL metrics or an equivalent minimal SDK; display metrics after output fetch.
- Add GPU telemetry where available (`nvidia-smi`/NVML adapter); label missing telemetry clearly.
- Add a run comparison view and optional MLflow/W&B export/integration.

**Acceptance:** two runs can be compared by config, code fingerprint, hardware, metrics and artifacts; the record clearly marks anything not captured.

### P2 — Remote execution integration (choose one path)

- Benchmark dstack and SkyPilot from the target Windows/WSL2 developer setup; compare install burden, provider coverage, run lifecycle, log retrieval, artifact transfer and cleanup.
- Choose one of: (a) a dstack adapter, (b) a SkyPilot adapter, or (c) a direct RunPod REST API v2 adapter if pilots show that a direct single-provider flow is materially simpler.
- Add a preflight check for credentials, provider reachability, supported GPU, storage semantics and estimated charge.
- Require explicit confirmation before any paid launch.
- Make stop/delete cleanup idempotent and explain whether storage continues billing after compute is stopped.
- Keep external APIs mocked in CI; gate real-provider tests behind explicit opt-in and a low spend cap.

**Acceptance:** user can launch, inspect, stop/cancel where supported and collect an artifact without leaking credentials or leaving unintended billable resources running after an error. Unsupported capabilities must be shown clearly.

### P3 — Cost intelligence and interruption-aware scheduling

- Add provider capacity discovery and timestamped price snapshots.
- Model compute, startup, storage, egress and minimum billing increments where applicable.
- Add short benchmark runs to estimate throughput for the user's workload.
- Rank eligible resources by cost per completed run, not only cost/hour.
- Add user budget ceilings, per-run confirmation and an idle-resource warning/cleanup workflow.
- Add checkpoint verification and preemption-aware retries for suitable workloads.

**Acceptance:** every paid run is preflighted; estimate assumptions are shown; budget overruns are prevented before provisioning; recovery never retries a non-checkpointed job silently.

### P4 — Developer experience and integrations

- Add a Compute tab to the TUI after the service contract stabilizes.
- Upgrade Runs details to Overview / Logs / Metrics / Artifacts / Environment.
- Keep the web UI local-only; expose the same service layer rather than duplicate business logic.
- Add simple bounded sweeps/parallel job groups.
- Add the second orchestration integration only if user demand justifies it; add MLflow/ClearML/W&B hooks as optional integrations.
- Add reusable project templates for PyTorch training, fine-tuning, inference benchmarks and data processing.

**Acceptance:** CLI, TUI and local web UI call the same application services; a sweep has a maximum concurrency and spend budget; integrations are optional dependencies.

### Explicitly out of scope for v2

- GPU resale, brokerage or a central wallet.
- A hosted multi-user dashboard or billing product.
- Kubernetes control-plane implementation.
- Multi-node distributed training orchestration.
- A new notebook editor or a model registry.
- Browser automation to operate hosted notebook sites or bypass provider quotas.

---

## 8. Suggested delivery sequence and gates

Think in vertical slices. The sequence below is more important than fixed calendar estimates.

| Milestone | Work | Exit gate |
|---|---|---|
| M0: Baseline and safety | Run tests, clean repository, Python support, local API safety, secret handling | CI green; API tests cover unsafe bind; release docs correct; no tracked bytecode |
| M1: Domain contract | RunSpec, RunRecord, capabilities, provider protocol | Unit tests for validation/state transitions; no Kaggle-specific types in domain models |
| M2: Kaggle adapter + local adapter | Move current pipeline behind adapters; local subprocess provider | Existing `push` behaviour preserved; offline contract test passes for both providers |
| M3: Durable run registry | SQLite migrations and JSON history import | Existing history migrates; concurrent update test; corruption/backup test |
| M4: Manifest-driven UX | `init`, `validate`, `run`, `providers`, `doctor`; `push` compatibility alias | One sample project can run with no manual file copying and has a durable record |
| M5: Remote execution integration | Select and integrate one of dstack, SkyPilot or direct RunPod v2 based on the M4/M5 comparison | Mocked contract tests, stop/cleanup evidence and one opt-in end-to-end test with a strict spend cap |
| M6: Observe/compare | metrics, artifact manifest, run compare, environment record | Run comparison includes code/config/hardware/metrics/artifacts |
| M7: Cost policy | estimates, budget guard, free-first and lowest-cost policy | Paid resource creation is impossible without an approved budget/confirmation |
| M8: Public beta | docs, installer, support templates, demo workflow, feedback channel | 5–10 pilot users complete the three demo workflows and report actionable feedback |

### Definition of done for every feature

- Tests cover success, validation errors, timeout, provider error, cancellation/unsupported capability and secret redaction where applicable.
- CLI and UI do not implement their own business logic.
- Existing commands/config/history continue to work or have a documented migration.
- A paid API action is mocked in CI; real tests are opt-in and bounded by a low budget.
- The feature has user-facing help and a concise docs section.
- The agent reports exactly which tests ran and which were not run.
- No agent pushes to `main`, publishes a release or provisions paid resources.

---

## 9. Recommended code layout (incremental, not a big-bang rewrite)

Do not reorganize all current modules at once. Introduce new boundaries and move existing code in small steps.

```text
src/gpu_mama/
  domain/
    models.py             # RunSpec, RunRecord, status, events, capabilities
    provider.py           # Protocols / capability contracts
  providers/
    kaggle.py             # wraps current Kaggle pipeline
    local.py              # safe subprocess execution
    dstack.py             # optional orchestration adapter
    skypilot.py           # alternative orchestration adapter
    runpod.py             # direct API fallback only if validated
    vastai.py             # later marketplace adapter
  services/
    run_service.py        # orchestration/application service
    queue_service.py      # bounded local queue
    cost_service.py       # estimate and budget rules
    artifact_service.py   # collect/hash/index outputs
    telemetry_service.py  # metrics and GPU probes
  storage/
    sqlite.py             # SQLite repository
    migrations.py         # versioned schema migrations
  integrations/
    mlflow.py             # optional integration
  cli.py                  # compatibility facade over services
  pipeline.py             # retain as migration facade until moved
  gui.py / web.py          # local-only interface over services
  tui/                     # retain Textual interface; add Compute after API stabilizes
```

The final tree may differ after the architecture agent reviews the actual code. Do not create empty abstractions for hypothetical future features. Build only what the next vertical slice uses.

---

## 10. Product metrics and validation

### Before building more

Conduct 12–15 short interviews with the target users. Ask them to demonstrate their last real GPU run, not just describe what they might like. Learn:

- What editor do they use?
- Where do they run experiments today?
- What was the last compute failure or blocker?
- How do they move code/data to compute and results back?
- How do they reproduce a previous run?
- Have they paid for GPU compute? What stopped or surprised them?
- Would they trade convenience for a lower-cost interruptible GPU?
- Which data/storage restrictions prevent provider switching?
- What would make them trust an automatic recommendation?

Do not ask leading questions such as “Would you use an AI GPU scheduler?”

### Product metrics

| Metric | Why it matters |
|---|---|
| Time to first successful remote run | Setup friction and onboarding |
| Successful run rate by provider | Reliability of each adapter |
| Median time to recover/fetch a finished run | End-to-end workflow quality |
| Percentage of runs with complete environment + source metadata | Reproducibility |
| Cost estimate error for jobs with measured runtime | Trustworthiness of optimizer |
| Paid runs exceeding configured budget | Must be zero by design |
| Billable resources left running after terminal job | Must trend to zero |
| Weekly returning users with 2+ runs | Product retention signal |
| Percentage of pilot users who choose GPU Mama again | Product-market signal |

North-star candidate: **successful, reproducible ML runs completed per weekly active user**.

### Initial beta success criteria

- Five to ten pilot users complete at least one Kaggle run and one second-backend run.
- Each user can retrieve logs and outputs without reading the provider dashboard.
- No paid resource is provisioned without explicit confirmation and a visible estimate.
- Cost estimator reports its assumptions and uncertainty; do not claim precision until validated against real bills.
- At least half of pilot users choose GPU Mama again for a second project/run. Treat this as a product experiment target, not a forecast.

---

## 11. Risks and mitigations

| Risk | Why it matters | Mitigation |
|---|---|---|
| Scope explosion | “All GPUs under one umbrella” can become a multi-year cloud platform | One paid provider, local backend, provider contract, then evaluate adapter requests from users |
| dstack / SkyPilot overlap | Both already solve broad compute provisioning and job orchestration; SkyPilot also exposes RunPod as an infra target | Differentiate on Kaggle-first usability, personal reproducibility and simple run capture; integrate rather than recreate advanced scheduling |
| Free-tier fragility | Kaggle/Colab quota and availability can change | Show limitations; back off on rate limits; never promise guaranteed free capacity |
| Paid-resource leakage | Stopped instances can still incur storage charges on some services | Explicit cleanup, storage warnings, cost ledger and budget ceiling |
| Provider API drift | SDK/API versions change | Isolate adapters, pin supported ranges, contract tests, API fixture tests |
| Secrets leakage | Tokens can be exposed through config, args or logs | Keyring/env references, structured redaction, least-privilege API keys, test log output |
| False cost estimates | Runtime depends on model/data/network and host | Show ranges and assumptions; use prior measured runtimes; keep estimates advisory until calibrated |
| Unsafe retry | Repeating a training job may corrupt outputs or waste money | Idempotency key, isolated run directories, checkpoint requirements and opt-in policy |
| Maintaining several UIs | TUI, web UI and CLI can drift | Shared service layer; CLI first; TUI next; local web UI last |

---

## 12. Positioning and launch messaging

### Suggested description

GPU Mama is a local-first ML workflow manager for individual developers and research teams. Launch notebooks and Python training jobs from your IDE, keep a reproducible run history across Kaggle, local compute and selected orchestration backends, collect artifacts, compare experiments and understand compute costs from one consistent workflow.

### Do say

- “Kaggle-first, provider-extensible.”
- “Keep your code and run history local.”
- “Bring your own provider account and API key.”
- “Estimate cost before paid compute.”
- “Use the same run manifest across supported backends.”

### Do not say

- “Unlimited free GPU.”
- “Cheapest GPU guaranteed.”
- “One-click multi-cloud” before multiple adapters are reliable.
- “Works with every provider” when capabilities differ.
- “Automatic recovery” for a workload that has no valid checkpoint.

---

## 13. Research sources

Research snapshot date: **3 January 2027**. Provider pricing and availability change frequently; query provider APIs at runtime and timestamp any displayed offer rather than hardcoding prices.

1. Kaggle public API documentation: <https://www.kaggle.com/docs/api> — CLI, `kagglehub`, public API and dynamic rate-limit guidance.
2. Kaggle Notebooks documentation: <https://www.kaggle.com/docs/notebooks> — notebooks/scripts, versioned environments, and VS Code/Colab connections to a Kaggle Jupyter Server.
3. Kaggle official MCP announcement: <https://www.kaggle.com/blog/kaggles-official-mcp-server/> — notebook management/run/cancel/output retrieval, competitions, datasets, models and benchmarking through MCP.
4. Google Colab FAQ: <https://research.google.com/colaboratory/faq.html> — hosted notebooks, dynamic resource limits, runtime restrictions and AI-first Data Science Agent.
5. Lightning AI pricing: <https://lightning.ai/pricing> — Studio/compute tiers, current advertised GPU options, free Studio and billing model.
6. Vast.ai pricing overview: <https://docs.vast.ai/guides/pricing> — on-demand, reserved, interruptible and serverless models; compute/storage/bandwidth billing.
7. Vast.ai API: <https://docs.vast.ai/api-reference/introduction> — API surface for instances, machines, templates, volumes, serverless endpoints and billing.
8. RunPod API v2 overview: <https://docs.runpod.io/api-reference-v2/overview> — current REST API surface for Pods, Serverless endpoints, storage, templates and billing.
9. RunPod Pod lifecycle: <https://docs.runpod.io/pods/manage-pods> — stop/start/terminate semantics; stopped Pods can continue to incur volume-storage charges.
10. dstack overview: <https://dstack.ai/docs/> — GPU clouds, Kubernetes/on-prem, fleets, dev environments, tasks, services, presets and volumes via YAML/CLI/API.
11. SkyPilot overview: <https://docs.skypilot.ai/en/latest/overview.html> — unified infra, clusters/jobs/services, cost/capacity placement, fallback and managed job recovery; docs list RunPod as a supported infra choice.
12. ClearML workers and queues: <https://clear.ml/docs/latest/docs/fundamentals/agents_and_queues> — remote agents, environment setup, execution queues and parameter overrides.
13. MLflow Tracking: <https://www.mlflow.org/docs/latest/tracking/> — runs, parameters, code versions, metrics and artifacts.
14. MLflow Model Registry: <https://mlflow.org/docs/latest/ml/model-registry> — model lineage, versioning, aliases and annotations.
15. Weights & Biases experiment tracking: <https://site.wandb.ai/experiment-tracking/> — parameter/metric tracking, reproducibility, artifact lineage and infrastructure telemetry.
16. Ray/KubeRay: <https://docs.ray.io/en/latest/kuberay/> — GPU-capable cluster/job/service abstraction.
17. Python version support status: <https://devguide.python.org/versions/> — interpreter maintenance and end-of-life dates.
18. OpenCode agents documentation: <https://opencode.ai/docs/agents> — project-level Markdown agents, primary/subagent modes and permission controls.

---

## 14. Final recommendation

Build GPU Mama 2.0 as **a small, trusted, agent-ready local ML workbench**, not a new multi-cloud scheduler or notebook editor. First harden the product and formalize the run/experiment contract. Then preserve Kaggle behind that contract and add a no-cost local backend. Add an MCP interface over those same services so coding agents can plan, inspect and manage runs within human-approved policy. Next, evaluate dstack and SkyPilot with actual target users and integrate one where it reduces rather than increases setup complexity. Add a direct paid-provider adapter only if pilots show a workflow gap those tools do not solve. Cost visibility, provenance, output collection and a clean free-to-paid transition are the highest-value differentiators to test.

The v2 release gate should be: **one project manifest, two working backends (Kaggle and local), one reliable run registry, complete output collection, safe credentials, and automated tests.** The first advanced execution integration (dstack or SkyPilot) can be the first v2.x milestone rather than a reason to delay a trustworthy v2 foundation.
