# GPU Mama 2.0 — V2 Baseline Audit

**Audit date:** 3 January 2027  
**Repository:** `C:\Users\Tanzil\Downloads\gpu-mama` (branch `main`)  
**Audited revision:** `19fbcb2` (`Add initial documentation and product roadmap for GPU Mama 2.0`), following `7b17d21`  
**Source version:** `GPU Mama 1.0.0`  
**Method:** parallel read-only audits by repo-auditor, security-reviewer and market-researcher, plus safe local baseline commands run by the orchestrator. No product code was changed. No provider APIs were called. No Git push/publish was performed.

> **Working-tree note:** At session start `git status --short` showed `GPU_Mama_OpenCode_Starter_Kit/` deleted and `.opencode/`, `AGENTS.md`, `PROMPTS.md`, `README_START_HERE.md`, `docs/` untracked. During the baseline, the repository owner/environment committed that relocation as `19fbcb2` (including a regenerated `src/gpu_mama/__pycache__/__main__.cpython-313.pyc`). The audit itself did not stage, commit or edit tracked files. This is still a tracked-bytecode problem to fix deliberately.

---

## 1. Executive summary

The current product is a functioning Kaggle-first desktop tool (CLI, Textual TUI, local browser UI, Kaggle toolbox, JSON job history and release workflow). The baseline passes locally:

- **pytest:** `95 passed in 62.61s` on Python `3.13.17` (with `PYTHONPATH=src`; the package is **not** installed in this environment).
- **smoke test:** `ALL SMOKE TESTS PASSED` (`python tests/smoke_test.py`, exit 0) — **but it used the committed stale `release/gpu-mama.pyz`**, which differs from current source in `gpu_mama/cli.py`, `gpu_mama/kaggle_cli.py` and `gpu_mama/__main__.py`.

The main risks before provider-neutral work are **not market-related** — they are basic trust and safety issues:

1. The local HTTP API is unauthenticated, accepts arbitrary workspace paths, and permits LAN binding via `gpu-mama gui --host`; `/api/open` can launch an arbitrary path.
2. Secrets are stored in plaintext config and the GitHub token is passed in `git push` argv.
3. Job persistence is a JSON file with no versioning, backup, corruption quarantine or cross-process lock; malformed JSON is silently reset to `[]`.
4. CI runs tests only when a new version is about to be published; ordinary pushes are untested.
5. Generated artifacts are tracked (24 `.pyc` files, `release/gpu-mama.pyz`, `release/GpuMama.cmd`), and the committed zipapp used by the smoke test is stale.
6. There are additional concrete bugs in `git_ops` (unrelated staged files, `origin` overwrite), `ops.upload_dataset` (`dataset-metadata.json` loss window) and non-`--wait` `push` (daemon worker exits with the CLI process).

The roadmap's direction is sound and matches the code: preserve the working Kaggle product and introduce provider-neutral contracts in small slices. Proceed with **M0 (trust/hygiene)** before domain/provider work.

---

## 2. Baseline commands actually run

| Command | Result | Notes |
|---|---|---|
| `git status --short` / `git branch --show-current` / `git log --oneline -8` | Branch `main`; now clean at `19fbcb2` | Starter-kit relocation committed as `19fbcb2` during the session; not done by the audit |
| `python --version` | `Python 3.13.17` | Only interpreter checked |
| `python -m pip show gpu-mama` | Not installed (`Package(s) not found`) | Baseline used `PYTHONPATH=src`; `pip install -e ".[dev]"` was **not** run |
| `python -m gpu_mama --version` | `GPU Mama 1.0.0` | Ran with `PYTHONPATH=src` |
| `python -m gpu_mama op --list` | `GPU Mama toolbox - 42 operations` | Catalog shape also asserted by `tests/test_ops.py` |
| `python -m pytest` | **95 passed in 62.61s** | All existing tests; no HTTP/API test module exists |
| `python tests/smoke_test.py` | **ALL SMOKE TESTS PASSED**, exit 0 | Used existing `release/gpu-mama.pyz`; see stale-zipapp evidence below |
| `git count-objects -vH` | `count: 145`, `size: 164.92 MiB`, no pack files | Roadmap's 168551 KB GitHub metadata is consistent with a large history; large blobs not yet identified |
| `git ls-files` generated-artifact scan | 24 tracked `.pyc` files under `src/` and `tests/`, plus `release/gpu-mama.pyz` and `release/GpuMama.cmd` | `tests/__pycache__/test_v2_pipeline.cpython-313-pytest-9.2.0.pyc` has **no source file** |
| Stale-zipapp comparison (read-only zip inspection) | `missing from pyz: []`; **changed vs src:** `gpu_mama/__main__.py`, `gpu_mama/cli.py`, `gpu_mama/kaggle_cli.py`; extra `gpu_mama/tui/app.tcss` | Proves the committed zipapp is out of date with `src/` |

