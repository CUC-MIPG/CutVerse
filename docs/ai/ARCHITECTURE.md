# Architecture (AI-facing)

> Audience: an AI agent (or human dev) touching this repo for the first
> time. Optimised for **fast comprehension + accurate edits**. Read
> this before changing any file you didn't write.

## Layers

```
┌──────────────────────── HOST (Windows) ─────────────────────────┐
│                                                                 │
│  ╔══ Frontend (Electron + React, engineering_agent/frontend) ══╗ │
│  ║                                                             ║ │
│  ║  Renderer  (src/)                                           ║ │
│  ║   ▸ pages/BenchmarkRunnerPage  ─ wraps features/benchmark   ║ │
│  ║   ▸ features/benchmark/         ─ Runner + Model + Task +   ║ │
│  ║                                  Vm + Trajectory + api      ║ │
│  ║   ▸ features/workspace/screen-viewer/  ─ VNC + VM hooks     ║ │
│  ║                                                             ║ │
│  ║  Main process  (electron/main.ts, ~1700 lines)              ║ │
│  ║   ▸ ~47 IPC handlers: window / VM-CRUD / VM-install /       ║ │
│  ║      service-deploy / vm-share / computer-pool (read-only)  ║ │
│  ║   ▸ services/ — vmInstaller · serviceDeployer ·             ║ │
│  ║      vmShareManager · localEngineManager · vncProxy         ║ │
│  ║                                                             ║ │
│  ║  Preload bridge  (electron/preload.ts, ~150 lines)          ║ │
│  ║   ▸ Renders `window.electron.*`; typings in                 ║ │
│  ║      `types/electron.d.ts` (single source of truth).        ║ │
│  ╚═════════════════════════════════════════════════════════════╝ │
│                              │ HTTP (SSE)                        │
│                              ▼                                   │
│  ╔══ agent/ — Python entry (THE thing to import) ═══════════════╗ │
│  ║                                                             ║ │
│  ║  api.py            BenchmarkAgent + FastAPI app             ║ │
│  ║  loop.py           OSWorld-style perception→reason→act      ║ │
│  ║  local_engine_client.py  httpx client for VM:8324           ║ │
│  ║  vm_manager.py     PowerShell-driven Hyper-V control        ║ │
│  ║  config.py         Settings.from_env() + .env loader        ║ │
│  ║  evaluator/        BaseEvaluator + Stub + VLM placeholder   ║ │
│  ╚═════════════════════════════════════════════════════════════╝ │
│                              │                                   │
│                              ▼ (re-uses gui_v3 benchmark assets) │
│  ╔══ AI_Run/useit_ai_run/ — legacy framework, only what's left ═╗ │
│  ║   node_handler/functional_nodes/computer_use/gui_v3/        ║ │
│  ║     ├ benchmark/      ★ 6 mm_agents + BenchmarkPlanner      ║ │
│  ║     ├ models.py       ActionType / DeviceAction / Coord     ║ │
│  ║     ├ agent.py        GUIAgent (only BENCHMARK path active) ║ │
│  ║     └ prompts/ utils/                                       ║ │
│  ║   llm_utils/         5 adapters (openai/claude/gemini/vllm) ║ │
│  ║   utils/             logger / image / env / api / run_log   ║ │
│  ╚═════════════════════════════════════════════════════════════╝ │
│                              │ HTTP                              │
│                              ▼                                   │
│              ╔═══════════════════════════════╗                  │
│              ║  Hyper-V VM (Windows guest)   ║                  │
│              ║  local_engine.exe :8324       ║                  │
│              ║   ▸ /api/v1/computer/step     ║                  │
│              ║   ▸ /api/v1/computer/screen   ║                  │
│              ║   ▸ /api/v1/computer/screenshot║                 │
│              ║   ▸ win_executor: pynput +    ║                  │
│              ║     win32api + mss            ║                  │
│              ╚═══════════════════════════════╝                  │
└─────────────────────────────────────────────────────────────────┘
```

## Call sequence (a single benchmark task)

