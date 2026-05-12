# osworld-bench-win

> Windows-VM OSWorld-style benchmark harness. Drives 6 multimodal model
> planners (Claude 4.6 Opus, Qwen3-VL, UITars 1.5, EvoCUA, GPT-5.3 Codex,
> Gemini 3 Flash) inside a Hyper-V Windows VM via the in-VM Local Engine
> HTTP API. Designed for human-eye prompt debugging plus headless batch
> evaluation.

This repository is a **focused fork** of an older multi-product codebase.

| Doc | When to read it |
|---|---|
| [`docs/P6_QUICKSTART.md`](./docs/P6_QUICKSTART.md) | **First-time setup** on a Windows host — install, VM prep, smoke test, troubleshooting |
| [`PROGRESS.md`](./PROGRESS.md) | Per-phase change log (P1→P6) |
| [`tasks/README.md`](./tasks/README.md) | Task YAML / JSON schema for `--suite` runs |
| [`.env.example`](./.env.example) | Every supported environment variable in one place |
| [`osworld_benchmark_精简方案.md`](./osworld_benchmark_精简方案.md) | Original Chinese refactor plan (historical) |

## Top-level layout

```
.
├── agent/                              ★ NEW (P2 + P5): Python API + FastAPI
│   ├── api.py                          BenchmarkAgent + FastAPI `app`
│   ├── loop.py                         OSWorld-style perception → reason → act loop
│   ├── local_engine_client.py          HTTP client for in-VM Local Engine
│   ├── vm_manager.py                   ★ NEW (P5): PowerShell-driven Hyper-V control
│   └── evaluator/                      BaseEvaluator + StubEvaluator + VLMEvaluator
│
├── AI_Run/                             Trimmed legacy agent framework
│   └── useit_ai_run/node_handler/functional_nodes/computer_use/gui_v3/
│       └── benchmark/                  ★ 6 mm_agents + BenchmarkPlanner dispatcher
│
├── engineering_agent/
│   ├── local_engine/                   Runs INSIDE the Windows VM; exposes
│   │   ├── api/v1/computer.py          `/api/v1/computer/{step, screen, screenshot}`
│   │   └── controllers/computer_use/win_executor/   Windows automation backend
│   ├── frontend/                       Electron + React (BenchmarkRunner)
│   │   └── src/features/benchmark/     ModelSelector + TaskInput + VmControl + TrajectoryView
│   └── scripts/                        `.bat` launchers (Windows host)
│
├── tasks/                              ★ NEW (P5): YAML/JSON task suite + schema docs
├── scripts/run_benchmark.py            CLI: single task / suite runner
├── pyproject.toml                      uv-friendly deps
├── PROGRESS.md                         Per-phase change log
└── osworld_benchmark_精简方案.md       Detailed Chinese plan
```

## Architecture

```
┌── HOST (Windows; Hyper-V required for VM control) ─────────────────────┐
│                                                                       │
│  Electron Frontend (BenchmarkRunner)                                  │
│   ├─ Model + Task + VmControl panel                                   │
│   ├─ ScreenViewer (VNC into the VM)                                   │
│   └─► HTTP ──► Agent FastAPI (localhost:8326)                         │
│                  ├─ BenchmarkPlanner ──► (mm_agent) ──► LLM API       │
│                  ├─ VMManager (PowerShell: revert/start/wait)         │
│                  └─ LocalEngineClient ──► http://<vm-ip>:8324         │
└───────────────────────────────────────────────────────────────────────┘
                                       │ (Hyper-V API + VNC)
                                       ▼
┌── Windows VM (e.g. UseIt-Dev-VM) ──────────────────────────────────────┐
│  local_engine.exe (port 8324, Scheduled Task UseItLocalEngine)        │
│   └─ controllers/computer_use/win_executor/                           │
│      └─ pynput / win32api / mss for mouse / keyboard / screenshot     │
└───────────────────────────────────────────────────────────────────────┘
```

## Configuration

All settings live in `.env` at the repo root — copy
[`.env.example`](./.env.example) and edit. The values are loaded
automatically by every entry (`import agent`, CLI, FastAPI). CLI flags
override the env.

```bash
cp .env.example .env
# Edit ANTHROPIC_API_KEY (or whichever vendor), BENCH_VM_NAME, BENCH_VM_SNAPSHOT
```

Quick env diagnostics:

```bash
uv run osworld-bench --show-env          # print resolved Settings (redacted)
uv run osworld-bench-check               # preflight: deps + .env + Hyper-V + VM + snapshot
uv run osworld-bench-check --probe-health   # also boot the VM and probe /health
```

## Quick start (Python API)

```python
import asyncio
from agent import BenchmarkAgent, VMSpec

# A. Drive an already-running VM at a known IP
agent = BenchmarkAgent(
    model="claude-4.6-opus[benchmark]",
    api_key="sk-ant-...",
    base_url="https://api.anthropic.com",
    computer_url="http://192.168.1.50:8324",
    max_steps=30,
)

# B. Or revert a Hyper-V snapshot + start the VM + wait for health first
agent = BenchmarkAgent(
    model="claude-4.6-opus[benchmark]",
    api_key="sk-ant-...",
    vm_spec=VMSpec(
        name="UseIt-Dev-VM",
        snapshot="clean-baseline",
        wait_for_local_engine_seconds=90,
    ),
    max_steps=30,
)

trajectory = asyncio.run(agent.run_task("Open Notepad and type 'Hello'"))
print(trajectory.halted_reason, trajectory.evaluation)
```

## Quick start (CLI)

