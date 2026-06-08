# Code map (AI-facing)

> File-by-file origin trace. For each kept directory or file:
>
> - **Origin**: where in the original multi-product codebase
>   (UseIt Studio: agent + workflow + project + chat + Office automation
>   + browser_use + recorder + S3/Supabase) did it come from?
> - **Now**: what role it plays in the benchmark build.
> - **Touch?**: when a typical change forces you to touch this file.
>
> Use it to answer "is this file load-bearing or scaffolding?" without
> running the whole product mentally.

## Top-level

| Path | Origin | Now | Touch when… |
|---|---|---|---|
| `agent/` | **NEW (P2 + P5)** | The benchmark Python entry. Importing `agent` auto-loads `.env` and exposes `BenchmarkAgent`, `VMSpec`, `Settings`. | Any agent-side feature. |
| `AI_Run/useit_ai_run/` | Original "AI Run" Flask/FastAPI service; trimmed by 79%. | Provides the BenchmarkPlanner + 6 mm_agents only. | Adding/altering an mm_agent prompt or coordinate convention. |
| `engineering_agent/local_engine/` | Original in-VM automation service. Trimmed by 26% (Office controllers removed, Windows automation untouched). | Runs inside the Windows VM, exposes `/api/v1/computer/*` to the host. | Adding a new OpenAI-CUA action type, or extending the screen/screenshot endpoints. |
| `engineering_agent/frontend/` | Original Electron + React app for the multi-product. Trimmed by 84% (auth / project / file explorer / workflow editor / chat removed). | Single-page BenchmarkRunner. VNC + VM panels + model/task forms. | Any UI change. |
| `engineering_agent/scripts/` | Original Windows `.bat` launchers; trimmed to the benchmark-relevant ones. | `start_all.bat`, `start_local_engine.bat`, `build_all.bat`. | Adding/removing a long-running host process. |
| `scripts/` | **NEW** | Stand-alone Python tools: `run_benchmark.py`, `check_env.py`, `test_vm.py`. Exposed as `osworld-bench[-check][-test-vm]` console scripts. | New CLI surface. |
| `tasks/` | **NEW (P5)** | Benchmark task YAML files + schema doc. | Curating new benchmark cases. |
| `docs/` | **NEW** | `P6_QUICKSTART.md` (user-facing) + `ai/*.md` (AI-facing). | Doc updates. |
| `pyproject.toml` | **NEW (P2)** | uv-friendly; per-vendor extras. `[project.scripts]` entries for the 3 CLIs. | Adding a Python dep, new console script. |
| `.env.example` | **NEW (P6 prep)** | Every supported env var documented. Pair with `agent/config.py`. | Introducing a new env-driven setting. |

## `agent/` (new)

| File | Lines | Role |
|---|---:|---|
| `__init__.py` | ~50 | Adds `AI_Run/` to `sys.path`; auto-loads `.env`; re-exports the public surface (`BenchmarkAgent`, `VMSpec`, `Settings`, …). |
| `api.py` | ~360 | `BenchmarkAgent` Python class + FastAPI `app` (lazy build). |
| `loop.py` | ~280 | `benchmark_loop` (perception→reason→act), `Trajectory`, `StepRecord`. The only file that maps `DeviceAction` → OpenAI-CUA action dict. |
| `local_engine_client.py` | ~170 | Async `httpx` client for the in-VM Local Engine. |
| `vm_manager.py` | ~370 | Hyper-V control via PowerShell. Raises `VMManagerUnsupportedHostError` on non-Windows. |
| `config.py` | ~280 | `Settings.from_env()` + `.env` loader + per-vendor key resolver. |
| `evaluator/base.py` | ~80 | Abstract `BaseEvaluator` + `EvaluationResult`. |
| `evaluator/stub_evaluator.py` | ~40 | Default "inconclusive" judge. |
| `evaluator/vlm_evaluator.py` | ~60 | Placeholder for the user's VLM evaluator. Raises `NotImplementedError` until filled. |

## `AI_Run/useit_ai_run/` (heavily trimmed legacy)

**Original purpose**: complete agent runtime — graph-based workflow
executor + state store + event bus + skills registry + Supabase /
S3 / token tracking.

**Kept**: the bare minimum needed to drive a single benchmark task
(no workflow graph, no state persistence).

