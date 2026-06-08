# Review Log

## 2026-05-13

### Error Log

- **Issue**: `uv run osworld-bench-check` failed with:
  - `ModuleNotFoundError: No module named 'scripts'`
- **Repro Command**:
  - `uv run osworld-bench-check`
- **Impact**:
  - All console entry points defined in `[project.scripts]` that import `scripts.*` could not run from installed package context.
- **Root Cause**:
  - `pyproject.toml` excluded `scripts*` from package discovery.
  - `scripts/` also lacked `__init__.py`, so it was not a regular import package.

### Change Log

- **Added**: `scripts/__init__.py`
  - Purpose: make `scripts` importable as a package.
- **Updated**: `pyproject.toml`
  - Added `scripts*` to `[tool.setuptools.packages.find].include`
  - Removed `scripts*` from `[tool.setuptools.packages.find].exclude`
- **Updated**: `pyproject.toml` (uv config cleanup)
  - Removed deprecated `[tool.uv].dev-dependencies`
  - Added `[dependency-groups].dev` with:
    - `pytest>=8.0`
    - `pytest-asyncio>=0.23`
    - `ruff>=0.5`

### Verification Log

- **Command**: `uv run osworld-bench-check --quiet`
- **Result**: success
  - `FAIL 0`
  - `SKIP 2` (expected: VM name/snapshot not configured)

### Notes

- No behavior changes to benchmark runtime logic were introduced.
- This fix is packaging/distribution scoped and unblocks CLI entry execution.

---

## 2026-05-13 (Update 2)

### Error Log

- **Issue**: `uv run osworld-bench-test-vm` printed a confusing startup summary when neither `--vm-name` nor `--computer-url` was provided.
  - Previous output implied direct probe mode from the `vm` line:
    - `vm: (none — using --computer-url)`
  - Then exited with:
    - `error: --vm-name ... is required unless --computer-url is set.`
- **Impact**:
  - Misleading UX during first-time setup; users could not tell that `--computer-url` was actually empty.

### Change Log

- **Updated**: `scripts/test_vm.py`
  - Added explicit `computer_url` line in startup summary.
  - Corrected `vm` display text so "direct probe mode" only appears when `--computer-url` is truly set.
  - Replaced terse validation error with actionable guidance and examples:
    - use `--vm-name` / `BENCH_VM_NAME`, or
    - use `--computer-url http://<vm-ip>:8324`.

### Verification Log

- **Command**: `uv run python scripts/test_vm.py`
- **Expected**: when no `--vm-name` and no `--computer-url`, script now clearly shows `computer_url: (none)` and exits with actionable error text.

---

## 2026-05-13 (Update 3)

### Error Log

- **Issue A**: `osworld-bench-test-vm` snapshot argument failed parsing when snapshot name contained spaces/symbols and was not quoted.
  - Example failure:
    - `error: unrecognized arguments: - 15:29:52)`
- **Issue B**: `engineering_agent\scripts\start_all.bat` failed when executed outside its own directory.
  - Symptoms:
    - `系统找不到指定的路径。`
    - `pnpm 不是内部或外部命令`

### Change Log

- **Updated**: `engineering_agent/scripts/start_all.bat`
  - Resolve repo/frontend paths via `%~dp0` (script-location based), no longer cwd-dependent.
  - Set default `AGENT_HOST` / `AGENT_PORT` with `if not defined`.
  - Fix agent startup command to use real env expansion.
  - Add explicit `pnpm` existence check with actionable install/run hints.

### Notes

- Snapshot names containing spaces/parentheses/slashes must be quoted:
  - `--vm-snapshot "UseIt-Dev-VM-(2026/1/28 - 15:29:52)"`

---

## 2026-05-13 (Update 4)

### Error Log

- **Issue A**: `engineering_agent\scripts\start_all.bat` failed in frontend bootstrap with:
  - `[ERR_PNPM_NO_PKG_MANIFEST] No package.json found in ...\engineering_agent\frontend`
- **Issue B**: `pnpm install` failed under newer pnpm policy with:
  - `ERR_PNPM_IGNORED_BUILDS` (`electron` / `esbuild` postinstall scripts blocked)
