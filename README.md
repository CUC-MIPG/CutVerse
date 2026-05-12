# osworld-bench-win

Windows-VM OSWorld-style benchmark harness. Drives 6 multimodal model
planners (Claude 4.6 Opus, Qwen3-VL, UITars 1.5, EvoCUA, GPT-5.3
Codex, Gemini 3 Flash) inside a Hyper-V Windows VM via the in-VM
Local Engine HTTP API. Designed for human-eye prompt debugging plus
headless batch evaluation.

## Where to go

| You are… | Go to |
|---|---|
| Setting this up for the first time | [`docs/P6_QUICKSTART.md`](./docs/P6_QUICKSTART.md) |
| Writing a new benchmark task | [`tasks/README.md`](./tasks/README.md) |
| Configuring env / API keys | [`.env.example`](./.env.example) |
| Tracking change history | [`PROGRESS.md`](./PROGRESS.md) |
| **An AI agent editing this repo** | [`docs/ai/ARCHITECTURE.md`](./docs/ai/ARCHITECTURE.md) → [`CODE_MAP.md`](./docs/ai/CODE_MAP.md) → [`VM_PIPELINE.md`](./docs/ai/VM_PIPELINE.md) |
| Curious about the original refactor plan | [`osworld_benchmark_精简方案.md`](./osworld_benchmark_精简方案.md) |

## TL;DR

```powershell
# 1. install
git clone https://github.com/XiangwuGUO/cut_verse_codebase.git osworld-bench-win
cd osworld-bench-win
uv sync --extra anthropic     # or --extra all

# 2. configure
copy .env.example .env        # edit ANTHROPIC_API_KEY + BENCH_VM_NAME + BENCH_VM_SNAPSHOT

# 3. verify
uv run osworld-bench-check        # preflight: deps + .env + Hyper-V + VM + snapshot
uv run osworld-bench-test-vm      # full pipeline smoke test (boot, /health, /screenshot, /step)

# 4. run
uv run osworld-bench --task "Open Notepad and type 'Hi'"
```

UI:

```powershell
engineering_agent\scripts\start_all.bat   # agent FastAPI + Electron BenchmarkRunner
```

## Public API surface

```python
from agent import BenchmarkAgent, VMSpec

agent = BenchmarkAgent(
    model="claude-4.6-opus[benchmark]",
    vm_spec=VMSpec(name="UseIt-Dev-VM", snapshot="clean-baseline"),
)
trajectory = await agent.run_task("Open Notepad and type Hello")
```

Console entry points (`pyproject.toml [project.scripts]`):

| Command | Purpose |
|---|---|
| `osworld-bench`         | Run a single task or YAML suite |
| `osworld-bench-check`   | Preflight — env / Hyper-V / VM / snapshot |
| `osworld-bench-test-vm` | Full VM-setup smoke test (stage-by-stage) |

FastAPI endpoints (started by `uvicorn agent.api:app`):

```
GET  /health · /models
POST /predict_step · /run_task   (run_task is SSE)
GET  /vm/{name}/state · /vm/{name}/snapshots
POST /vm/{name}/restore · /vm/{name}/prepare
```

## Status

```
P1 ✅  Purge unused modules (~300k LOC removed)
P2 ✅  agent/{api, loop, local_engine_client, evaluator}
P3 ✅  local_engine wiring cleanup
P4 ✅  Electron BenchmarkRunner + main.ts halved
P5 ✅  Hyper-V snapshot integration (vm_manager + CLI/API/UI)
P6 ⏳  End-to-end verification on a real Windows + Hyper-V host
       (preflight + smoke test ready; see docs/P6_QUICKSTART.md)
```
