# VM pipeline (AI-facing)

> Everything related to "how the host talks to and visualises the
> Windows VM". Read alongside [`ARCHITECTURE.md`](./ARCHITECTURE.md)
> and [`CODE_MAP.md`](./CODE_MAP.md). When changing any of the cells
> below, update the matching row in `CODE_MAP.md` too.

The pipeline has three independent rails. They share the host but
they do not depend on each other at runtime — the agent loop can run
headless while the renderer is closed; the VNC viewer can be open with
no agent running.

```
┌─ Rail 1: Control ───────┐  ┌─ Rail 2: Driving ─────────┐  ┌─ Rail 3: Visual ─────┐
│ Hyper-V cmdlets         │  │ Local Engine HTTP         │  │ VNC over WS proxy    │
│ (revert / start / IP /  │  │ (screenshot / step /      │  │ (renderer ↔ VM       │
│  snapshot / install)    │  │  screen info)             │  │  graphical desktop)  │
└─────────────────────────┘  └───────────────────────────┘  └──────────────────────┘
         │                              │                              │
         ▼                              ▼                              ▼
  ┌──────────────────────────────────────────────────────────────────────┐
  │                       Hyper-V Windows VM                             │
  │  ┌────────────────────────────┐         ┌─────────────────────┐      │
  │  │ local_engine.exe :8324     │         │ TightVNC server     │      │
  │  │  (Scheduled Task           │         │  :5900 (installed   │      │
  │  │   UseItLocalEngine,        │         │   by vm-ensure-vnc) │      │
  │  │   interactive session)     │         └─────────────────────┘      │
  │  └────────────────────────────┘                                      │
  └──────────────────────────────────────────────────────────────────────┘
```

## Rail 1 — VM control (Hyper-V cmdlets)

Two parallel implementations, sharing the same set of cmdlets:

| From | Caller | Code |
|---|---|---|
| **Headless** (CLI / agent FastAPI) | `agent.vm_manager.VMManager` | All PowerShell snippets live in `agent/vm_manager.py`. Spawned via `asyncio.create_subprocess_exec(_powershell_path(), …)`. |
| **Renderer** (Electron UI) | `window.electron.{startVm, stopVm, listVmSnapshots, restoreVmSnapshot, createVmSnapshot, getVmIp, getVmStatus, …}` | IPC handlers in `engineering_agent/frontend/electron/main.ts`. They embed similar PowerShell strings + use `vmInstaller.ts` / `serviceDeployer.ts` services for multi-step flows. |

**Why two**: the FastAPI lives in a separate Python process the
renderer can't reach in-process. Each rail uses the cmdlets that suit
its own UX. They MUST stay behaviourally consistent. When you add a
new VM control verb:

1. Implement in `agent/vm_manager.py` (canonical).
2. If the UI needs it, add an IPC in `electron/main.ts` + `preload.ts`
   + `types/electron.d.ts`.
3. Document the new verb in [`CODE_MAP.md`](./CODE_MAP.md) and in
   [`ARCHITECTURE.md`](./ARCHITECTURE.md) "Key contracts" table.

### PowerShell cmdlets in play

| Verb in code | Hyper-V cmdlet | Where |
|---|---|---|
| `exists` | `Get-VM` | `vm_manager.py` |
| `get_state` | `(Get-VM).State` | `vm_manager.py` + `electron/main.ts: get-vm-status` |
| `get_ip` | `Get-VMNetworkAdapter \| IPAddresses` | both |
| `start` | `Start-VM` | both |
| `stop` | `Stop-VM -Force` / `-TurnOff` | both |
| `list_snapshots` | `Get-VMCheckpoint \| ConvertTo-Json` | both |
| `create_snapshot` | `Checkpoint-VM` | both |
| `restore_snapshot` | (force-stop) + `Restore-VMCheckpoint -Confirm:$false` | both |
| `vm-install` | `New-VM` + `Add-VMDvdDrive` + Sysprep | `vmInstaller.ts` (renderer-only) |
| `service-deploy` | `Copy-VMFile` + `Register-ScheduledTask` | `serviceDeployer.ts` (renderer-only) |
| `vm-share-ensure` | `New-SmbShare` + `New-VMHardDiskDrive`-adjacent net use | `vmShareManager.ts` (renderer-only) |

`agent.vm_manager.VMManager.prepare(spec)` is the **composite verb**
the agent loop uses end-to-end: revert → start → wait_ip → wait_for_local_engine.

## Rail 2 — In-VM Local Engine (HTTP)