- **Issue C**: `electron` postinstall binary download timed out:
  - `RequestError: connect ETIMEDOUT ...:443`
- **Issue D**: `pnpm dev` failed when Vite default port was occupied:
  - `Error: Port 3000 is already in use`

### Change Log

- **Added**: `engineering_agent/frontend/package.json`
  - Restored frontend project manifest, dependencies, and scripts (`dev`, `build`, `build:electron`, `typecheck`, `pack`).
- **Added**: `engineering_agent/frontend/tsconfig.json`
  - Restored renderer TypeScript config (Vite + React + alias `@/*`).
- **Added**: `engineering_agent/frontend/electron/tsconfig.json`
  - Restored Electron-main compilation output to `dist/main/electron`.
  - Included `src/types/computer.ts` to satisfy cross-layer runtime imports from Electron services.
- **Added**: `engineering_agent/frontend/scripts/dev.mjs`
  - Added no-extra-deps dev orchestrator:
    - starts Vite + `tsc --watch` + Electron together,
    - watches compiled Electron JS and restarts Electron on main-process code changes.
  - Added dynamic dev port selection (3000-3005) to avoid hard failure on occupied `3000`.
- **Updated**: `engineering_agent/frontend/electron/main.ts`
  - Dev renderer URL now reads `ELECTRON_RENDERER_URL` env var (fallback `http://127.0.0.1:3000`).
- **Updated**: `engineering_agent/frontend/pnpm-workspace.yaml`
  - Explicitly allowed build scripts for:
    - `electron`
    - `esbuild`
- **Updated**: `engineering_agent/scripts/start_all.bat`
  - Added one-time frontend dependency bootstrap when `node_modules` is missing.
  - Switched launcher calls to `pnpm.cmd` for Windows compatibility.
  - Added default `ELECTRON_MIRROR` fallback to improve Electron binary download reliability.

### Verification Log

- **Command**: `pnpm.cmd install` (frontend)
  - First run: failed due `ERR_PNPM_IGNORED_BUILDS`.
  - After workspace allowlist: `esbuild`/`electron` postinstall executed.
- **Command**: `$env:ELECTRON_MIRROR='https://npmmirror.com/mirrors/electron/'; pnpm.cmd install`
  - Result: success; `electron` binary downloaded via mirror.
- **Command**: `pnpm.cmd run build:electron`
  - Result: success (`tsc -p electron/tsconfig.json`).
- **Command**: `pnpm.cmd run typecheck`
  - Result: success (`tsc -p tsconfig.json --noEmit`).

### Notes

- On this host, PowerShell execution policy blocks `pnpm.ps1`; use `pnpm.cmd ...` when invoking from PowerShell.
- If Electron download times out again on GitHub source, set:
  - `ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/`

---

## 2026-05-14 (Update 5)

### Error Log

- **Issue A**: `osworld-bench-test-vm` often reached `/screen` but failed `/screenshot`:
  - `screenshot failed: {'success': False, 'error': 'screen grab failed'}`
- **Diagnosis**:
  - `UseItLocalEngine` process was running in **Session 0** while desktop user session was **Session 2**.
  - This state can still return `/health` and `/screen`, but screenshot capture may fail on non-interactive desktop.
- **Issue B**: Electron UI sometimes appeared to load old content from prior `localhost:3000`.
  - Root cause: dev bootstrap could start Electron against stale compiled `dist/main/electron/main.js`.

### Change Log

- **Updated**: `engineering_agent/frontend/scripts/dev.mjs`
  - Added one-shot `tsc -p electron/tsconfig.json` before watch/start to avoid stale main-process bundle.
  - Added `.dev-renderer-port` output file in frontend root for debugging actual renderer port.

### Verification Notes

- VM diagnostics confirmed mismatch case:
  - `local_engine.exe` in Session 0
  - `explorer.exe` in Session 2
- Direct probe command still reproduces screenshot failure when service is bound to non-interactive session:
  - `uv run osworld-bench-test-vm --computer-url http://<vm-ip>:8324 --continue-on-fail`

---

## 2026-05-14 (Update 6)

### Error Log

- **Issue**: Running `engineering_agent\scripts\start_all.bat` still occasionally triggered:
  - `[ERR_PNPM_NO_PKG_MANIFEST] No package.json found in D:\...\osworld-bench-win`
