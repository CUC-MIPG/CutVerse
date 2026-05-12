# tasks/

Drop YAML or JSON task files in this directory. Each file represents a
single benchmark case.

## Minimal task

```yaml
instruction: "Open Notepad and type 'Hello'."
```

That's enough if you pass `--vm-name` (or `--computer-url`) on the CLI.

## Full task

```yaml
instruction: "Open Notepad and type 'Hello, OSWorld!'."

vm:
  name: UseIt-Dev-VM             # required to enable VM control
  snapshot: clean-baseline       # restored before this task runs
  local_engine_port: 8324
  wait_for_local_engine_seconds: 90
  auto_start: true

task_config:
  # Anything here is forwarded to the evaluator. Use it to thread
  # rubrics / expected values / golden answers into your VLM judge.
  expected_window_title: "Untitled - Notepad"
  expected_text: "Hello, OSWorld!"
```

## How CLI flags compose with `vm:` blocks

| Source | Field | Result |
|---|---|---|
| `--vm-name foo` | overrides per-task `vm.name` | `vm.name = foo` |
| `--vm-snapshot bar` | overrides per-task `vm.snapshot` (only when `--vm-name` is set) | `vm.snapshot = bar` |
| Per-task `vm.{port, wait, auto_start}` | falls back to CLI defaults | merged |

If neither the CLI nor the task file defines a VM, the runner uses
`--computer-url` verbatim (no Hyper-V control).

## Run a suite

```bash
python scripts/run_benchmark.py \
    --model "claude-4.6-opus[benchmark]" \
    --api-key "$ANTHROPIC_API_KEY" \
    --suite tasks/ \
    --output runs/2026-05-12
```

Per-task JSON trajectories + a `summary.json` land in `--output`.

## VM snapshots

Use the Electron `BenchmarkRunner` UI ("VM" panel, "Create snapshot")
or PowerShell directly:

```powershell
Checkpoint-VM -Name "UseIt-Dev-VM" -SnapshotName "clean-baseline"
```

A common workflow:

1. Boot the VM, log in, place fixtures (test files, etc.) on the
   desktop.
2. Wait for `local_engine.exe` (Scheduled Task `UseItLocalEngine`) to be
   running.
3. `Checkpoint-VM` to create `clean-baseline`.
4. Reference that snapshot in your task YAMLs.
