# OSWorld Bench Win

Windows OSWorld-style benchmark harness for driving a real desktop through
the Local Engine computer-use API. The current runnable source is this
`osworld-bench-win` directory.

## What Runs Where

| Component | Default URL / port | Runs on | Purpose |
| --- | --- | --- | --- |
| Agent FastAPI | `http://127.0.0.1:8326` | host PC | `/models`, `/run_task`, planning loop, model calls |
| Local Engine | `http://<vm-ip>:8324` or `http://127.0.0.1:8324` | VM or host PC | screen, screenshot, mouse, keyboard, clipboard actions |
| Electron UI | Vite `3000` | host PC | BenchmarkRunner UI and VNC viewer |
| VNC proxy | `ws://127.0.0.1:16080` | host PC | noVNC WebSocket bridge to the VM |

Model API Base URL is not the Agent URL. Configure model endpoints in the UI
`Base URL` field or in `.env`; the UI itself talks to the Agent FastAPI.

## Install

```powershell
git clone -b osworld-bench-win https://github.com/CUC-MIPG/CutVerse.git
cd CutVerse

uv sync --extra all
cd engineering_agent\frontend
pnpm install
cd ..\..
```

Create local configuration:

```powershell
copy .env.example .env
notepad .env
```

Do not commit `.env`. Put real API keys in `.env` or enter them in the UI.

## Start the UI and Agent

```powershell
engineering_agent\scripts\start_all.bat
```

This starts:

- `uvicorn agent.api:app` on `AGENT_HOST:AGENT_PORT`
- Electron BenchmarkRunner frontend

Default `AGENT_PORT` is `8326`. If another project already uses that port:

```powershell
set AGENT_PORT=18326
set VITE_AGENT_URL=http://127.0.0.1:18326
engineering_agent\scripts\start_all.bat
```

## VM Mode

Use this when actions should run inside a Hyper-V Windows VM.

1. Start the VM, for example `UseIt-Dev-VM-14`.
2. Ensure the in-VM scheduled task `UseItLocalEngine` is running.
3. Confirm Local Engine health from the host:

```powershell
uv run osworld-bench-test-vm --vm-name UseIt-Dev-VM-14
```

The smoke test checks Hyper-V access, VM IP discovery, `GET /screen`,
`POST /screenshot`, and `POST /step`.

If you rebuilt Local Engine, deploy the new executable to the VM and restart
only the scheduled task; a full VM reboot is not required.

## Host-PC Local Engine Mode

Use this when you want actions to execute on the host PC instead of in a VM.

Terminal A:

```powershell
engineering_agent\scripts\start_local_engine.bat
```

Terminal B:

```powershell
set LOCAL_ENGINE_URL=http://127.0.0.1:8324
engineering_agent\scripts\start_all.bat
```

In the UI, leave VM restore disabled and set Computer / Local Engine URL to
`http://127.0.0.1:8324`.

## Model Configuration

The UI `API key (optional)` field has priority over environment variables.
If it is empty, the agent falls back to vendor-specific env vars such as:

- `KIMI_API_KEY`
- `ANTHROPIC_API_KEY`
- `OPENAI_API_KEY`
- `GOOGLE_API_KEY` / `GEMINI_API_KEY`
- `DASHSCOPE_API_KEY`
- `DOUBAO_API_KEY`

For Kimi, set:

```powershell
set KIMI_API_KEY=...
set KIMI_BASE_URL=https://api.moonshot.cn/v1
```

or enter both in the UI model panel. `kimi-k2*` profiles use `temperature=1`
as required by the current Kimi API behavior.

For OpenAI-compatible vLLM servers, use the UI `Base URL`, for example:

```text
http://172.17.34.44:9889/v1
```

and set the model name to the deployed model alias.

## Common Commands

```powershell
# list model profiles served by the Agent
irm http://127.0.0.1:8326/models

# run a CLI task against configured VM or LOCAL_ENGINE_URL
uv run osworld-bench --task "Open Notepad and type Hello" --max-steps 10

# check env, deps, Hyper-V, VM and snapshot
uv run osworld-bench-check

# VM smoke test
uv run osworld-bench-test-vm --vm-name UseIt-Dev-VM-14
```

## Important Paths

| Path | Purpose |
| --- | --- |
| `agent/` | FastAPI, benchmark loop, config, Hyper-V VM manager |
| `AI_Run/.../gui_v3/benchmark/` | model planners and model profiles |
| `engineering_agent/local_engine/` | Local Engine server and computer-use controller |
| `engineering_agent/frontend/` | Electron + React BenchmarkRunner UI |
| `engineering_agent/scripts/` | Windows launch/build scripts |
| `docs/P6_QUICKSTART.md` | detailed Windows + Hyper-V quick start |
| `REVIEWLOG.md` | chronological fix and verification notes |

## Repository Hygiene

Commit source, docs, config templates, and scripts. Do not commit:

- `.env` or real API keys
- `.venv`, `.uv-cache`, `node_modules`
- `runs`, logs, screenshots, debug captures
- built executables, frontend `dist`, Local Engine `.dist`, VM service bundles