```
User clicks "Start task" in BenchmarkRunner
  └► POST /run_task  (frontend → agent FastAPI)
       └► BenchmarkAgent.run_task_streaming
            ├► (if vm_spec) VMManager.prepare(spec)
            │     ├► Restore-VMCheckpoint  (PowerShell)
            │     ├► Start-VM              (PowerShell)
            │     ├► poll Get-VMNetworkAdapter for IPv4
            │     └► poll http://<vm>:8324/health
            ├── LocalEngineClient(base_url=<resolved>)
            └── benchmark_loop(planner, computer, evaluator):
                  for step in 0..max_steps:
                    screen = computer.screen_size()
                    set_screen_resolution(*screen)       # gui_v3.models
                    png  = computer.screenshot()          # → file path
                    out  = planner.plan(png, instruction, history_md)
                                 │ BenchmarkPlanner routes to mm_agent
                                 │ per profile.agent_type (uitars15 /
                                 │ qwen3vl / claude46opus / evocua /
                                 │ gpt53codex / gemini3flash)
                                 ▼
                    actions  = out.to_device_actions()
                    if out.is_milestone_completed: break
                    computer.execute([_device_action_to_cua_dict(a)
                                      for a in actions])
                  evaluator.evaluate(trajectory)          # currently Stub
                  return Trajectory
```

## Key contracts

### Frontend ↔ Agent

| Endpoint | Direction | Wire format |
|---|---|---|
| `GET  /health` | renderer → agent | `{status, service}` |
| `GET  /models` | renderer → agent | `{profiles: {<key>: {name, model_id, agent_type, prompt_family, coordinate_system, max_tokens}}}` |
| `POST /predict_step` | renderer → agent | `RunTaskRequest`–shaped without `vm` |
| `POST /run_task` | renderer → agent (SSE) | events: `task_start` · `vm_preparing` · `step_perception` · `step_plan` · `step_executed` · `task_end` · `trajectory` · `error` |
| `GET  /vm/{name}/state` | renderer → agent | `{state, ip}` |
| `GET  /vm/{name}/snapshots` | renderer → agent | `{snapshots: [{name, creation_time, ...}]}` |
| `POST /vm/{name}/restore` | renderer → agent | `{snapshot}` |
| `POST /vm/{name}/prepare` | renderer → agent | returns `{computer_url}` |

### Agent ↔ Local Engine (inside VM)

| Endpoint | Body | Returns |
|---|---|---|
| `GET  /api/v1/computer/screen` | — | `{success, data: {width, height, scale, ...}}` |
| `POST /api/v1/computer/screenshot` | `{resize}` | `{success, data: {image_base64, ...}}` |
| `POST /api/v1/computer/step` | `{actions: [<OpenAI-CUA action>], return_screenshot}` | `{success, data: {action_results: [...]}}` |

### Action schema (OpenAI-CUA dialect)

```
click       {type, x, y, button?}
double_click{type, x, y, button?}
move        {type, x, y}
drag        {type, path: [[x,y], ...], button?, end_x?, end_y?, speed?}
scroll      {type, x, y, scroll_x, scroll_y}
type        {type: "type", text}
keypress    {type, keys: [str, ...]}
key         {type, key}
hotkey      {type, keys: [str, ...]}
key_down    {type, key}
key_up      {type, key}
mouse_down  {type, button, x?, y?}
mouse_up    {type, button, x?, y?}
wait        {type, seconds}
screenshot  {type, resize?}
stop        {type}                  # task complete (sentinel)
```

## Module ownership rules

| If you change... | You must also touch... |
|---|---|
| `agent/api.py` request/response shapes | `frontend/src/features/benchmark/types.ts` + `api.ts` |
| `agent/loop.py` event types | `BenchmarkRunner.handleEvent` switch in `BenchmarkRunner.tsx` |
| `agent/vm_manager.py` PowerShell scripts | (none in renderer — the renderer talks via FastAPI `/vm/...`) |
| `electron/main.ts` IPC name | `electron/preload.ts` exposer **and** `types/electron.d.ts` signature |
| `local_engine/.../controller.py` action types | `gui_v3/models.py:ActionType` + `agent/loop.py:_device_action_to_cua_dict` |
| `gui_v3/benchmark/model_profiles.py` add a profile | (none — dispatcher reads at runtime; just ensure `agent_type` matches a planner.py branch) |

## Settings precedence

```
field defaults  <  .env file  <  os.environ  <  CLI flags / constructor args
```

Single source of truth: `agent.config.Settings.from_env()`. Never call
`os.getenv(...)` directly in new code in `agent/` or `scripts/`.

## What is NOT in the repo (deliberately)

- Project management / workflow editor / chat UI / file explorer / skills
- Multi-vendor adapters layer (each mm_agent talks to its vendor SDK directly)
- LangChain (was used by old `unified_client`; now optional behind `[langchain]` extra)
- S3 / Supabase / OAuth / multi-user routing
- Office automation (Excel/Word/PPT/AutoCAD) controllers
- Backend service (the old `engineering_agent/backend/` was deleted in P1)

See [`CODE_MAP.md`](./CODE_MAP.md) for the file-by-file origin trace.