**Not run (and why):**

- `python -m pip install -e ".[dev]"` — environment was not modified for this read-only baseline.
- `python -m build` / `python -m twine check dist/*` — packaging not validated locally.
- Fresh zipapp rebuild (`GPU_MAMA_REBUILD_PYZ=1 python tests/smoke_test.py`) — would rewrite the tracked `release/gpu-mama.pyz`; defer until release-artifact policy is decided.
- Any real Kaggle/GitHub/provider call — never run; tests and smoke use the fake Kaggle executable and a local `file://` bare Git repo.
- Python 3.9 / 3.10 / 3.11 / 3.12 execution — only 3.13.17 was available.

---

## 3. Repository and architecture findings

### 3.1 Current shape (proven by source inspection)

- **Entry points:** console scripts `gpu-mama` and `gpumama` (`pyproject.toml:63-65`); `python -m gpu_mama` (`src/gpu_mama/__main__.py`); frozen `_entry.py`.
- **CLI commands:** `tui`, `gui`, `about`, `onboard`, `push`, `status`, `fetch`, `watch`, `logs`, `op`, `kaggle` (`src/gpu_mama/cli.py:589-703`). `op` and `kaggle` bypass argparse (`cli.py:716-738`).
- **Core:** `ShipManager` in `src/gpu_mama/pipeline.py:129-839` owns workspace config, job JSON storage, packaging, Kaggle submission/polling, output download, recovery, notifications and GitHub push side effects.
- **Provider coupling:** there is no provider package, protocol, capability model, run contract or application-service layer. Kaggle concepts are embedded in job records and UI paths (`pipeline.py:15`, `305-329`, `343-556`, `596`, `636`, `688`; `gui.py:14`; `tui/app.py`). `git_ops.py:7` imports `GpuMamaError` from `kaggle_cli.py`.
- **UI duplication:** `gui.py:65-111` duplicates workspace scanning from `workspace.py:16-62`.
- **Persistent state:**
  - Global config: `~/.gpu-mama/config.json` (`config.py:32-67`) with plaintext `github_token` (`config.py:18`).
  - Kaggle creds: `~/.kaggle/kaggle.json` or env (`config.py:70-105`).
  - Run history: `<workspace>/.gpu-mama/jobs.json` (`pipeline.py:129-183`), no schema version/migration/backup/lock.
  - Outputs: `<workspace>/<outputs_subdir>/<slug>/v<N>` + `latest` (`pipeline.py:660-748`).
  - In-process manager registry only (`pipeline.py:814-833`); multiple CLI/TUI/GUI processes can overwrite each other's job lists.
- **Packaging/CI:** `pyproject.toml` declares `requires-python = ">=3.9"` (line 10) and classifiers 3.9–3.13 (lines 42–46). Only `.github/workflows/publish.yml` exists. Workflow triggers only on push to `main` (lines 8–10), has top-level `contents: write` (line 14), and gates the `test` job on `needs.version.outputs.publish == 'true'` (line 59), with matrix 3.9/3.12/3.13 (lines 66–70).
- **Documentation drift (proven):** `README.md:100` and `README.md:444` reference `.github/workflows/installers.yml`, which does not exist (its jobs live in `publish.yml`). `README.md:48`/`105`/`403` and `build_zipapp.py:1` still advertise Python 3.9+.

### 3.2 Concrete bugs and defects (ranked)

