# P6 QuickStart — End-to-End Run on a Real Windows Host

> Goal of this doc: walk you through everything you need to do **on a
> real Windows + Hyper-V host** to take this repo from `git clone` to
> "Claude (or UITars / Qwen3-VL / …) just completed a benchmark task
> inside a VM, my UI is showing a green trajectory, and the JSON
> artifact is on disk".
>
> If something in this doc breaks the codebase / docs and not your
> environment, please open an issue (or PR — most of the friction is
> documented in §10 *Troubleshooting*).

**Audience**: someone who has used `git`, can run a PowerShell prompt
as Administrator, and has used at least one LLM API.

**Time budget**: ~30 min if Hyper-V + a Windows ISO are already on hand,
~2 hours from scratch (VM install + local_engine.exe build).

---

## 0. Prerequisites

| Item | Check |
|---|---|
| Windows 10/11 Pro/Enterprise (Home does not have Hyper-V) | `winver` |
| Hyper-V enabled | `dism /online /get-featureinfo /featurename:Microsoft-Hyper-V` should say *Enabled* |
| Run prompts as **Administrator** | Hyper-V cmdlets require it |
| Python ≥ 3.11 | `python --version` |
| `uv` (recommended) | `pip install uv` or [download](https://github.com/astral-sh/uv) |
| Node ≥ 20 + `pnpm` ≥ 9 | `node --version && pnpm --version` |
| Disk: ≥ 80 GB free on the install drive | for VM image + checkpoints |
| At least one model API key (Claude is the easiest first run) | `ANTHROPIC_API_KEY=...` |

> 💡 **Don't have a Windows host?** This benchmark must run on Windows
> because Hyper-V + the in-VM `pynput`/`win32api` stack are
> Windows-only. WSL2 is not enough (it has no Hyper-V cmdlets and no
> nested virt in most cases).

---

## 1. Clone + install dependencies (host)

```powershell
git clone https://github.com/XiangwuGUO/cut_verse_codebase.git osworld-bench-win
cd osworld-bench-win

# Python — pick ONE model you'll start with; e.g. anthropic for Claude
uv sync --extra anthropic

# Or grab every vendor SDK at once:
uv sync --extra all
```

If you don't want `uv`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[anthropic]"
```

Install the frontend:

```powershell
cd engineering_agent\frontend
pnpm install
cd ..\..
```

---

## 2. Configure the env file (one place for everything)

Copy the template and edit the keys you actually have:

```powershell
copy .env.example .env
notepad .env
```

Minimum to fill in for a first run with Claude:

```dotenv
ANTHROPIC_API_KEY=sk-ant-...

BENCH_MODEL=claude-4.6-opus[benchmark]
BENCH_VM_NAME=UseIt-Dev-VM
BENCH_VM_SNAPSHOT=clean-baseline
```

Everything else in `.env.example` has sensible defaults.

Sanity-check what got picked up:

```powershell
uv run python scripts/run_benchmark.py --show-env
# or:
uv run osworld-bench --show-env
```

You should see your `ANTHROPIC_API_KEY` redacted to `sk-***xxx` and
`BENCH_MODEL` / `BENCH_VM_NAME` resolved.

---

## 3. Run the preflight checker

```powershell
uv run python scripts/check_env.py
# or:
uv run osworld-bench-check
```

Reads `.env`, verifies deps, ensures Hyper-V is available, looks up
your VM by name, and verifies the snapshot exists. A *green*
`Summary: OK N WARN 0 FAIL 0 SKIP K` line means you're ready.

If anything shows `FAIL`, the message includes the fix
(e.g. *"snapshot 'clean-baseline' not found. Available: …"* tells you
the snapshot name to use, or to make one in §5).

Pass `--probe-health` to also actually revert + boot the VM + hit the
in-VM Local Engine `/health` (slow — takes ~30–90s):

```powershell
uv run osworld-bench-check --probe-health
```

---

## 4. Prepare a Hyper-V VM

You have two paths. Pick **A** if you have a Windows ISO handy, **B**
if you already have a running Hyper-V VM with the in-VM Local Engine
installed.

### 4A. From scratch with the Electron install wizard

1. Start the agent FastAPI in one terminal:
   ```powershell
   uv run uvicorn agent.api:app --host 127.0.0.1 --port 8326
   ```
2. Start the Electron frontend in another:
   ```powershell
   cd engineering_agent\frontend
   pnpm dev
   ```
3. The BenchmarkRunner window opens. The right panel will show the
   ScreenViewer with an *Install VM* button. Click it. The wizard will:
   - Pick a Windows ISO (`vm-select-iso` IPC)
   - Pick an install dir (`vm-select-install-dir`)
   - Create the Hyper-V VM, attach the ISO, boot into setup
     (`vm-install` runs `New-VM` + Sysprep)
   - Walk you through the Windows installer until you reach a desktop
4. After login inside the VM, install Python and our local_engine
   service (see §5).

### 4B. Bring your own VM

You need a Hyper-V VM that:

- Is named (e.g. `UseIt-Dev-VM`)
- Has network connectivity to the host (Default Switch is fine)
- Has `local_engine.exe` installed inside as a Scheduled Task named
  `UseItLocalEngine` (port 8324, interactive session)

If that VM was created by an earlier version of this product, the
service is already there. If not, see §5 to build + deploy it.

---

## 5. Build + deploy `local_engine.exe` into the VM

The Local Engine is the small FastAPI service that runs **inside the
VM** and exposes `/api/v1/computer/{step,screen,screenshot}` to the
host-side agent. The benchmark loop drives the VM through this API.

### 5.1 Build (on the host, or inside the VM)

```powershell
cd engineering_agent\local_engine
pip install -r .  # or rely on uv sync --extra local-engine on the host
pip install pyinstaller nuitka

# PyInstaller (faster, slightly larger):
python build_scripts/build_nuitka.py --use-pyinstaller

# Or Nuitka (slower, smaller, harder to reverse-engineer):
python build_scripts/build_nuitka.py
```

Output: `engineering_agent/local_engine/.release/.../local_engine/local_engine.exe`.

### 5.2 Deploy into the VM via the UI

In the Electron BenchmarkRunner ScreenViewer, click **Deploy services**.
This drives the `serviceDeployer` IPC, which:

1. Copies the built `local_engine.exe` into `C:\UseIt\services\local_engine\` inside the VM
2. Registers a Scheduled Task `UseItLocalEngine` that runs at user
   login in the interactive session
3. Starts the task; verifies `GET http://<vm-ip>:8324/health` returns 200

If something fails, see §10.

### 5.3 Sanity-check from the host

```powershell
# (assume the VM IP is in $vmIp)
Invoke-RestMethod -Uri "http://$vmIp:8324/health"
# → {status: ok, ...}
```

---

## 6. Create the baseline snapshot

You want a **clean state to revert to between tasks** (browser closed,
no leftover files, etc.). Boot the VM, sign in, wait until
`local_engine.exe` is running, then either:

**A) Via the UI**: ScreenViewer → ⋯ menu → *Create snapshot*  (uses
`create-vm-snapshot` IPC).