| Dir | Origin | Now |
|---|---|---|
| `llm_utils/` | Unified LLM client + LangChain adapters | Re-used **only** for adapters; `unified_client` itself is now imported lazily by UITars (others bypass it). `request_token_tracker` was deleted; `unified_client.py` stubs `get_current_tracker()` → `None`. |
| `loop/__init__.py` | Held `useit_loop_async_langchain` (workflow dispatch) | Empty namespace (kept so legacy imports don't error). |
| `node_handler/__init__.py` | Re-exported V1 + V2 node handlers | Empty namespace. |
| `node_handler/functional_nodes/computer_use/gui_v3/` | Computer Use Agent V3 (intended successor of gui_v2) | **The actual mm_agent surface for the benchmark.** |
| `gui_v3/agent.py` | Coordinator of Planner + Actor + IntentRefiner across 7 `PlannerType` modes | Trimmed to a single live path: `PlannerType.BENCHMARK`. Other paths kept verbatim but their `.core.*` imports are guarded by `try/except`. Used through `BenchmarkPlanner` only. |
| `gui_v3/models.py` | Data types shared across the whole gui_v3 tree | Re-exported here; `ActionType` / `DeviceAction` / `CoordinateSystem` / `set_screen_resolution()` are the bridge from planner output to Local Engine actions. |
| `gui_v3/benchmark/planner.py` | New benchmark dispatcher (per-mm_agent routing) | **Loaded by `BenchmarkAgent._build_planner`.** Lazy-imports each mm_agent so missing SDKs don't break the dispatcher. |
| `gui_v3/benchmark/model_profiles.py` | Per-model config registry (prompt family / coordinate convention / agent_type) | Drives the dispatcher branch selection. |
| `gui_v3/benchmark/mm_agent/{anthropic, qwen3vl_agent, uitars15, evocua, gpt_53_codex, gemini_3_flash}/` | The 6 multimodal planners | All kept untouched apart from `__init__.py` files being made lazy. Each follows the OSWorld prompt paradigm with a per-vendor coordinate convention (see `agent_implementation_details.tex` for the academic write-up). |
| `gui_v3/{prompts, utils}/` | Prompt scaffolding + image / LLM helpers | Kept (`VLMClient`/`LLMConfig` no longer auto-imported at package level since they pull LangChain). |
| `utils/{logger_utils, image_utils, env_utils, api_utils, run_logger}.py` | General-purpose helpers | Kept (S3 and visualisation helpers were deleted in P1). |

**Deleted from AI_Run (~55k LOC)**: `workflow_management`, `runtime`,
`events`, `database`, `skills`, `request_manager.py`, `app_utils.py`,
all `logic_nodes/`, all `functional_nodes/` except `computer_use`,
all non-`gui_v3` `computer_use/*` (Excel, Word, PPT, AutoCAD, gui_v2,
"gui_v3 copy", `office_agent`, `browser_use`, `tool_use`,
`human_in_the_loop`), and the old `app.py` Flask entrypoint.

## `engineering_agent/local_engine/`

**Original purpose**: in-VM service exposing **every** kind of
desktop automation (Office COM + AutoCAD + browser + computer use).
Trimmed to "computer use only".

| Path | Origin | Now |
|---|---|---|
| `main.py` | FastAPI entrypoint registering every controller | Registers only `computer` + `system` routes. |
| `api/v1/computer.py` | OpenAI-CUA HTTP front for win_executor | Unchanged surface (`/step` `/screen` `/screenshot`); `include_project_files` is now a no-op. |
| `api/v1/system.py` | Health / capabilities | Rewritten: `/capabilities` returns a static list of the 17 supported action types. |
| `controllers/computer_use/controller.py` | Action dispatcher | Untouched except the dead 110-line `"code"` → Excel route (deleted P3). |
| `controllers/computer_use/win_executor/` | Windows automation backend | **Untouched.** `pynput` + `win32api` + `mss`. Only runs on a Windows guest. |
| `build_scripts/` + `local_engine.spec` | PyInstaller + Nuitka build chain | Untouched. Produces `local_engine.exe` for deployment into the VM. |
| `scripts/{check_vm_task.ps1, service_wrapper.py, stop_services.py}` | PowerShell helpers used by Scheduled Task setup | Untouched. |
| `core/` | Controller registry framework | Pruned: `router.py` deleted (Excel CUA routing); `base/registry/models.py` kept. The registry is effectively empty in the benchmark build but the FastAPI startup hook still uses it. |

## `engineering_agent/frontend/`

**Original purpose**: full Electron product with auth, project mgmt,
file explorer, workflow editor, chat, screen-viewer, multi-VM pool,
recorder, S3 uploads, OAuth. Now: BenchmarkRunner single page.

| Path | Origin | Now |
|---|---|---|
| `electron/main.ts` (1692 lines) | 2922-line god-file with ~80 IPC handlers | 48 IPC handlers: window + Hyper-V + VM lifecycle + VM install + service deploy + vm-share + computer-pool (read-only). OAuth / project / fs-* / recorder / S3 IPC deleted. |
| `electron/preload.ts` (150 lines) | 683-line companion | Exposes exactly the surface main.ts implements. **`types/electron.d.ts` is the single source of truth** for the renderer's view of `window.electron`. |
| `electron/vncProxy.ts` | TCP-over-WebSocket bridge for noVNC | Untouched. |
| `electron/services/vmInstaller.ts` (1126 lines) | Hyper-V VM creation from a Windows ISO | Untouched (used by the install wizard). |
| `electron/services/serviceDeployer.ts` (1512 lines) | Copies + Scheduled-Task-registers a service inside a VM | Trimmed to one service (`local_engine`); Office computer-server entries removed earlier. |
| `electron/services/vmShareManager.ts` | Mounts the host's projects folder into the VM as `Z:\` via SMB | Untouched. Optional in benchmark runs (no projects concept here). |
| `electron/services/localEngineManager.ts` | Starts a host-side `local_engine.exe` (dev mode) | Untouched. |
| `electron/services/computerPoolManager.ts` (~340 lines) | Multi-VM scheduling + session binding + status cache | **Inlined a `ComputerStateManager` stub** (the original file was deleted in P1); session-binding / queue methods are no-ops in the benchmark build. Pool API kept read-only. |
| `electron/services/computerConfigParser.ts` | Parses `~/.useit/computers` YAML | Untouched. |
| `src/App.tsx` (13 lines), `main.tsx` (37 lines) | Routed multi-page React app + Desktop/Web bootstrap | One Route → `BenchmarkRunnerPage`. |
| `src/pages/BenchmarkRunnerPage.tsx` | **NEW** | Wraps `BenchmarkRunner`. |
| `src/features/benchmark/` | **NEW (P4 + P5)** | `BenchmarkRunner`, `ModelSelector`, `TaskInput`, `VmControl`, `TrajectoryView`, `api.ts` (HTTP + SSE), `types.ts`. |
| `src/features/workspace/screen-viewer/` | The VNC viewer + VM auto-connect / install / shutdown hooks | **Untouched** (this is the "VM visualization pipeline" you want preserved). Now receives `initialVmName` from `BenchmarkRunner.VmControl`. |
| `src/features/workspace/hooks/useAgentStatus.ts` | Polls the in-VM service status via electron IPC | Untouched. |
| `src/components/{AlertDialog, DropdownMenu, InfoDialog}.tsx` | Generic UI primitives | Kept. |
| `app/globals.css` | Tailwind entry | Reconstructed P4 (deleted by accident in P1). |
| `types/electron.d.ts` | Project-wide `Window.electron` typing | Rewritten in P4: 47 method signatures. |
| `i18n/config.ts` | i18next loader for 12 locale JSONs | Stubbed to empty `{en, zh}` (locale JSONs were deleted; `useTranslation` falls back to keys). |

**Deleted from frontend (~70k LOC)**: `src/web/`, `src/desktop/`,
all auth pages, all project pages, `contexts/{Auth,Project}Context`,
`features/{workflow,onboarding}/`, `features/workspace/{file-explorer,
skills, api-panel, sidebar, settings, control-panel,
SkillsExplorer.tsx}`, `features/chat/`, `lib/supabase.ts`,
`electron/recorder/`, `electron/services/{computerStateManager,
computerServerManager, presignedDownloader, presignedUploader}`.

## What original files this build still *expects*

(In case you're hand-deploying without the build scripts.)

| File the deploy expects | Provided by | Notes |
|---|---|---|
| `local_engine.exe` inside the Windows VM | `local_engine/build_scripts/build_nuitka.py` (or PyInstaller) | Built on the host and copied via `serviceDeployer.ts`. |
| Windows ISO (for `vmInstall`) | User-supplied | `vmInstaller.ts` does NOT bundle one. |
| TightVNC MSI for `vm-ensure-vnc` | Hard-coded to filename `tightvnc-2.8.85-gpl-setup-64bit.msi` (see `electron/main.ts`). | Drop it next to the frontend resources; an alternative path can be passed to `ensureVmVnc({ vmName, tightVncMsi })`. |
| `~/.useit/computers` YAML | First call to `computerPoolManager.loadConfig()` writes a default | Edit to add additional VMs. |
| `.env` at the repo root | `cp .env.example .env` | Loaded by `agent.__init__`. |

## How "the original code did X" maps onto today

| Original capability | Today's equivalent |
|---|---|
| Workflow graph orchestration | None. Benchmark is single-task. |
| `FlowProcessor.step()` | `agent.loop.benchmark_loop()` |
| Multi-agent registry | `BenchmarkPlanner` dispatcher (`agent_type` switch) |
| `LangChain UnifiedClient` | Only used by UITars (via lazy import). Others use vendor SDKs directly. |
| State persistence to Redis | Removed. Each `Trajectory` is written as a single JSON file. |
| AI_Run SSE → backend → frontend three-tier | Frontend → agent FastAPI direct. |
| Excel / Word / PPT / AutoCAD CUA | Deleted; out-of-scope for OSWorld-style benchmarks. |
| Skills registry (load `.skill` scripts) | Deleted. |
| Recorder (input + screen) | Deleted. OSWorld already records via Trajectory. |
| Project / chat / file explorer UI | Deleted. UI = single BenchmarkRunner page. |
| Auth (Supabase) | Deleted. Single-machine tool. |
| Multi-VM session binding / scheduling | Deleted from IPC; pool kept read-only. |
| `electron.fs-*` filesystem IPC | Deleted (15 handlers). |