| ID | Severity | Finding (proven unless marked) | Evidence |
|---|---|---|---|
| B1 | High | Non-`--wait` `gpu-mama push` launches a **daemon** worker and exits; next process `_recover()` marks pre-launch states as errors, so a non-wait push can be lost. Existing tests stay in one process and do not cover this. | `cli.py:204-220`, `pipeline.py:163-178`, `338-339`; `tests/test_pipeline.py:494-515`, `tests/smoke_test.py:154-158` |
| B2 | High | `jobs.json` corrupt/unreadable JSON is silently turned into `[]`; no schema version, backup or quarantine; fixed `.json.tmp` with no cross-process lock. | `pipeline.py:144-161` |
| B3 | High | `push_to_github` commits everything staged in the index, not just `files`; replaces existing `origin`; runs repo hooks with inherited env. | `git_ops.py:139-168`, `60-78` |
| B4 | High | `sanitize()` misses `github_pat_` tokens; pipeline `_scrub()` only removes the current credentials from logs; `_fail` notifies without scrubbing. | `git_ops.py:50-57`, `pipeline.py:186-201`, `237-241` |
| B5 | High | `upload_dataset` writes `dataset-metadata.json` **before** the `try/finally`; read failure with `had_meta=True` deletes user's original metadata; write failure outside guard can lose it. | `ops.py:629-698` (write at 668, guard starts 669) |
| B6 | High | Frozen `_run_kaggle_in_process` ignores `timeout` and mutates global `os.environ`/`sys.argv`/`stdout`/`stderr` in a threaded app. | `kaggle_cli.py:75-128` (timeout unused) |
| B7 | High | CI skips all tests unless a new version is being published; no PR trigger; smoke may reuse the tracked stale `.pyz`. | `.github/workflows/publish.yml:8-11`, `56-59`; `tests/smoke_test.py:150-153` |
| B8 | Medium | `upload_dataset` persistence polling matches loose substrings (`"ready"`, `"ok"`, `"complete"`, `"success"`) in CLI text. | `ops.py:700-718` |
| B9 | Medium | `_fetch_outputs` deletes existing `vN`/`latest` dirs before download; partial failure can leave output missing; path containment missing (also security M7). | `pipeline.py:660-748` |
| B10 | Medium | `gpu-mama[tui]` message refers to an extra that is not declared; `textual`/`rich`/`kaggle` are mandatory runtime deps. | `cli.py:54-55`, `pyproject.toml:50-61` |
| B11 | Medium | `raw` op uses POSIX `shlex.split` on Windows; may mis-split Windows paths. | `ops.py:527` |
| B12 | Medium | TUI onboarding text implies GitHub token is only used in the push URL and not persisted in config, while it is saved in plaintext config. | `tui/onboarding.py:63-67`, `config.py:18`, `gui.py:157-172` |
| B13 | Low | `_ensure_exclude` only appends patterns, never removes stale entries. | `git_ops.py:81-97` |
| B14 | Low | `build_exe.py` downloads/extracts NSIS without checksum/path validation and auto-installs unpinned `pyinstaller`; macOS signing manual only. | `build_exe.py:68-73`, `107-123`, `234-236` |
| B15 | Info | No unit tests for: HTTP API/security, corrupt/migrated jobs store, concurrent writers, frozen Kaggle path timeout, non-wait push lifecycle, git staged-file scope, dataset metadata failure paths, packaging/pyz freshness. | `tests/` has only `conftest.py`, `smoke_test.py`, `test_ops.py`, `test_pipeline.py`, `test_tui.py` |

### 3.3 Compatibility surface to preserve

- Commands, flags and exit/JSON behaviour in `cli.py` (especially `push --wait --json`, `status`, `fetch`, `logs`, `op`, `kaggle`, `gui --workspace/--port/--host`).
- Environment variables: `GPU_MAMA_HOME`, `GPU_MAMA_KAGGLE_JSON`, `KAGGLE_USERNAME`, `KAGGLE_KEY`, `GPU_MAMA_NOTIFY`, `GPU_MAMA_GITHUB_BASE`, `GPU_MAMA_DATASET_WAIT`, `GPU_MAMA_DATASET_POLL`, `GPU_MAMA_KAGGLE_EXE`, `GPU_MAMA_POLL_INTERVAL`, `GPU_MAMA_REBUILD_PYZ`.
- Config keys/defaults in `config.py:13-27`; job record shape in `pipeline.py:305-329`; status strings (`queued`, `packaging`, `pushing_github`, `launching`, `running`, `fetching`, `complete`, `error`, `cancel`, plus remote `saved`); output layout (`v<N>`, `latest`, `kernel.log`, `run-summary.txt`); local API route names in `gui.py`; toolbox operation IDs in `ops.py`.

---

## 4. Security findings (severity-ranked)

The security-reviewer inspected the same revision. The orchestrator independently verified the key code paths in `gui.py:180-392`, `git_ops.py:40-196` and `config.py:1-130`.

### Critical

| ID | Finding | Evidence | Remediation direction |
|---|---|---|---|
| C1 | **Unauthenticated `/api/open` launches arbitrary local paths.** Request body controls `workspace`/`job_id`; without `job_id` it passes the path straight to `open_in_file_manager()` (`os.startfile` / `open` / `xdg-open`). With `job_id`, persisted `output_dir` is trusted. | `gui.py:316-335`, `182-189`, `233-236` | Reject non-configured workspace; require target to be a directory inside workspace/outputs root; never open arbitrary files; add auth/CSRF. |

### High