**B) Via PowerShell**:
```powershell
Checkpoint-VM -Name "UseIt-Dev-VM" -SnapshotName "clean-baseline"
```

You can verify it exists:
```powershell
Get-VMCheckpoint -VMName "UseIt-Dev-VM" | Select-Object Name, CreationTime
```

Put that name into your `.env`'s `BENCH_VM_SNAPSHOT`.

---

## 7. Smoke test — CLI

```powershell
uv run osworld-bench `
  --task "Open Notepad and type 'Hello, OSWorld!'" `
  --max-steps 15 `
  --output runs/p6-smoke
```

(Because `BENCH_VM_NAME` and `BENCH_VM_SNAPSHOT` are in `.env`, you
don't need to pass `--vm-name` / `--vm-snapshot`.) Expected stdout
roughly:

```
=== [adhoc] Open Notepad and type 'Hello, OSWorld!' ===
  vm: name='UseIt-Dev-VM' snapshot='clean-baseline' wait=90s
  vm[restore] Restoring snapshot 'clean-baseline'…
  vm[start] Starting VM (was 'Off')…
  vm[wait_ip] Waiting for VM IPv4…
  vm[wait_engine] Waiting for Local Engine at http://192.168.1.50:8324/health…
  vm[ready] VM ready at http://192.168.1.50:8324
  → ?  steps=8  halted=completed  completed_self=True  written=runs/p6-smoke/adhoc.json

Summary written to runs/p6-smoke/summary.json (1 cases)
```

The `?` means the (default) `StubEvaluator` couldn't make a verdict —
trajectory ran fine, just no judge.

Open `runs/p6-smoke/adhoc.json` to see per-step screenshots,
reasoning, and actions.

---

## 8. Run via the UI

In the Electron BenchmarkRunner:

1. **ModelSelector** — pick `claude-4.6-opus[benchmark]` (or whatever
   matches your `.env`). The api_key / base_url come from `.env` so
   you can leave those fields empty.
2. **VmControl** — tick *Restore Hyper-V snapshot before run*. The
   snapshot dropdown should auto-populate via
   `electron.listVmSnapshots`; pick `clean-baseline`.
3. **TaskInput** — type the same Notepad task.
4. Click **Start task**.

You'll see:
- `VM: [restore] Restoring snapshot 'clean-baseline'…` → `[ready]
  http://…`
- Step cards stream in on the right (observation / reasoning / actions)
- The left VNC viewer mirrors the VM, so you can see Notepad open and
  text appear

Click **Abort** to stop early; the partial trajectory is still saved.

---

## 9. Multi-task suite

Drop one YAML file per task in `tasks/`:

```yaml
# tasks/notepad_typing.yaml
instruction: "Open Notepad and type 'Hello, OSWorld!'"
vm:
  snapshot: clean-baseline
task_config:
  expected_window_title: "Untitled - Notepad"
  expected_text: "Hello, OSWorld!"
```

