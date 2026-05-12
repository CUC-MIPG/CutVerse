# osworld-bench-win

> Windows-VM OSWorld-style benchmark harness. Drives 6 multimodal model
> planners (Claude 4.6 Opus, Qwen3-VL, UITars 1.5, EvoCUA, GPT-5.3 Codex,
> Gemini 3 Flash) inside a Hyper-V Windows VM via the in-VM Local Engine
> HTTP API. Designed for human-eye prompt debugging plus headless batch
> evaluation.

This repository is a **focused fork** of an older multi-product codebase. See
[`osworld_benchmark_精简方案.md`](./osworld_benchmark_精简方案.md) for the full
删减方案 (Chinese plan document) describing what was kept and why.

## Top-level layout

```
.
├── agent/                          NEW: Python entry + FastAPI server
│   ├── api.py                      BenchmarkAgent + FastAPI `app`
│   ├── loop.py                     OSWorld-style perception → reason → act loop
│   ├── local_engine_client.py      HTTP client for in-VM Local Engine
│   └── evaluator/                  BaseEvaluator + StubEvaluator + VLMEvaluator (placeholder)
│
├── AI_Run/                         Trimmed legacy agent framework
│   └── useit_ai_run/node_handler/functional_nodes/computer_use/gui_v3/
│       └── benchmark/              ★ 6 mm_agents + BenchmarkPlanner dispatcher
│
├── engineering_agent/
│   ├── local_engine/               Runs INSIDE the Windows VM; exposes
│   │   ├── api/v1/computer.py      `/api/v1/computer/{step, screen, screenshot}`
│   │   └── controllers/computer_use/win_executor/   Windows automation backend
│   ├── frontend/                   Electron + React; trimmed to VM + chat UI
│   └── scripts/                    `.bat` launchers
│
├── scripts/run_benchmark.py        CLI for single-task / suite runs
├── pyproject.toml                  uv-friendly deps
└── osworld_benchmark_精简方案.md   Detailed Chinese plan
```

## Architecture

```
┌── HOST (Windows or any OS that can talk to the VM via Hyper-V/VNC) ──┐
│                                                                     │
│  Electron Frontend (BenchmarkRunner)                                │
│   └─► HTTP ──► Agent FastAPI (localhost:8326)                       │
│                  ├─ BenchmarkPlanner ──► (mm_agent) ──► LLM API     │
│                  └─ LocalEngineClient ──► VM:8324                   │
└─────────────────────────────────────────────────────────────────────┘
                                       │
                                       ▼
┌── Windows VM (UseIt-Dev-VM) ─────────────────────────────────────────┐
│  local_engine.exe (port 8324, Scheduled Task UseItLocalEngine)      │
│   └─ controllers/computer_use/win_executor/                         │
│      └─ pynput / win32api / mss for mouse / keyboard / screenshot   │
└─────────────────────────────────────────────────────────────────────┘
```

## Quick start (Python API)

```python
import asyncio
from agent import BenchmarkAgent

agent = BenchmarkAgent(
    model="claude-sonnet-4-5-20250929",
    api_key="sk-ant-...",
    base_url="https://api.anthropic.com",
    computer_url="http://<vm-ip>:8324",
    max_steps=30,
)
trajectory = asyncio.run(agent.run_task("Open Notepad and type Hello"))
print(trajectory.halted_reason, trajectory.evaluation)
```

## Quick start (CLI)

```bash
# Inline task
python scripts/run_benchmark.py \
    --model gpt-5.2 \
    --api-key "$OPENAI_API_KEY" \
    --task "Open Excel and create a new spreadsheet titled Q1" \
    --computer-url "http://192.168.1.50:8324" \
    --max-steps 30

# Suite of YAML/JSON tasks
python scripts/run_benchmark.py \
    --model claude-sonnet-4-5-20250929 \
    --api-key "$ANTHROPIC_API_KEY" \
    --suite tasks/ \
    --output runs/2026-05-12
```

Task suite file (`tasks/example.yaml`):

```yaml
instruction: "Open File Explorer and create a folder named 'Reports' under D:\\"
# Optional fields, all forwarded to the evaluator:
vm_snapshot: "fresh"        # NOTE: snapshot restore not yet wired (TODO P5)
initial_files: []
task_config:
  expected_path: "D:\\Reports"
```

## Quick start (FastAPI for the frontend)

```bash
uv run uvicorn agent.api:app --host 127.0.0.1 --port 8326
```

Endpoints:

| Method | Path                | Purpose                                        |
|--------|---------------------|------------------------------------------------|
| GET    | `/health`           | liveness check                                 |
| GET    | `/models`           | list benchmark model profiles                  |
| POST   | `/predict_step`     | one screenshot → action(s); OSWorld-style    |
| POST   | `/run_task`         | SSE stream of a full task run                  |

## Install

```bash
# Recommended: uv
uv sync                      # core deps only
uv sync --extra anthropic    # + Anthropic SDK (Claude)
uv sync --extra all          # + every supported vendor SDK
uv sync --extra local-engine # extra Windows-only deps (in the VM)

# Plain pip
pip install -e .
pip install -e ".[anthropic,qwen3vl,gemini,uitars,openai]"
```

## Evaluator

The benchmark **evaluator is intentionally pluggable**. The default
`StubEvaluator` returns `success=None` (inconclusive). When the upstream
team's VLM judge is ready, drop it into `agent/evaluator/vlm_evaluator.py`
or pass any `BaseEvaluator` instance to `BenchmarkAgent(evaluator=...)`.

## Status

- **P1 ✅** purge unused modules (~300k LOC removed)
- **P2 ✅** add `agent/{api,loop,local_engine_client,evaluator}` entry; planner imports decoupled from langchain / per-vendor SDKs
- P3 — local_engine wiring cleanup (in progress)
- P4 — frontend BenchmarkRunner page
- P5 — Hyper-V snapshot integration in `run_benchmark.py`
- P6 — end-to-end verification