| ID | Finding | Evidence | Remediation direction |
|---|---|---|---|
| H1 | **No auth, Host/Origin checks, CSRF protection or body limits; `--host` permits LAN binding and prints `127.0.0.1` for `0.0.0.0`/`::`.** JSON accepted regardless of `Content-Type`. | `cli.py:603-606`, `gui.py:359-384`, `217-231`, `243-348` | Loopback-only hard default (reject non-loopback until authenticated mode exists); validate Host/Origin; require JSON content-type; CSRF token; request-size cap; bind address validation. |
| H2 | **Arbitrary workspace selection + unrestricted local dataset upload.** Any supplied `workspace` is resolved and used; `local_datasets` accepts absolute folders outside workspace and uploads the whole folder (only pre-scan skips dotfiles; no `--ignore-patterns` passed). Private flag controlled by request (`private:false` publishes kernel). | `gui.py:233-240`, `255-315`, `65-111`; `pipeline.py:261-277`, `278-304`, `432-449`, `468-485`; `ops.py:593-599`, `614-620`, `675-683` | Pin endpoints to configured workspace; reject mismatched paths; stage filtered dataset copies with mandatory exclusions; pass explicit ignore patterns; require confirmed public/push actions. |
| H3 | **Unauthenticated `/api/onboard` config takeover.** Can reuse the existing saved Kaggle key when `kaggle_key` omitted, redirect `github_repo`/`github_token`/`push_github`, change workspace and absolute `outputs_subdir`; validation network failure still saves. | `gui.py:41`, `114-172`; `config.py:112-117` | Authenticate onboarding; never reuse secret for unauthenticated request; fail closed on validation error; enforce relative outputs path inside workspace; validate branch. |
| H4 | **Release build downloads/extracts/executes unverified NSIS tooling; unpinned `pip install`.** Workflow runs with default `contents: write`. | `build_exe.py:68-73`, `107-123`, `169-191`; `.github/workflows/publish.yml:136-156`, `13-14` | Verify SHA-256; validate zip member paths; pin build tools; restrict permissions/release environment. |
| H5 | **No spend/approval gate or resource cleanup.** Unauthenticated `/api/jobs` can launch GPU/TPU kernels, create datasets and leave remote resources running; no concurrency cap, timeout default or cancellation/cleanup. | `gui.py:304-309`, `382`; `pipeline.py:278-304`, `431-449`, `468-486`, `517-545` | Require explicit approval showing provider/hardware/estimate/max spend; enforce timeout/concurrency caps; add cleanup/cancel; keep `push` compatible but not network-exposed. |

### Medium

| ID | Finding | Evidence |
|---|---|---|
| M1 | Plaintext GitHub token/Kaggle key storage; write-then-chmod race; `mask_secret` unused; no OS keyring; Windows chmod not ACL. | `config.py:18`, `57-67`, `96-105`, `120-126` |
| M2 | Credentials in CLI args (`onboard --key/--token`) and GitHub token embedded in `git push` URL argv. | `cli.py:616-623`, `git_ops.py:171-185` |
| M3 | Incomplete redaction (`_scrub` only current values; `_fail` notify unscrubbed); AppleScript escaping weak; logs persisted without restricted perms and returned by `/api/job`. | `pipeline.py:186-201`, `237-241`, `634-658`, `155-161`; `gui.py:264-273`; `notify.py:19-50` |
| M4 | Workflow supply chain: mutable Action tags, floating deps, PyPI lookup treats any non-404 as "not published" (`publish = not exists`), automatic publish on version bump, long-lived token path. | `.github/workflows/publish.yml:13-53`, `28`, `73-74`, `105`, etc.; `pyproject.toml:2`, `50-61` |
| M5 | Unbounded request bodies, unbounded manager/poller creation, per-request `kaggle --version` subprocess. | `gui.py:217-231`, `259-273`, `304-313`, `56-59`; `pipeline.py:814-839`; `kaggle_cli.py:48-66` |
| M6 | Frozen in-process Kaggle runner ignores timeout, races on globals. | `kaggle_cli.py:75-128` |
| M7 | Persisted job fields trusted: forged `kernel_slug`/`output_dir` can escape outputs root and reach `rmtree`/`copytree` or `/api/open`. | `pipeline.py:144-153`, `588-596`, `660-675`, `734-736`, `789-810`; `gui.py:319-330` |
| M8 | Stored XSS / unsafe URL in embedded web UI from tampered `jobs.json` (raw status into class attr; `javascript:` URL allowed). | `web.py:490-497`, `525-541` |
| M9 | Unauthenticated `/api/install-kaggle` runs unpinned `pip install --user --upgrade kaggle`. | `gui.py:336-339`; `kaggle_cli.py:245-259` |
| M10 | Git operations inherit secret-bearing environment and execute workspace hooks during automated commit/push. | `git_ops.py:60-72`, `118-155`, `175-185` |
| M11 | NSIS installer `RMDir /r "$INSTDIR"` can delete arbitrary user-selected directory; no marker check. | `installer.nsi:24`, `48`, `65-66`, `108-116` |
| M12 | Raw exception text returned to API clients (paths/usernames leak). | `gui.py:278-279`, `341-348` |