```yaml
# tasks/file_explorer_mkdir.yaml
instruction: "Open File Explorer, navigate to D:\\, create a folder named 'Reports'."
vm:
  snapshot: clean-baseline
task_config:
  expected_path: "D:\\Reports"
```

Run them all in one go:

```powershell
uv run osworld-bench `
  --suite tasks/ `
  --output runs/2026-05-12 `
  --evaluator stub
```

Per-task JSON trajectories + a `summary.json` land in `--output`.
Switching to `--evaluator vlm` will be available once
`agent/evaluator/vlm_evaluator.py` is filled in.

---

## 10. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `Hyper-V VM control requires a Windows host` | You're running on Linux/macOS. The benchmark CLI must run on the Windows host. |
| `VM 'UseIt-Dev-VM' not found` | Typo or wrong host. `Get-VM \| Select-Object Name` to list. Edit `BENCH_VM_NAME`. |
| `snapshot 'clean-baseline' not found. Available: [...]` | The preflight told you the actual names. Update `BENCH_VM_SNAPSHOT` accordingly. |
| `Could not obtain IPv4 for VM ... after N retries` | Hyper-V Integration Services not running / VM stuck on lock screen. Make sure the VM auto-logs-in to the desktop session (where `UseItLocalEngine` runs). |
| `Local Engine at http://x.y.z.w:8324/health did not become healthy within 90s` | `UseItLocalEngine` Scheduled Task is not running (session 0 vs interactive). Run `engineering_agent\local_engine\scripts\check_vm_task.ps1` to diagnose. |
| `Connection refused` from the agent → VM | Windows Firewall inside the VM blocks 8324. Add an inbound rule for that port. |
| Frontend `Cannot find module 'electron'` | `cd engineering_agent\frontend && pnpm install` again (and confirm Node ≥ 20). |
| `BenchmarkPlanner` constructs but the first task errors immediately with `anthropic.NotFoundError` | Wrong / expired API key in `.env`. `osworld-bench --show-env` to inspect what got picked up. |
| `preflight` shows `WARN .env discovery: no .env file found` | You probably ran `osworld-bench` from a different directory. The .env must live at the repo root (or set `BENCH_*` in the OS env directly). |
| Long-running tasks freeze halfway | Increase `BENCH_MAX_STEPS` in `.env` (default 30) or pass `--max-steps`. |
| You want to swap models mid-debug | The Electron UI's ModelSelector pulls `/models` from the agent live — you can flip vendors without restarting anything. |
| You need a different Local Engine port | Set `BENCH_VM_ENGINE_PORT` + open that port inside the VM firewall. Update the Scheduled Task command line accordingly. |

### Logs you can grep through

| What | Where |
|---|---|
| Agent FastAPI stdout | the terminal running `uvicorn agent.api:app` |
| Electron main-process logs | `%APPDATA%\osworld-bench-win\logs\local_engine.log` |
| Per-task trajectory (steps + reasoning + actions + screenshots) | `runs/<output>/<case_id>.json` |
| Suite summary | `runs/<output>/summary.json` |
| Screenshots | `runs/<output>/screenshots/<case_id>/screenshot_*.png` |

### Re-running cleanly

To wipe state between runs without rebuilding:

```powershell
# Force-revert VM
Restore-VMCheckpoint -VMName "UseIt-Dev-VM" -Name "clean-baseline" -Confirm:$false

# Delete old trajectories
Remove-Item runs -Recurse -Force
```

---

## 11. Plug in a real VLM evaluator

The default `StubEvaluator` always returns *inconclusive*. To wire in
the user's VLM judging logic:

1. Edit [`agent/evaluator/vlm_evaluator.py`](../agent/evaluator/vlm_evaluator.py).
2. Implement `evaluate(self, *, task_instruction, trajectory,
   final_screenshot_path, task_config=None) -> EvaluationResult`.
3. Either set `--evaluator vlm` on the CLI or pass `evaluator=YourCls()`
   to `BenchmarkAgent(...)`.

`trajectory.steps[i].screenshot_path` is on disk; `task_config` is the
arbitrary dict from your task YAML, useful for threading rubrics /
golden answers.

---

## 12. Next steps

- Connect a real `VLMEvaluator` (see §11) — the moment that lands, the
  CLI `--evaluator vlm` and the UI's verdict line ("Evaluation: PASS /
  FAIL / inconclusive") become meaningful.
- Build a task suite covering OSWorld-style scenarios that matter to
  your evaluation. The schema is intentionally loose so you can iterate.
- (Optional) Refactor `gui_v3/agent.py` to drop the non-BENCHMARK code
  paths once you've confirmed they're truly unused at runtime
  (see [PROGRESS.md §7 "Known risks"](../PROGRESS.md#7-已知风险--后续待优化)).
- Open a PR with any tweaks you needed to make this guide work for
  your setup — the friction usually concentrates in §4 (VM creation)
  and §5 (deployment), and those steps benefit a lot from real-host
  diff PRs.
