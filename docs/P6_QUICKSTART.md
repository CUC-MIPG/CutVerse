# QuickStart

Run a benchmark task end-to-end on a Windows + Hyper-V host. ~30 min
if Hyper-V + a Windows ISO are ready, ~2 hours from scratch.

> Deep architectural details live under [`docs/ai/`](./ai/). This page
> only covers what you do on a fresh box.

## Prereqs

- Windows 10/11 **Pro / Enterprise** (Home has no Hyper-V), Hyper-V on, run prompts as **Administrator**
- Python ≥ 3.11, `uv` (or pip + venv)
- Node ≥ 20, `pnpm` ≥ 9
- ≥ 80 GB free, one model API key (Claude is the easiest first run)

## 1. Install

```powershell
git clone https://github.com/XiangwuGUO/cut_verse_codebase.git osworld-bench-win
cd osworld-bench-win
uv sync --extra anthropic        # or --extra all
cd engineering_agent\frontend && pnpm install && cd ..\..
```

## 2. Configure

```powershell
copy .env.example .env
notepad .env
```

Fill in `ANTHROPIC_API_KEY` (or whichever vendor), `BENCH_MODEL`,
`BENCH_VM_NAME`, `BENCH_VM_SNAPSHOT`. Everything else has defaults.

## 3. Preflight

```powershell
uv run osworld-bench-check
```

Green `OK` row by row means env, deps, Hyper-V, VM, and snapshot are
all wired. Each `FAIL` line tells you the fix (e.g. *"snapshot 'X' not
found. Available: [...]"*).

## 4. Get a VM ready

You need a Hyper-V VM whose name matches `BENCH_VM_NAME`, with
`local_engine.exe` running inside as a Scheduled Task on port 8324 (in
the interactive session).

- **From scratch**: launch the UI (`start_all.bat`), click *Install VM*
  in the BenchmarkRunner screen-viewer, point it at a Windows ISO,
  let the wizard run.
- **Bring your own VM**: skip the wizard. Make sure the in-VM service
  is installed — easiest is to click *Deploy services* in the UI;
  alternative is to build `local_engine.exe` (`uv run python
  engineering_agent/local_engine/build_scripts/build_nuitka.py
  --use-pyinstaller`) and register the Scheduled Task by hand.
- **Save a baseline snapshot** once the VM is running and `/health`
  responds:
  ```powershell
  Checkpoint-VM -Name $env:BENCH_VM_NAME -SnapshotName "clean-baseline"
  ```

## 5. Smoke test the VM

```powershell
uv run osworld-bench-test-vm
```

Walks the full chain (Hyper-V → revert → boot → IP → `/health` →
`/screen` → `/screenshot` → `/step`). A screenshot lands in
`runs/vm-smoke/` so you can sanity-check by eye.

## 6. Run a task

CLI:

```powershell
uv run osworld-bench `
  --task "Open Notepad and type 'Hello, OSWorld!'" `
  --output runs\demo
```

UI:

```powershell
engineering_agent\scripts\start_all.bat
```

In the BenchmarkRunner that opens:

1. ModelSelector picks up your `.env` defaults — leave api_key / base_url empty.
2. Toggle *Restore Hyper-V snapshot before run* (snapshot dropdown is auto-populated).
3. Type a task. Click **Start task**. Step cards stream in; VNC mirrors the VM.

## Troubleshooting

Most issues are now caught by `osworld-bench-check` and
`osworld-bench-test-vm` — read their `FAIL` messages first. The most
common surprises:

| Symptom | First thing to try |
|---|---|
| `Hyper-V VM control requires a Windows host` | You're running on Linux/macOS. Move to the Windows host. |
| `Local Engine /health did not become healthy within 90s` | Scheduled Task `UseItLocalEngine` not running interactively. `engineering_agent\local_engine\scripts\check_vm_task.ps1` diagnoses it. |
| `Could not obtain IPv4 for VM ...` | VM stuck on lock screen — make sure it auto-logs-in. |
| `Connection refused` from host → VM | Open inbound 8324 (and 5900 for VNC) in the VM firewall. |
| Frontend `Cannot find module 'electron'` | Re-run `pnpm install` and confirm Node ≥ 20. |

For deeper dives (which file does what, what the original codebase
looked like, full action schema, …) see
[`docs/ai/ARCHITECTURE.md`](./ai/ARCHITECTURE.md),
[`docs/ai/CODE_MAP.md`](./ai/CODE_MAP.md), and
[`docs/ai/VM_PIPELINE.md`](./ai/VM_PIPELINE.md).

## Plug in your VLM evaluator

The default evaluator returns *inconclusive*. Fill in
[`agent/evaluator/vlm_evaluator.py`](../agent/evaluator/vlm_evaluator.py)
(`evaluate(...)` only) and either `--evaluator vlm` on the CLI or pass
`evaluator=YourCls()` to `BenchmarkAgent(...)`. Every step's
`screenshot_path`, `reasoning`, and `actions` are in `Trajectory.steps`.