### Low / Info

- **L1** No security headers/CSP/framing protection (`gui.py:200-215`).
- **L2** `GPU_MAMA_KAGGLE_EXE`/PATH trust and `cmd /c` wrapper for `.cmd`/`.bat` (`kaggle_cli.py:26-45`, `69-72`).
- **L3** Incomplete AppleScript escaping in notifications (`notify.py:42-48`).
- **L4** No security regression tests for any boundary above.

### Positive controls observed

- Default bind is `127.0.0.1` (`gui.py:359`).
- API does not return raw tokens; only username/booleans (`gui.py:32-62`).
- Most subprocess calls use argument arrays; tests cover basic git log/config sanitization.
- Token is not written to `.git/config`; clean remote URL is stored separately (`git_ops.py:163-168`).
- TUI password fields are masked (`tui/onboarding.py:128-165`, `tui/dialogs.py:76,107`).

### Requires runtime verification (not proven statically)

- Exact browser exploitability (CSRF via `text/plain`, DNS rebinding, loopback private-network policy).
- Windows `os.chmod` ACL effect; `os.startfile` behavior for specific file types.
- Whether installed Kaggle CLI uploads dotfiles without ignore patterns, and whether its unzip/untar protects against traversal.
- Whether forged `kernel_slug` can pass remote status before reaching `_fetch_outputs`.
- Git hook executability in the target environment.

---

## 5. Market and platform verification

**Checked:** 3 January 2027 against current official documentation (see source list at the end of this section). No provider APIs were called. Pricing/availability were not copied as constants. Access caveats: `lightning.ai/pricing` returned HTTP 403 from the researcher's location (Lightning facts verified via official GitHub/PyPI/skills docs); W&B docs/pricing now redirect to CoreWeave Forge; some Kaggle pages were Cloudflare-protected on re-fetch.

### 5.1 Verdict on the roadmap's strategic assumptions

The roadmap's core posture — **Kaggle-first local-first workbench + one personal run ledger + human-approved agent interface + integrate one orchestrator rather than build a scheduler** — is consistent with the documented market. However, **"agent-ready" alone is no longer differentiating**: official MCP servers, skills or plugins now exist for Kaggle, Colab, Runpod, Vast.ai, Lightning AI, dstack, SkyPilot, W&B and MLflow, with ClearML documenting an Enterprise MCP-hosting app and Ray documenting MCP-serving examples. The remaining testable hypothesis is a **cross-provider local approval/provenance ledger**, not agent access itself.

### 5.2 Claim-by-claim verification