- **Impact**:
  - Frontend bootstrap could fall back to wrong working directory and invoke pnpm from repo root.

### Change Log

- **Updated**: `engineering_agent/scripts/start_all.bat`
  - Added hard check for `%FRONTEND_DIR%\package.json` before any pnpm action.
  - Switched all frontend pnpm calls to explicit directory mode:
    - `pnpm.cmd -C "%FRONTEND_DIR%" install`
    - `pnpm.cmd -C "%FRONTEND_DIR%" dev`
  - Removed dependence on shell `cd` state for frontend commands.
- **Updated**: `engineering_agent/frontend/scripts/dev.mjs`
  - `cwd` now derives from script location (`import.meta.url`) instead of `process.cwd()`.
  - Expanded dev port scan range from `3000-3005` to `3000-3100` to avoid local port contention.

### Verification Log

- **Command**: `pnpm.cmd -C <frontend> install`
  - Result: success.
- **Command**: `pnpm.cmd -C <frontend> run typecheck`
  - Result: success.
- **Command**: `pnpm.cmd -C <frontend> run build:electron`
  - Result: success.

---

## 2026-05-14 (Update 7)

### Error Log

- **Issue**: Desktop UI showed:
  - `workspace.vmConnect.unsupported.requirePro`
  - `Current system does not support local virtual machines ...`
- **Observed fact**:
  - Host is actually Windows Pro (`OperatingSystemSKU=48`).

### Root Cause

- Frontend `vmCheckEnvironment()` wrapper treated Electron IPC response as direct payload.
- Real IPC shape is `{ success: boolean, data: EnvironmentCheckResult }`.
- `env.isProOrEnterprise` became `undefined` and was interpreted as `false`.

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/workspace/screen-viewer/services/vmElectronApi.ts`
  - Added IPC response unwrapping for `vmCheckEnvironment`.
  - Added failure-path throw when `success=false`.
  - Preserved backward compatibility for direct-payload responses.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 12)

### Error Log

- **Issue**: UI showed `VNC disconnected before handshake`, while console also logged VM cache clear:
  - `[VM Cache] Cleared cache for UseIt-Dev-VM-14 due to missing VM error`

### Root Cause

- Renderer wrapper `ensureVmVnc()` did not unwrap IPC `{ success, ... }` responses.
- When main process returned `{ success: false, error: ... }`, renderer treated it as success and continued to call VNC connect, producing misleading handshake errors.

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/workspace/screen-viewer/services/vmElectronApi.ts`
  - Added IPC unwrapping for `ensureVmVnc`.
  - Throws explicit error when `success === false`.
  - Returns normalized success payload on `success === true`.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 13)

### Error Log

- **Issue**: VM connect flow failed early with:
  - `TightVNC installer not found (tightvnc-2.8.85-gpl-setup-64bit.msi)`
- **Impact**:
  - Even when TightVNC was already installed in VM, missing local installer still blocked connection flow.

### Root Cause

- `ensureVmVncInstalled()` required local MSI before checking whether VM already had `tvnserver` service.

### Change Log

- **Updated**: `engineering_agent/frontend/electron/main.ts`
  - Refactored `ensureVmVncInstalled()` into two phases:
    1. check/start existing `tvnserver` in VM first (and ensure firewall rule),
    2. only require local MSI and install when service is truly missing.
  - New error text now distinguishes:
    - "service already present" path (no installer needed),
    - "service missing and installer missing" path (actionable installer restore required).

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run build:electron`
  - Result: success.
- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 14)

### Error Log

- **Issue**: VNC connect path still failed with no actionable main-process diagnostics:
  - renderer showed `Connection closed (code: 1006)`.

### Root Cause

- `vncProxy` was imported in Electron main process but never explicitly started in current dev flow.

### Change Log

- **Updated**: `engineering_agent/frontend/electron/main.ts`
  - Added explicit VNC proxy bootstrap:
    - starts once on `ws://127.0.0.1:16080`
    - logs listening and runtime errors
    - stops proxy during app shutdown (`before-quit`)

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run build:electron`
  - Result: success.
- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 15)

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/workspace/screen-viewer/hooks/useVncConnection.ts`
  - Refined handshake failure message to point at VNC port `5900` explicitly.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 16)