The VM runs `local_engine.exe` (Nuitka-built FastAPI) on port 8324 as
a Scheduled Task in the interactive user session. This is the **only**
thing the agent loop talks to per step.

**Always-on endpoints** (renderer + agent both use these):

```
GET  /health                       —  liveness
GET  /api/v1/computer/screen       —  {width, height, scale, ...}
POST /api/v1/computer/screenshot   —  {resize?} → {image_base64, ...}
POST /api/v1/computer/step         —  {actions: [...]} → {action_results}
GET  /api/v1/system/{health,info,capabilities}
```

**Action types** (`controllers/computer_use/controller.py`):

```
click · double_click · move · drag · scroll
type · keypress · key · hotkey · key_down · key_up
mouse_down · mouse_up
screenshot · screen_info · wait · stop
batch  (compound; nested actions executed in sequence)
code   (legacy; no-op in benchmark build — returns "skipped")
```

The agent's `loop.py:_device_action_to_cua_dict` is the **sole
translator** from `gui_v3.models.DeviceAction` to these wire dicts.
Adding a new action type means:

1. Add the enum value in `gui_v3/models.py:ActionType`
2. Map it in `_device_action_to_cua_dict`
3. Implement the corresponding handler in
   `local_engine/controllers/computer_use/controller.py`
4. List it in `local_engine/api/v1/system.py:get_capabilities`
5. Update the action table in [`ARCHITECTURE.md`](./ARCHITECTURE.md)

## Rail 3 — VNC visualization

Purely a host-side affair; the VM only needs a VNC server (TightVNC,
installed by `vm-ensure-vnc` IPC).

```
renderer:noVNC  ─── WebSocket ──►  electron main:vncProxy  ─── TCP ──►  VM:5900
                                   (vncProxy.ts, ~120 lines)
```

| Layer | File | Notes |
|---|---|---|
| React component | `src/features/workspace/screen-viewer/ScreenViewer.tsx` | Owns layout + VM state machine. Picks `initialVmName` from the parent and stays in `connectionType='local'`. |
| noVNC client | `src/features/workspace/screen-viewer/services/vncClient.ts` | Wraps `@novnc/novnc`. |
| Connection hooks | `src/features/workspace/screen-viewer/hooks/{useVncConnection, useLocalVmAutoConnect, useRemoteConnection, useVmShutdown, useVmEnvironment}.ts` | Auto-connect, retries, environment checks. |
| UI sub-components | `screen-viewer/components/{ConnectionTopBar, EmptyStatePanel, ShutdownModal, VmInstallPanel}.tsx` | TopBar, empty/error states, VM install wizard. |
| TCP-over-WS bridge | `electron/vncProxy.ts` | Renderer can't open raw TCP sockets; the proxy translates noVNC's WebSocket frames into 5900 traffic. |
| Helpers | `screen-viewer/services/{vmElectronApi, vmErrorClassifier}.ts` | Wraps `window.electron.*` and classifies "VM missing" vs "permission" vs "network" errors. |

`BenchmarkRunner.tsx` is the **only** place that hands `ScreenViewer`
a VM name; it does so from the `VmControl` state when "Restore
snapshot before run" is toggled on. The `key={...}` prop forces
ScreenViewer to remount when the VM name changes so the auto-connect
hook re-runs cleanly.

## End-to-end "first run" sequence

```
1. host:  uv sync --extra anthropic
2. host:  cp .env.example .env  →  edit ANTHROPIC_API_KEY + BENCH_VM_NAME
3. host:  osworld-bench-check               (rail-1 verbs are exercised)
4. host:  osworld-bench-test-vm             (all 3 rails, headless)
       └─ stages: hyperv → vm-exists → snapshot → prepare
                   → /screen → /screenshot → /step  (rail 2 in full)
5. host:  uvicorn agent.api:app             (start FastAPI)
   host:  cd engineering_agent/frontend && pnpm dev   (start Electron)
       └─ BenchmarkRunner: ModelSelector + VmControl.enable=true
                            → ScreenViewer auto-connects (rail 3)
       └─ Click "Start task" → POST /run_task (rails 1+2)
```

## Files needed at runtime (host)