| Roadmap claim / assumption | Status | Evidence / correction |
|---|---|---|
| Python minimum `>=3.11` | **CONFIRMED** | Python 3.10 EOL 2026-10-01; 3.11 security status through 2027-10. Official Kaggle CLI now requires Python `>=3.11`. Strengthens P0 recommendation. |
| Kaggle API/CLI, notebooks, datasets, models, official MCP | **CONFIRMED, expanded** | Kaggle official MCP (`kaggle.com/docs/mcp`) covers notebooks/sessions, competitions, datasets, models, benchmarks and more (e.g. Hackathons); OAuth/PKCE and personal tokens. The 42-op toolbox is convenience, not a moat. Dynamic rate limits remain. |
| Colab has no supported automation interface | **OUTDATED** | Official `googlecolab/colab-mcp` exists: a local MCP client bridge to a browser Colab session (requires `uv`, session staying open; not a general compute API). Roadmap should update; still avoid unsupported browser automation/limit bypass and do not treat Colab as a general backend. |
| Colab free resources not guaranteed; restrictions apply | **CONFIRMED** | Official FAQ states resources are not guaranteed/unlimited. |
| Lightning Studios/Jobs, CPU/GPU/TPU, multi-cloud | **CONFIRMED** | Official SDK/skills list Studios, Jobs, Deployments, Sandboxes; Lightning Cloud, AWS, GCP, Lambda Labs, Nebius, Voltage Park; GCP documented as TPU source. |
| Lightning real-time spending controls | **UNVERIFIABLE** | Pricing/core site geo-blocked; official skills document cost estimation/balances/spend reporting, hard real-time cap not verified. |
| Vast.ai marketplace, API, billing components | **CONFIRMED, expanded** | On-demand/reserved/interruptible/serverless; per-second compute; storage billed while instances exist including stopped. Official `vastai` skill/plugins for agent clients and Windows guide exist. |
| Runpod API v2, stop/terminate semantics, storage billing | **CONFIRMED, expanded** | Docs spell the name **Runpod**; API v2, Pod lifecycle, volume storage billed while stopped. Add official hosted MCP (`mcp.runpod.io`), local `@runpod/mcp-server`, skills and Windows setup docs. |
| dstack and SkyPilot are direct competitors; integrate rather than duplicate scheduling | **CONFIRMED** | Both span many backends with YAML tasks/fleets/services, API/CLI, and official agent skills. dstack server requires WSL 2 on Windows; CLI supports Windows; offers HTTP API/OpenAPI. SkyPilot supports managed-job recovery, auto-failover, cost/capacity placement; docs point Windows users to WSL. |
| ClearML workers/queues/remote execution | **CONFIRMED, clarified** | Hosted/self-hosted server + agents/queues + Kubernetes/Slurm/autoscalers; Windows agent supported. Its "MCP Server Deployment" app is Enterprise hosting of MCP servers, **not** a ClearML control MCP. |
| MLflow tracking/model registry | **CONFIRMED, expanded** | Tracking, artifacts, registry/lineage confirmed; experimental official MCP server (`mlflow[mcp]`, stdio or `/mcp`, optional read-only). MLflow does not provision compute. |
| W&B tracking/sweeps/artifacts/plans | **CONFIRMED, rebranded** | Docs/pricing now under CoreWeave Forge; official W&B Skills + MCP server documented. Launch supports Docker/Kubernetes/SageMaker/Vertex AI, not general marketplace GPU provisioning. |
| Ray/KubeRay scope | **CONFIRMED** | Ray Jobs/Serve/Train/Tune and KubeRay operator confirmed; no official Ray/KubeRay control MCP found; Ray on Windows is beta, KubeRay is Kubernetes-native. |
| "Personal ledger + human-approved agent interface" is a defensible wedge | **PLAUSIBLE HYPOTHESIS — needs validation** | No market-size/willingness-to-pay data collected. Many pieces exist separately. Validate through 12–15 interviews and pilots per roadmap §10. |

### 5.3 Competitive implications for the plan

- **Commoditized:** multi-cloud provisioning/scheduling (dstack, SkyPilot, Ray), provider control planes (Vast/Runpod/Lightning), single-provider agent interfaces (Kaggle/Colab/Runpod/Vast/dstack/SkyPilot/Lightning MCP/skills), experiment tracking/lineage (MLflow/W&B/ClearML), queues/workers (ClearML/SkyPilot/dstack).
- **Testable gaps / positioning options:**
  1. **Recommended:** Kaggle-first personal run ledger with a human-approved multi-provider agent gateway (local provenance, free-to-paid continuity, cross-provider approval boundary). Must not claim "first agentic GPU workflow."
  2. Windows/WSL2-friendly companion for Kaggle + one orchestrator (dstack server requires WSL 2; SkyPilot points Windows users to WSL). Relative opportunity only — Vast/Runpod/ClearML and dstack CLI already document Windows; benchmark setup time against direct dstack/SkyPilot use.
  3. Local policy/approval + provenance layer in front of existing provider MCPs/skills/CLIs. Willingness to route agents through an extra layer is unproven.
- **Integration posture:** one orchestrator adapter first (dstack **or** SkyPilot; compare Windows/WSL2 setup, provider coverage, lifecycle, artifact transfer, cleanup); preserve Kaggle CLI/MCP and respect rate limits; treat Colab official MCP as an import/export or future target, not a quota-bypass path; optional MLflow/W&B/ClearML export; deploy MCP gateway locally over shared application services with separation of read-only discovery vs mutating tools and out-of-band human approval for any paid action.

### 5.4 Sources checked (retrieved 3 January 2027)