### Error Log

- **Issue**: Starting a task from UI failed with:
  - `POST /run_task failed: 422 {"detail":[{"type":"missing","loc":["query","req"],"msg":"Field required","input":null}]}`
- **Observed side signal**:
  - `GET /openapi.json` returned 500 on running agent service.

### Root Cause

- `agent/api.py` uses `from __future__ import annotations`.
- Request model classes (`RunTaskRequest`, `PredictStepRequest`, VM body models) are declared inside `make_app()`.
- FastAPI resolves string annotations via module globals; unresolved local classes made endpoint parameter inference degrade to query-param expectation for `req`.

### Change Log

- **Updated**: `agent/api.py`
  - Registered local request model classes into module globals right after declaration:
    - `VMSpecModel`, `RunTaskRequest`, `PredictStepRequest`
    - `_VmRestoreBody`, `_VmPrepareBody`
  - Keeps runtime annotation resolution stable under postponed evaluation.

### Verification Log

- **Command**: `uv run python -c "import agent.api as a; app=a.make_app(); o=app.openapi(); print('/run_task' in o['paths'], 'requestBody' in o['paths']['/run_task']['post'])"`
  - Result: `True True`
  - `/run_task` now has `requestBody` and no query `req` parameter.

---

## 2026-05-15 (Update 17)

### Error Log

- **Issue**: UI still received old `422 query req` response after code fix.
- **Observed environment fact**:
  - `127.0.0.1:8326` listener existed but could not be inspected/killed under current permission scope.
  - This can cause frontend to hit an older/stale backend process.

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/benchmark/api.ts`
  - `agentBase()` now supports `VITE_AGENT_URL` in addition to `window.__OSWORLD_AGENT_URL__`.
- **Updated**: `engineering_agent/scripts/start_all.bat`
  - Exports `VITE_AGENT_URL=http://%AGENT_HOST%:%AGENT_PORT%` by default.
  - Ensures frontend and backend ports stay aligned when overriding `AGENT_PORT`.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-15 (Update 18)

### Error Log

- **Issue**: UI still showed old `422 query req` error after backend schema fix.

### Diagnosis

- In-process validation with `fastapi.testclient` against current `agent.api.make_app()`:
  - `POST /run_task` returns `200` (SSE), not `422`.
- Conclusion: runtime traffic is still reaching a stale/other backend instance, not current code path.

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/benchmark/api.ts`
  - Error message now includes full request URL:
    - `POST http://.../run_task failed: ...`
  - Makes port/target mismatch immediately visible.
- **Updated**: `engineering_agent/scripts/start_all.bat`
  - Added preflight guard: if `AGENT_PORT` is already LISTENING, launcher aborts with PID and guidance.
  - Prevents silently attaching frontend to stale backend process.

### Verification Log

- **Command**: `uv run python - <<TestClient snippet>>` against `agent.api.make_app()`
  - Result: `/run_task` status `200`.
- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-18 (Update 19)

### Error Log

- **Issue**: UI reported `Failed to load /models from agent: Failed to fetch`.

### Root Cause

- `start_all_with_local_engine.bat` relied on inherited environment variables, but the Electron/renderer child process was not guaranteed to see the intended agent URL override.

### Change Log

- **Updated**: `engineering_agent/scripts/start_all_with_local_engine.bat`
  - Explicitly sets:
    - `AGENT_PORT=18326`
    - `VITE_AGENT_URL=http://127.0.0.1:18326`
  - Before calling `start_all.bat`, ensuring the spawned backend/frontend agree on the same agent endpoint.

### Verification Log

- **Command**: pending (requires restart of the launcher script).

---

## 2026-05-18 (Update 20)

### Error Log

- **Issue**: UI `ModelSelector` showed:
  - `No profiles (Failed to fetch)`
  - `Failed to load /models from agent: Failed to fetch`