```bash
# Inline task against an already-running VM
python scripts/run_benchmark.py \
    --model gpt-5.2 \
    --api-key "$OPENAI_API_KEY" \
    --task "Open Excel and create a new spreadsheet titled Q1" \
    --computer-url "http://192.168.1.50:8324" \
    --max-steps 30

# Inline task with automatic Hyper-V snapshot revert
python scripts/run_benchmark.py \
    --model "claude-4.6-opus[benchmark]" \
    --api-key "$ANTHROPIC_API_KEY" \
    --task "Open Notepad and type Hello" \
    --vm-name UseIt-Dev-VM \
    --vm-snapshot clean-baseline

# Suite of YAML/JSON tasks (one file per case)
python scripts/run_benchmark.py \
    --model claude-sonnet-4-5-20250929 \
    --api-key "$ANTHROPIC_API_KEY" \
    --suite tasks/ \
    --output runs/2026-05-12
```

Task file schema (see [`tasks/README.md`](./tasks/README.md) for the full
spec; only `instruction` is required):

```yaml
instruction: "Open Notepad and type 'Hello, OSWorld!'"
vm:
  name: UseIt-Dev-VM              # Hyper-V VM name on the host
  snapshot: clean-baseline        # restored before each run (optional)
  local_engine_port: 8324
  wait_for_local_engine_seconds: 90
  auto_start: true
task_config:
  # Anything here is forwarded as-is to the evaluator.
  expected_window_title: "Untitled - Notepad"
```

## Quick start (FastAPI for the frontend)

```bash
uv run uvicorn agent.api:app --host 127.0.0.1 --port 8326
```

Endpoints:

| Method | Path                       | Purpose                                                 |
|--------|----------------------------|---------------------------------------------------------|
| GET    | `/health`                  | liveness check                                          |
| GET    | `/models`                  | list benchmark model profiles                           |
| POST   | `/predict_step`            | one screenshot → action(s); OSWorld-style              |
| POST   | `/run_task`                | SSE stream of a full task run (accepts optional `vm`)   |
| GET    | `/vm/{name}/state`         | VM state + IP (Windows host only)                       |
| GET    | `/vm/{name}/snapshots`     | list Hyper-V checkpoints                                |
| POST   | `/vm/{name}/restore`       | `{ snapshot }` — revert checkpoint                      |
| POST   | `/vm/{name}/prepare`       | revert → start → wait → returns `{ computer_url }`      |

The `/vm/...` endpoints rely on PowerShell + Hyper-V cmdlets and will
fail with `400` on non-Windows hosts (`VMManagerUnsupportedHostError`).

## Install

```bash
# Recommended: uv
uv sync                          # core deps only
uv sync --extra anthropic        # + Anthropic SDK (Claude)
uv sync --extra all              # + every supported vendor SDK
uv sync --extra local-engine     # extra Windows-only deps (used inside the VM)

# Plain pip
pip install -e .
pip install -e ".[anthropic,qwen3vl,gemini,uitars,openai]"
```

Per-vendor extras:

| Extra            | Pulls                                |
|------------------|--------------------------------------|
| `anthropic`      | `anthropic`                          |
| `openai`         | `openai`                             |
| `qwen3vl`        | `dashscope`, `openai`                |
| `gemini`         | `google-genai`, `openai`             |
| `uitars`         | `openai`, `volcengine-python-sdk`    |
| `evocua`         | `openai`                             |
| `all`            | every vendor SDK above               |
| `local-engine`   | `pynput`, `pyautogui`, `pywin32` …   |
| `langchain`      | optional langchain adapters          |
| `dev`            | `pytest`, `ruff`                     |

## Hyper-V snapshot workflow (P5)

1. Boot the target VM, log in, install fixtures (test files, etc.).
2. Make sure `local_engine.exe` (Scheduled Task `UseItLocalEngine`) is
   running and `GET http://<vm-ip>:8324/health` answers from the host.
3. Save a baseline:
   ```powershell
   Checkpoint-VM -Name "UseIt-Dev-VM" -SnapshotName "clean-baseline"
   ```
4. From CLI / Python / UI, pass `vm.snapshot: clean-baseline` and the
   harness will revert + start + wait for health before each task.

The Electron BenchmarkRunner has a "Restore Hyper-V snapshot before run"
panel that wires the same flow through `electron.listVmSnapshots` +
`POST /run_task { vm: {...} }`. `vm_preparing` SSE events render as a
status line so you can see the revert progress in real time.

## Evaluator

The benchmark **evaluator is intentionally pluggable**. The default
`StubEvaluator` returns `success=None` (inconclusive). When the upstream
team's VLM judge is ready, drop it into
[`agent/evaluator/vlm_evaluator.py`](./agent/evaluator/vlm_evaluator.py)
or pass any `BaseEvaluator` instance via
`BenchmarkAgent(evaluator=...)` / `--evaluator vlm` on the CLI.

## Status

- **P1 ✅** purge unused modules (~300k LOC removed)
- **P2 ✅** `agent/{api, loop, local_engine_client, evaluator}` entry; planner imports decoupled from langchain / per-vendor SDKs
- **P3 ✅** `local_engine` wiring cleanup (only `computer` + `system` routes left)
- **P4 ✅** Electron BenchmarkRunner page; `electron/main.ts` halved (2922 → 1692 lines); TypeScript fully green
- **P5 ✅** Hyper-V snapshot integration — `agent.vm_manager` + 4 new FastAPI `/vm/...` routes + 5 `--vm-*` CLI flags + Electron VmControl panel
- **P6 ⏳** end-to-end verification on a real Windows + Hyper-V host

See [`PROGRESS.md`](./PROGRESS.md) for per-phase change logs.