- Python: `https://devguide.python.org/versions/`
- Kaggle: `https://www.kaggle.com/docs/api`, `.../docs/mcp`, `.../docs/notebooks`, `.../blog/kaggles-official-mcp-server/`, `https://github.com/Kaggle/kaggle-cli`, `https://github.com/Kaggle/kagglehub`
- Colab: `https://research.google.com/colaboratory/faq.html`, `https://github.com/googlecolab/colab-mcp`
- Lightning: `https://github.com/Lightning-AI/sdk`, `https://github.com/Lightning-AI/skills`, `https://pypi.org/project/lightning-sdk/` (pricing page HTTP 403)
- Vast.ai: `https://docs.vast.ai/guides/pricing`, `.../guides/get-started/agents`, `.../guides/instances/connect/windows-guide`, `.../api-reference/introduction`
- Runpod: `https://docs.runpod.io/api-reference-v2/overview`, `.../pods/pod-lifecycle`, `.../pods/pricing`, `.../get-started/mcp-servers`, `.../get-started/agent-skills`, `.../agent-setup`
- dstack: `https://dstack.ai/docs/`, `.../docs/installation`, `.../docs/concepts/backends`, `.../docs/guides/cli-api`, `https://dstack.ai/skill.md`, `https://github.com/dstackai/dstack/blob/master/LICENSE.md`
- SkyPilot: `https://docs.skypilot.ai/en/latest/overview.html`, `.../getting-started/installation.html`, `.../getting-started/skill.html`, `.../examples/managed-jobs.html`, `.../examples/auto-failover.html`, `https://github.com/skypilot-org/skypilot`
- ClearML: `https://clear.ml/docs/latest/docs/fundamentals/agents_and_queues`, `.../cloud_autoscaling/autoscaling_overview`, `.../clearml_agent/clearml_agent_deployment_bare_metal`, `.../webapp/applications/apps_mcp_server`
- MLflow: `https://mlflow.org/docs/latest/ml/tracking/`, `.../ml/model-registry/`, `.../genai/mcp/`, `.../self-hosting/architecture/backend-store/`
- W&B / CoreWeave Forge: `https://docs.coreweave.com/products/wandb/track`, `.../sweeps`, `.../artifacts`, `.../platform/launch`, `.../platform/ai-assistants`, `https://www.coreweave.com/forge-pricing`
- Ray/KubeRay: `https://docs.ray.io/en/latest/ray-overview/installation.html`, `.../cluster/running-applications/job-submission/index.html`, `.../kuberay/`, `.../kuberay/user-guides/gpu.html`

*(URLs listed in condensed form; full URLs were returned in the market-researcher report.)*

---

## 6. Discrepancies between roadmap and repository

| Roadmap claim / recommendation | Actual state | Verdict |
|---|---|---|
| Baseline tests/smoke not run locally | Now run on Python 3.13.17: pytest 95 passed; smoke passed **using stale tracked zipapp** | Verified with caveat |
| Python 3.9 support is stale; set `>=3.11` | `pyproject.toml:10` still `>=3.9`; classifiers 3.9–3.13; CI matrix 3.9/3.12/3.13 | Confirmed |
| Local web API can be exposed without auth | Confirmed, plus `/api/open` arbitrary path launch and arbitrary workspace selection; `--host` accepted; display host masks bind address | Confirmed, more severe than stated |
| Secrets stored in local config | Confirmed plaintext `github_token`; also token in `git push` argv and `onboard --token/--key` flags | Confirmed |
| Tracked `__pycache__`/`.pyc` | Confirmed 24 tracked `.pyc` files (including orphan `test_v2_pipeline` pyc) | Confirmed |
| README references absent `installers.yml` | Confirmed at `README.md:100`, `444` | Confirmed |
| No HTTP API test module | Confirmed; only happy-path smoke | Confirmed |
| JSON-only job store | Confirmed, plus silent corruption reset and cross-process overwrite risk | Confirmed |
| Committed `release/gpu-mama.pyz` | Confirmed; also stale vs current source and used by smoke test | Confirmed |
| Repo size 168551 KB | `git count-objects -vH`: 164.92 MiB loose objects, 145 objects, no packs | Consistent; large blobs not yet identified |
| Keep Kaggle commands working | Confirmed surface exists and tests pass; non-`--wait` push has a lifecycle bug | Confirmed with caveat |
| Roadmap says `push_to_github` ... not specified | Additional repo-specific issues: index leakage, origin overwrite, hooks/env, `github_pat_` redaction gap | New findings beyond roadmap |
| Roadmap's feature priority P0/P1 | Matches code reality; security findings add `/api/open` C1 and `/api/onboard` H3 to P0 | Adapted |
| Colab has no supported automation interface (roadmap §4) | Official `googlecolab/colab-mcp` exists as a browser-session MCP bridge; still not a general cloud API and must not be used for quota bypass | Outdated — update roadmap wording |
| Kaggle CLI/API Python requirement | Official Kaggle CLI now requires Python `>=3.11` | Supports raising minimum to `>=3.11` |
| Agent interfaces are a differentiator | Official MCP/skills/plugins now exist for Kaggle, Colab, Runpod, Vast.ai, Lightning, dstack, SkyPilot, W&B, MLflow | Reframed: differentiate on cross-provider local ledger + approval boundary, not "agent-ready" |
| Runpod product naming and agent surface | Docs spell **Runpod**; official hosted MCP, local MCP, skills and Windows setup exist | Minor update for docs/market sections |
| MLflow tracking only | Experimental official MCP server and pluggable stores added | Confirmed with expansion |
| Lightning real-time spend controls | Pricing page geo-blocked; hard limit unverified | Keep as unverified, do not claim |