- **Observed runtime fact**:
  - `http://127.0.0.1:18326/health` reachable
  - `http://127.0.0.1:8326/health` unreachable

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/benchmark/api.ts`
  - Added runtime fallback agent bases:
    - primary from `__OSWORLD_AGENT_URL__` / `VITE_AGENT_URL` / default
    - fallback to `http://127.0.0.1:18326` and `http://localhost:18326`
  - `fetchModelProfiles()` and `fetchAgentHealth()` now try bases in order and surface URL-specific errors.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-14 (Update 8)

### Error Log

- **Issue**: Electron console repeatedly printed:
  - `[ServiceDeployer] PowerShell error: $`
- **Impact**:
  - Real PowerShell failure reason was hidden, making VM service troubleshooting impossible.

### Root Cause

- In `extractPowerShellError()`, regex used:
  - `VM Command Error:\\s*([^_\\r\\n]+)`
- This stops at underscore (`_`), so messages beginning with `$_` or containing `_` were truncated to a single `$`.

### Change Log

- **Updated**: `engineering_agent/frontend/electron/services/serviceDeployer.ts`
  - Changed regex to:
    - `VM Command Error:\\s*([^\\r\\n]+)`
  - Now captures full single-line VM command error text.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run build:electron`
  - Result: success.

---

## 2026-05-15 (Update 9)

### Error Log

- **Issue A**: `start_all.bat`/`pnpm dev` sometimes triggered repeated Electron startup errors before Vite became ready:
  - `ERR_CONNECTION_REFUSED` for `http://127.0.0.1:3000/`
- **Issue B**: `ServiceDeployer` PowerShell errors were still noisy (CLIXML fragments / `$_` wrappers), which obscured root cause.
- **Issue C**: service package files missing on host:
  - `engineering_agent/frontend/resources/services/local_engine/local_engine.exe` not found.

### Change Log

- **Updated**: `engineering_agent/frontend/scripts/dev.mjs`
  - Added explicit wait for Vite TCP listener before launching Electron.
  - Avoids early renderer `loadURL` failure race.