| Required | Purpose | Failure mode if missing |
|---|---|---|
| `.env` at repo root | API keys, default VM/snapshot | `osworld-bench-check` reports `FAIL: no API key configured` |
| `agent/`, `AI_Run/`, `engineering_agent/` (this repo) | Code | (obvious) |
| `pyproject.toml` deps installed | runtime libs | ImportError on first call |
| `python-dotenv` (core dep) | `.env` loading | `.env` silently ignored, OS env still works |
| `httpx`, `fastapi`, `uvicorn`, `loguru`, `pydantic`, `PIL`, `pyyaml` (core deps) | Local Engine client + FastAPI | ImportError on first call |
| At least one of `anthropic`, `openai`, `google-genai`, `dashscope`, `volcengine-python-sdk` | Vendor SDK for the chosen mm_agent | `osworld-bench-check --model X` fails at "Planner construct" |
| `engineering_agent/frontend/node_modules` | UI deps (if running UI) | `pnpm dev` fails to start |
| `engineering_agent/frontend/resources/services/local_engine/local_engine.exe` | Optional host-side dev local engine (`localEngineManager.ts`) | Electron's `ensureLocalEngineRunning` returns "not found"; benchmark still works against a VM-side service. |

## Files needed inside the VM

| Required | Purpose | How it gets there |
|---|---|---|
| `C:\UseIt\services\local_engine\local_engine.exe` | The HTTP service the agent talks to | `serviceDeployer.ts:service-deploy` IPC copies it from the host and registers a Scheduled Task. |
| Scheduled Task `UseItLocalEngine` | Runs `local_engine.exe` in the interactive session at user logon | Created by `serviceDeployer.ts`. Use `scripts/check_vm_task.ps1` to diagnose. |
| TightVNC server (port 5900) | For rail-3 visualisation | `electron.ensureVmVnc({vmName, tightVncMsi})` IPC installs it. Hard-codes filename `tightvnc-2.8.85-gpl-setup-64bit.msi` (see `electron/main.ts`). |
| Windows Firewall rule for 8324 + 5900 | Inbound from the host | Either configure inside the VM or rely on the default `Private` profile allowing the Default Switch. |

## Mapping back to the original codebase

| Today's file | Original purpose |
|---|---|
| `agent/vm_manager.py` | **NEW** — the UI used to be the only place with these PowerShell snippets (in `electron/main.ts`). Python-side automation needed a dedicated implementation. |
| `agent/local_engine_client.py` | **NEW** — replaces the renderer-only `chat/handlers/localEngine/router.ts` chain. The original product flowed `AI_Run SSE → backend → frontend → router.ts → guiHandler.ts → http://vm:8324`. We now talk to the same VM API directly. |
| `electron/main.ts: vm-* IPC` | Slimmed-down version of the original UseIt Studio's `vmInstaller.ts` / `serviceDeployer.ts` / `vncProxy.ts`. ~25 IPC handlers kept verbatim. |
| `local_engine/controllers/computer_use/win_executor/` | The original's `computer_server.exe` was merged into `local_engine.exe` long ago. The actual win_executor handlers are unchanged. |
| `engineering_agent/frontend/src/features/workspace/screen-viewer/` | Original "Workspace" page had this as one of many panels. Now it's the left-hand half of the single `BenchmarkRunner` page. |
| `local_engine/local_engine.spec` + `build_scripts/` | Untouched from the original; still produces the same `.exe` that `serviceDeployer.ts` deploys into the VM. |

## When the smoke test fails — diagnostic mapping

`scripts/test_vm.py` reports a precise stage. Use this table to know
which file to look at:

| Stage that FAILed | Look at |
|---|---|
| "Hyper-V available" | Hyper-V is not enabled on the host OS. |
| "VM exists" | `agent/vm_manager.py:VMManager.exists`; cross-check with `Get-VM` in PowerShell. |
| "Snapshot exists" | `agent/vm_manager.py:list_snapshots`; cross-check with `Get-VMCheckpoint`. |
| "Prepare VM" (during revert) | `agent/vm_manager.py:restore_snapshot` PowerShell; failed force-stop or missing permissions. |
| "Prepare VM" (during start) | `Start-VM` failed; integration services / firmware? Try `Start-VM` manually. |
| "Prepare VM" (during wait_ip) | VM booted but Hyper-V Integration Services aren't reporting the address. Make sure the VM auto-logs-in (so the desktop session is alive). |
| "Prepare VM" (during wait_engine) | `local_engine.exe` isn't running, isn't on 8324, or is bound to 127.0.0.1 instead of 0.0.0.0. Run `engineering_agent/local_engine/scripts/check_vm_task.ps1`. |
| "GET /screen" | `local_engine/api/v1/computer.py:get_screen_info`; check `controllers/computer_use/handlers.py:ScreenHandler`. |
| "POST /screenshot" | `local_engine/.../win_executor/handlers/screen.py` + `image_utils.py`. |
| "POST /step (wait 100ms)" | `local_engine/.../controller.py:run_actions`. If everything else works but `wait` fails, you have a deeper Local Engine issue. |