---

## 7. Recommended next vertical slices

### Slice 1 — M0 trust, safety and hygiene (P0)

Files likely in scope (to be confirmed before editing): `pyproject.toml`, `.github/workflows/*.yml`, `README.md`, `CHANGELOG.md` if needed, `src/gpu_mama/cli.py`, `gui.py`, `config.py`, `git_ops.py`, `ops.py`, `kaggle_cli.py`, `web.py`, `tests/` (new `test_gui_api.py`, additions to `test_pipeline.py`/`test_ops.py`), `docs/`.

Minimum acceptance:

1. **Loopback-only web server:** reject non-loopback `--host` unless a tested authenticated mode exists; validate `Host`/`Origin`; require `Content-Type: application/json` for POST; cap body size (e.g. 1 MiB); generic error responses; confine workspace to configured workspace; `/api/open` opens only directories inside workspace/outputs; disable or gate `/api/install-kaggle` and `/api/onboard` secret reuse.
2. **Secret handling:** redact centralized tokens including `github_pat_`; remove/avoid token in `git push` argv (credential helper/askpass/env); stop accepting secrets via argv or document/deprecate with warning; plan keyring/env-backed storage with backward-compatible read of existing config; restrict file creation mode on POSIX.
3. **Git safety:** commit only intended paths (or require clean index), don't overwrite existing `origin` silently, pass sanitized env, disable repo hooks for automated commit/push or document risk; add tests.
4. **Dataset metadata safety:** restore original metadata from memory/backup in a `finally` covering the first write; test read/write failure.
5. **Python/CI/packaging:** raise minimum Python to `>=3.11` (requires test on 3.11/3.12/3.13), update classifiers, README, `build_zipapp.py` docstring; add PR/push test workflow independent of PyPI publish; `contents: read` by default; pin Actions; force fresh zipapp in smoke (`GPU_MAMA_REBUILD_PYZ=1`); decide release artifact policy and untrack generated `.pyc` + `release/gpu-mama.pyz` (and `release/GpuMama.cmd` if generated) with `git rm --cached` (no history rewrite).
6. **Fix non-`--wait` push** or explicitly document/change contract with test; keep existing JSON output.
7. **Docs corrections:** remove `installers.yml` references; fix `gpu-mama[tui]` message or add extra; fix onboarding token wording.
8. **Tests:** add security regressions for each fixed behavior; ensure existing tests keep passing.

Do not combine Slice 1 with provider-neutral refactors.

### Slice 2 — M1/M2 domain contracts + LocalProvider

After M0, follow Prompt 2 (solution-architect ADR) and Prompt 4. Only then wrap Kaggle (Prompt 5) and add SQLite migration (Prompt 6).

---

## 8. Commands the owner should run locally (outside this read-only audit)

```powershell
# Optional clean environment verification
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest
$env:GPU_MAMA_REBUILD_PYZ = "1"; python tests/smoke_test.py; Remove-Item Env:GPU_MAMA_REBUILD_PYZ

# Release checks (after artifact policy decision)
python -m build
python -m twine check dist/*

# Repository hygiene inspection
git count-objects -vH
git ls-files | Select-String -Pattern '(__pycache__/|\.py[cod]$|^release/|^build/)'
```

Do not run real `gpu-mama push` against a live Kaggle account as a baseline check.

---

## 9. Unverified items and limitations

- Market verification is documentation-based (section 5) and does not include interviews, market sizing or willingness-to-pay evidence; provider pricing/availability can change and was not hardcoded.
- No runtime test of browser CSRF/DNS-rebinding exploitability, Windows ACL/chmod behavior, `os.startfile` behavior, Kaggle CLI hidden-file behavior, or Kaggle extraction traversal was performed.
- `pip install -e ".[dev]"`, wheel/sdist build and twine check were not run.
- No real provider, Kaggle or GitHub network call was made; all existing tests are offline/fake-CLI based.
- Repo history large-blob analysis (`git rev-list --objects --all` + sizes) was not run; only `git count-objects -vH` was.
- The repository owner/environment committed `19fbcb2` during the session; this audit did not perform commits or push.