- **Updated**: `engineering_agent/frontend/electron/services/serviceDeployer.ts`
  - Improved PowerShell error extraction:
    - skips placeholder `VM Command Error: $_`,
    - prioritizes last meaningful `VM Command Error` line,
    - decodes common XML entities from CLIXML snippets.
  - Changed VM invocation catch block to throw concise message via exception text:
    - `throw "VM Command Error: $($_.Exception.Message)"`
  - Added UTF-8 output/input encoding prelude for PowerShell and stricter invocation flags:
    - `-NoProfile -NonInteractive -ExecutionPolicy Bypass`
  - Improved missing-artifact message with actionable build/deploy command:
    - `uv run python engineering_agent/local_engine/build_scripts/build_nuitka.py --pyinstaller --deploy`

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run build:electron`
  - Result: success
- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success

---

## 2026-05-18 (Update 21)

### Error Log

- **Issue**: `Run finished` ended with:
  - `HTTPStatusError: Server error '502 Bad Gateway' for url 'http://127.0.0.1:8324/api/v1/computer/screen'`
- **Observed fact**:
  - The failing request is going to `127.0.0.1:8324`, not the VM's resolved IP.
  - `BenchmarkRunner` only sends `vm` settings when `VmControl.enabled` is checked; otherwise it keeps the default `computer_url`.

### Diagnosis

- This is no longer a syntax / packaging / FastAPI schema problem.
- The codebase is at the **P6 end-to-end validation stage**.
- The current blocker is the **real runtime path**:
  - either the task is still running in direct-host mode instead of VM mode,
  - or the target `local_engine` instance is failing its `/screen` path in the interactive VM session.

### Notes

- `PROGRESS.md` already marks P1-P5 as complete and P6 as the remaining stage.
- The remaining work is environment verification and runtime stabilization, not core feature construction.

---

## 2026-05-18 (Update 22)

### Error Log

- **Issue**: VM `local_engine` startup logs still showed old controller set:
  - `Available APIs: ['word', 'excel', 'ppt']`
- **Issue**: `GET /api/v1/computer/screen` could fail as 502/500 when screen capture backend was fragile or the task ran in a non-interactive session.

### Change Log

- **Updated**: `engineering_agent/local_engine/controllers/computer_use/win_executor/handlers/screen.py`
  - Added screenshot backend fallback path.
  - Added structured capture source/error fields for diagnostics.
- **Updated**: `engineering_agent/local_engine/api/v1/computer.py`
  - `GET /screen` now returns structured failure payload instead of immediately raising 500.
- **Updated**: `engineering_agent/local_engine/scripts/check_vm_task.ps1`
  - Switched diagnostics from `UseItComputerServer` to `UseItLocalEngine`.
  - Added session check for `local_engine` process.

### Backup

- Created filesystem backup at:
  - `D:\cut_verse_codebase-main\osworld-bench-win_p6_backup_20260518_194437`


### Notes

- Added `engineering_agent/scripts/start_all_with_local_engine.bat`
  - One-shot wrapper that builds/deploys `local_engine.exe` first, then starts `start_all.bat`.

---

## 2026-05-15 (Update 10)

### Error Log

- **Issue**: Running `engineering_agent/scripts/start_all_with_local_engine.bat` appeared to have "no response".
- **Root Cause A**: Script exited early on `uv` cache permission error:
  - `Failed to initialize cache at D:\uv_data\cache ... Access is denied`
- **Root Cause B**: Build then failed due missing dependency:
  - `PyInstaller not found`

### Change Log

- **Updated**: `engineering_agent/scripts/start_all_with_local_engine.bat`
  - Set `UV_CACHE_DIR` to repo-local writable path:
    - `%REPO_ROOT%\.uv-cache`
  - Ensure cache dir exists before build.
  - Added `pause` on failure branches so error remains visible in terminal/window.

### Verification Log

- **Command**: `cmd /c engineering_agent\\scripts\\start_all_with_local_engine.bat`
  - Result: script now shows explicit failure reason instead of silent exit.
  - Current blocker shown by script: `PyInstaller not found`.

---

## 2026-05-15 (Update 11)

### Error Log

- **Issue**: After updating `C:\\Users\\Administrator\\.useit\\computers`, UI still defaulted to `UseIt-Dev-VM`.

### Root Cause

- Renderer default VM name was hardcoded (`DEFAULT_VM_NAME = 'UseIt-Dev-VM'`).
- Screen viewer initialization did not bootstrap VM name from computer-pool config.

### Change Log

- **Updated**: `engineering_agent/frontend/src/features/workspace/screen-viewer/ScreenViewer.tsx`
  - Added startup bootstrap logic (when `initialVmName` is not provided):
    - first tries last-used computer (`computerPoolGetLastUsed` + `computerPoolGetComputer`)
    - then falls back to first VM entry from `computerPoolGet`
  - Added compatibility unwrapping for IPC payload shape (`{ success, ... }` vs direct payload).
  - Preserves explicit user/caller selection; only overrides hardcoded fallback default.

### Verification Log

- **Command**: `pnpm.cmd -C engineering_agent\\frontend run typecheck`
  - Result: success.

---

## 2026-05-19

### Error Log

- **Issue**: Runtime failed with `ModuleNotFoundError: No module named 'openai'`.
- **Impact**:
  - Any import path that touched `AI_Run.useit_ai_run.llm_utils` could crash at startup.
  - The failure happened even when the selected benchmark model did not require the OpenAI SDK.

### Root Cause

- `AI_Run/useit_ai_run/llm_utils/__init__.py` eagerly imported all adapters.
- `AI_Run/useit_ai_run/llm_utils/unified_client.py` also eagerly imported every adapter class at module load.
- `openai` is only needed for a subset of adapters, so this turned an optional dependency into a hard startup dependency.

### Change Log

- **Updated**: `AI_Run/useit_ai_run/llm_utils/adapters/__init__.py`
  - Switched adapter exports to lazy optional imports.
- **Updated**: `AI_Run/useit_ai_run/llm_utils/__init__.py`
  - Removed hard adapter imports.
  - Re-export now only includes adapter symbols that are actually available.
- **Updated**: `AI_Run/useit_ai_run/llm_utils/unified_client.py`
  - Replaced eager adapter imports with lazy adapter resolution by name.
  - Missing optional SDKs now fail only when the corresponding model/provider is selected.

### Verification Log

- **Command**: `uv run python -c "from AI_Run.useit_ai_run.llm_utils import UnifiedClient; print('ok')"`
- **Result**: success
