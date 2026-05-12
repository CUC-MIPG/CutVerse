# OSWorld-Win Benchmark 精简改造 — 阶段性进度

> 截至：2026-05-12（P5 已完成；P6 准备工作就绪，详见 [`docs/P6_QUICKSTART.md`](./docs/P6_QUICKSTART.md)）
> 起始计划：[`osworld_benchmark_精简方案.md`](./osworld_benchmark_精简方案.md)

---

## 0. 一句话总览

把原本"包含 AI_Run + engineering_agent (backend + local_engine + frontend) 的多产品复杂代码"，精简成"专门用于 Windows VM 上跑 OSWorld-style benchmark 的最小化单仓库"，统一入口 = `agent.api`（Python FastAPI + Python API），底层执行 = VM 内的 `local_engine.exe`，调试 UI = Electron `BenchmarkRunner` 单页面。

**整体进度：6 个 Phase 已完成 5 个（P1～P5），剩余 P6（端到端验证）。**

```
P1 ✅  纯删除       — 移除 30 万行无关代码、990 个文件
P2 ✅  agent/ 入口  — 新增 FastAPI + benchmark loop + VLM evaluator 占位
P3 ✅  local_engine 收尾 — 路由瘦身、.bat / shared / core/router 清理
P4 ✅  frontend     — electron/main.ts 减半、新增 BenchmarkRunner 单页面、TS 全绿
P5 ✅  Hyper-V 快照接入 — agent.vm_manager + CLI/API/UI 全链路；6 个 Phase 中 83%
P6 ⏳  在真实 Windows + Hyper-V 主机上跑通 1 个 Claude / 1 个 UITars 任务
```

---

## 1. 关键 PR 一览

| Phase | PR | 内容 |
|---|---|---|
| 方案讨论稿 | [#1](https://github.com/XiangwuGUO/cut_verse_codebase/pull/1) | 中文方案文档 v1 → v3 (用户三轮反馈后定稿) |
| P1 | [#2](https://github.com/XiangwuGUO/cut_verse_codebase/pull/2) | 删除 990 个文件 / 30.3 万行 |
| P2 | [#3](https://github.com/XiangwuGUO/cut_verse_codebase/pull/3) | 新建 `agent/` 包 + 修复 P1 后残留 import |
| P3 | [#4](https://github.com/XiangwuGUO/cut_verse_codebase/pull/4) | `local_engine` 仅留 computer + system 路由 |
| P4 | [#5](https://github.com/XiangwuGUO/cut_verse_codebase/pull/5) | frontend BenchmarkRunner + electron/main.ts 减半 |
| P5 | [#6](https://github.com/XiangwuGUO/cut_verse_codebase/pull/6) | `agent.vm_manager` + CLI/API/UI 全链路接入 Hyper-V 快照 |
| P6 准备 (Batch 1) | (merged) | `agent/config.py` 统一 env / `.env.example` / `scripts/check_env.py` / `docs/P6_QUICKSTART.md` |
| P6 准备 (Batch 2) | (本分支) | `scripts/test_vm.py`（全链路 VM 烟测） + AI-facing 文档 (`docs/ai/{ARCHITECTURE,CODE_MAP,VM_PIPELINE}.md`) + BenchmarkRunner 接通 VNC 自动连接 |

P1～P5 + P6 准备 Batch 1 已合并到 `main`。Batch 2 在本分支。

---

## 2. 已完成阶段详解

### P1 — 纯删除阶段（17 个 commit）

**统计**：990 个文件、~30.3 万行删除；累计仓库代码量 ~164k → ~30k 行（含新增）。

**删除清单（按子系统）**：

| 模块 | 移除内容 |
|---|---|
| `AI_Run/` | `app.py`、`useit_ai_run/{workflow_management, runtime, events, database, skills, request_manager, app_utils}.py(/)`、`loop/{useit_loop_async_langchain.py, node_inference/}`、`node_handler/logic_nodes/`、`node_handler/{base_v2.py, registry.py, node_handler_factory.py}` |
| `AI_Run/.../functional_nodes/` | `browser_use/`, `tool_use/`, `human_in_the_loop/` |
| `AI_Run/.../computer_use/` | `autocad/`, `excel_v2/`, `excel_v2_backup/`, `gui_v2/`, `gui_v3 copy/`, `office_agent/`, `ppt_v2/`, `word_v2/`, `action_type_dispatcher.py`, `base_handler.py` |
| `AI_Run/.../gui_v3/` | `core/`（5 个 legacy planner 文件）、`handler_v2.py` |
| `AI_Run/` 顶层 | `pdf_parser.py`, `s3_cleanup.py`, `test*.py`, `SKILLS/`, `doc/`, `doc_extract_output/`, `docling_output/`, `stable_diffusion_extract/`, `tests/`, `offline_test/`, `Dockerfile`, `start_server.sh`, `*.ipynb`、隐藏 `.deprecated/.docs` |
| `engineering_agent/backend/` | **整目录删除** |
| `engineering_agent/local_engine/` | `controllers/{autocad, autocad_v2, browser_use, code, excel, notification, ppt, word}/`, `api/v1/{autocad, browser, excel, ppt, word, notification, project}.py`, `debug_*.py`, `controllers/shared/skill_executor.py`, `docs/` |
| `engineering_agent/frontend/src/` | `desktop/`（迁旧入口）, `web/`, `pages/{Login, Register, AuthCallback, Home, PrivacyPolicy, TermsOfService, ProjectSelection, Workspace}.tsx`, `contexts/{Auth, Project}Context.tsx`, `features/{workflow, onboarding}/`, `features/workspace/{file-explorer, skills, api-panel, sidebar, settings, components, control-panel}/`, `features/chat/`, `shared/`, `lib/supabase.ts`, `utils/{logger, screenshotCompressor, screenshotStorage, messageLoader, workflowPersistence, testLocalEngine, imageUtils}.ts`, `services/{apiKeySourceService, computerRouter}.ts`, `hooks/{useApiKeySource, useComputerPool}.ts`, `types/project.ts` |
| `engineering_agent/frontend/electron/` | `recorder/`, `services/{computerStateManager, computerServerManager, presignedDownloader, presignedUploader}.ts`, `types/` |
| `engineering_agent/scripts/` | `start_cloud_backend.bat`, `start_demo_parser.bat`, `stop_demo_parser.bat`, `start_computer_server.bat`, `stop_frontend.bat`, `linux/`, `check_demo_config.py` |

**保留的关键资产**：

- `AI_Run/.../gui_v3/benchmark/` — **完整保留**：6 个 mm_agent (anthropic / qwen3vl_agent / uitars15 / evocua / gpt_53_codex / gemini_3_flash) + planner.py + model_profiles.py + hard_code.yaml
- `AI_Run/.../gui_v3/{models.py, agent.py, prompts/, utils/}` — 保留（agent.py 未激进裁剪，按用户指示等后续判断）
- `engineering_agent/local_engine/controllers/computer_use/win_executor/` — **Windows 自动化全部保留**
- `engineering_agent/local_engine/{build_scripts/, local_engine.spec, scripts/{check_vm_task.ps1, service_wrapper.py, stop_services.py}}` — PyInstaller 打包链 + Scheduled Task 注册全保留
- `engineering_agent/frontend/electron/services/{vmInstaller, serviceDeployer, vmShareManager, localEngineManager, computerPoolManager, computerConfigParser, vncProxy}.ts` — Hyper-V VM 装配链路全保留
- `engineering_agent/frontend/src/features/workspace/screen-viewer/` — VNC viewer + 5 个 VM hooks + VmInstallPanel 全保留

---

### P2 — agent/ 入口 + 修复 import 链（4 个 commit）

**新增**：

```
agent/
├── __init__.py                 ★ 公开 BenchmarkAgent / run_task / Trajectory / Step / Evaluator / Client
├── api.py                      ~250 行  BenchmarkAgent + FastAPI app (lazy import)
│                                       endpoints: /health · /models · /predict_step · /run_task (SSE)
├── loop.py                     ~250 行  OSWorld-style perception → reason → act 单任务循环
│                                       (替代旧 useit_loop_async_langchain + FlowProcessor)
├── local_engine_client.py      ~150 行  httpx 异步客户端
│                                       (POST /api/v1/computer/step / screenshot / screen)
└── evaluator/                  ★ VLM 评估器接口占位（用户后续填实现）
    ├── base.py                 BaseEvaluator (抽象) + EvaluationResult (dataclass)
    ├── stub_evaluator.py       默认占位：返回 inconclusive
    └── vlm_evaluator.py        ★ 占位空壳

pyproject.toml                  uv-friendly，按 mm_agent 拆分 optional extras：
                                anthropic / qwen3vl / gemini / uitars / openai / evocua / all /
                                local-engine / langchain / dev

scripts/run_benchmark.py        CLI: --task 单任务 / --suite YAML 目录批量
                                       --evaluator stub|vlm（vlm 待用户填实现）

README.md                       Python API / CLI / FastAPI 三种用法 quick-start
```

**修复**：

- `useit_ai_run/utils/__init__.py` — 去掉对已删除模块 (s3_uploader, s3_downloader, clean_graph, attached_files_router) 的 import
- `useit_ai_run/llm_utils/unified_client.py` — `request_token_tracker` 已删，stub `get_current_tracker()` 返回 `None`
- `useit_ai_run/loop/__init__.py` / `node_handler/__init__.py` / 多个 `__init__.py` — 改成空 namespace
- `useit_ai_run/.../gui_v3/__init__.py` — 移除 VLMClient 顶层 import（避免拉 langchain）
- `useit_ai_run/.../gui_v3/agent.py` — `.core.*` import 改为 `try/except`（非 BENCHMARK 分支保留，等后续判断）
- `useit_ai_run/.../gui_v3/benchmark/planner.py` — 6 个 mm_agent 改为**按 agent_type lazy import**（缺 SDK 不影响 dispatcher 加载）
- 6 个 `mm_agent/*/__init__.py` 也改成空 namespace，避免拉 SDK

**已实测**：

```bash
$ python -c "import agent; from agent.api import _list_profiles; print(len(_list_profiles()))"
23                            # 23 个 profile 全部可见

$ python -c "from agent import BenchmarkAgent
ba = BenchmarkAgent(model='claude-4.6-opus[benchmark]', api_key='sk-test')
print(type(ba._build_planner()).__name__)"
BenchmarkPlanner              # 6 个 mm_agent 中可路由的全部能构建
```

---

### P3 — local_engine 收尾（3 个 commit）

**变更**：

| 文件 | 变更 |
|---|---|
| `api/v1/router.py` | 删除 7 个已删除子路由 import；只挂 `system` + `computer` |
| `api/v1/computer.py` | 删除 `from .project import format_tree_as_text`；`include_project_files` 变 no-op + WARN |
| `api/v1/system.py` | 重写，`/capabilities` 改成静态列出 17 个 Computer Use action 类型 |
| `controllers/computer_use/controller.py` | 删除 ~110 行老 `"code"` action 路由到 Excel 的死代码；保留 action 类型识别 → 返回 `skipped` |
| `core/router.py` | **整段删除**（CUA→Excel 路由已不需要） |
| `shared/{__init__, types}.py` | 重写为空 placeholder（原本只含 Excel 类型映射） |
| `main.py` | docstring + FastAPI title + 启动日志 + `/info` + `/health` 全部刷新到 `2.1.0` |
| `scripts/start_all.bat` | 重写为启动 `agent.api:app` + frontend |
| `scripts/{start_computer_server, stop_frontend}.bat` | 删除 |
| `scripts/README.md` | 重写 |

**验证**：

- 16 个核心文件 AST 扫描：无 syntax error，无对已删模块的引用
- `import core`、`agent` 包均可干净 import（在 Linux 沙箱）
- ⚠️ 完整 `import api.v1.router` 在 Linux 上必然失败于 `win_executor/handlers/keyboard.py: ctypes.windll`（设计预期：`local_engine` 只在 Windows VM 内运行）

---

### P4 — frontend BenchmarkRunner（4 个 commit）

#### 4.1 `electron/main.ts`：2922 → 1692 行

用 Python 脚本批量删除 30 个 IPC handler。**保留**：

- **window** (6 个)：minimize / toggle-maximize / maximize / close / expand / shrink
- **app config** (3 个)
- **Hyper-V & VM 环境** (5 个)：check-hyperv-enabled, check-vm-exists, fix-hyperv-permission, vm-check-environment, vm-enable-hyperv
- **VM lifecycle** (6 个)：get-vm-ip, get-vm-status, start-vm, stop-vm, delete-vm, vm-ensure-vnc
- **VM specs / snapshot / export** (7 个)：get-vm-specs, set-vm-specs, list-vm-snapshots, create-vm-snapshot, restore-vm-snapshot, vm-select-export-dir, vm-export-to-folder
- **VM 安装向导** (8 个)：vm-select-iso, vm-select-install-dir, vm-select-restore-dir, vm-validate-iso, vm-install, vm-install-cancel, vm-restore-from-folder, vm-install-progress
- **service deploy** (7 个，把 `local_engine.exe` 部署到 VM)：service-has-files, service-get-local-version, service-deploy, service-check-status, service-stop, service-restart, service-deploy-progress
- **vm-share** (4 个，宿主 → VM `Z:` 盘 SMB)：vm-share-ensure, vm-share-health, vm-share-teardown, vm-share-get-vm-path
- **computer-pool** (8 个，只读)：computer-pool-get / get-computer / check-status / get-local-engine-url / get-last-used / set-last-used / open-config / reload-config

**删除**：project IPC (5), fs-* (15), computer-pool session/queue (7), OAuth, recorder, S3 presigned。

#### 4.2 `electron/preload.ts`：683 → 150 行

完全重写，单一类型来源 `types/electron.d.ts`（47 个方法签名）。

#### 4.3 删除遗留入口 + 重写 App.tsx / main.tsx

- `App.tsx`: 13 行（一个 Route → `BenchmarkRunnerPage`）
- `main.tsx`: 37 行（移除 Desktop/Web 分叉，直接挂载 App）
- `ScreenViewer.tsx`: 移除 `useProject` 依赖，改成接受 `projectsRootPath?: string` prop
- 重建 `app/globals.css`（P1.16 误删的 Tailwind 入口）

#### 4.4 新增 `features/benchmark/` 模块

| 文件 | 行数 | 作用 |
|---|---:|---|
| `BenchmarkRunner.tsx` | 191 | 左 VNC + 右配置/轨迹 |
| `ModelSelector.tsx` | 124 | 从 `/models` 拉 23 个 profile 下拉，api_key / base_url / Local-Engine URL / max_steps |
| `TaskInput.tsx` | 45 | textarea + Start / Abort |
| `TrajectoryView.tsx` | 123 | 流式逐步渲染 observation / reasoning / actions |
| `api.ts` | 90 | `fetchModelProfiles`, `runTaskStream`（SSE 解析） |
| `types.ts` | 127 | 事件 + Trajectory 类型，与 `agent.loop` 输出对齐 |

**新增** `package.json` + `tsconfig.json` + `electron/tsconfig.json`（原仓库初始 commit 把这些剥掉了，否则无法构建）。

**验证**：

```bash
$ pnpm typecheck                                  # renderer
✓ tsc --noEmit returns 0

$ npx tsc -p electron/tsconfig.json --noEmit      # electron main + preload
✓ returns 0
```

---

### P5 — Hyper-V 快照集成（agent.vm_manager）

**目标**：把"每个任务跑之前自动 revert VM 到干净快照"这个能力，从手工 PowerShell 操作变成 CLI / Python API / FastAPI / Electron UI 四端皆可用。

#### 新增 `agent/vm_manager.py`（~370 行）

`VMSpec` (dataclass) + `VMManager` (async class)，全部走 host 上的 PowerShell：

| 方法 | 底层 cmdlet |
|---|---|
| `exists()` | `Get-VM` |
| `get_state()` | `(Get-VM).State` |
| `get_ip()` | `Get-VMNetworkAdapter \| IPAddresses` + 跳过 169.254.\*  / 重试 |
| `start()` / `stop(turn_off=False/True)` | `Start-VM` / `Stop-VM [-Force|-TurnOff]` |
| `list_snapshots()` | `Get-VMCheckpoint \| ConvertTo-Json` |
| `create_snapshot(name)` | `Checkpoint-VM -SnapshotName` |
| `restore_snapshot(name)` | `Restore-VMCheckpoint -Confirm:$false` (先 force-stop 再 revert) |
| `wait_for_local_engine()` | 轮询 `http://<ip>:8324/health` |
| **`prepare(spec)`** | 一键组合：revert → start → wait_ip → wait_health → 返回 base URL |

非 Windows 平台立即抛 `VMManagerUnsupportedHostError`（已在 Linux 沙箱实测）。

#### `BenchmarkAgent` + FastAPI

- `BenchmarkAgent(vm_spec=...)` — 新构造参数。任务开始前自动 `prepare(spec)` 并把返回的 URL 喂给 `LocalEngineClient`。
- `BenchmarkAgent.run_task_streaming` — 把 `vm_preparing` 事件透出，前端可见 VM 准备阶段。
- FastAPI 新增 4 个端点：
  - `GET  /vm/{name}/state` — `{state, ip}`
  - `GET  /vm/{name}/snapshots` — 全部 checkpoint
  - `POST /vm/{name}/restore` — `{snapshot}`
  - `POST /vm/{name}/prepare` — `{snapshot?, port?, wait_seconds?, auto_start?}` → 返回 `computer_url`
- `POST /run_task` 请求体新增可选 `vm` 字段（与 `RunTaskRequest.VMSpecModel` 对齐）。

#### `scripts/run_benchmark.py`

- 新增 CLI flags：`--vm-name`、`--vm-snapshot`、`--vm-engine-port`、`--vm-wait-seconds`、`--vm-no-autostart`。
- Task YAML schema 新增 `vm:` 块（见 `tasks/example_notepad.yaml` 和 `tasks/README.md`）。
- 每个任务自己构 agent 实例（这样多任务 suite 中每个 case 都会触发一次 revert），并把 `vm_preparing` 事件打印到 stdout。

#### Frontend BenchmarkRunner

- 新增 `features/benchmark/VmControl.tsx`（~160 行）：勾选 "Restore Hyper-V snapshot before run"、VM 名输入、snapshot 下拉（用 `electron.listVmSnapshots` 拉取并自动选第一个）、port、wait timeout、refresh 按钮。
- BenchmarkRunner 把 `vm.*` 字段塞进 `POST /run_task`，并把 `vm_preparing` SSE 事件渲染成右上角 "VM: [step] message" 状态行。
- `pnpm typecheck` + `tsc -p electron/tsconfig.json` 仍然 0 error。

#### 新文件

```
agent/vm_manager.py                                         (~370 行)
tasks/README.md
tasks/example_notepad.yaml
engineering_agent/frontend/src/features/benchmark/VmControl.tsx
```

#### 已验证

```bash
$ python -c "import agent; print('vm_manager OK')"
agent.__version__: 0.1.0
exports: [...includes VMManager, VMSpec, prepare_vm...]
# VMManager.get_state() on Linux raises VMManagerUnsupportedHostError ✓
# FastAPI app now has /vm/{name}/{state,snapshots,restore,prepare} routes ✓
# CLI --help shows --vm-name / --vm-snapshot / --vm-wait-seconds / --vm-no-autostart ✓

$ pnpm typecheck && npx tsc -p electron/tsconfig.json --noEmit
✓ both pass with 0 errors
```

实际 Hyper-V 调用需要 Windows 主机（沙箱无法验证），但代码路径全部触达；当用户在 Windows 上运行时，错误会通过 `VMManagerError` 子类抛出。

---

## 3. 仓库最终目录结构（P5 末态）

```
.
├── PROGRESS.md                                ★ 本文档
├── README.md                                  ★ 新建 (P2)
├── osworld_benchmark_精简方案.md               方案 v3（敲定稿）
├── pyproject.toml                             uv-friendly 依赖
│
├── agent/                                     ★ NEW (P2 + P5)
│   ├── __init__.py / api.py / loop.py / local_engine_client.py
│   ├── vm_manager.py                          ★ NEW (P5) — Hyper-V via PowerShell
│   └── evaluator/{base, stub_evaluator, vlm_evaluator}.py
│
├── scripts/
│   └── run_benchmark.py                       CLI (P2, 扩展 P5: --vm-* flags)
│
├── tasks/                                     ★ NEW (P5)
│   ├── example_notepad.yaml
│   └── README.md
│
├── AI_Run/
│   ├── config/
│   └── useit_ai_run/
│       ├── llm_utils/                         5 个 adapter (openai, claude, gemini, vllm, responses_api_wrapper)
│       ├── loop/__init__.py                   空 placeholder
│       ├── utils/                             logger / image / env / api / run_logger
│       └── node_handler/functional_nodes/computer_use/gui_v3/
│           ├── models.py / agent.py           （agent.py 保留全部 PlannerType，仅 .core.* 改 try/except）
│           ├── prompts/ utils/
│           └── benchmark/                     ★ 完整保留
│               ├── planner.py / model_profiles.py / hard_code.yaml
│               └── mm_agent/
│                   ├── anthropic/             Claude 4.6 Opus
│                   ├── qwen3vl_agent/         Qwen3-VL
│                   ├── uitars15/              UITars 1.5 / Doubao
│                   ├── evocua/                EvoCUA
│                   ├── gpt_53_codex/          GPT-5.3 Codex
│                   └── gemini_3_flash/        Gemini 3 Flash
│
└── engineering_agent/
    ├── local_engine/                          ★ Windows VM 工具链全保留
    │   ├── main.py / logging_config.py
    │   ├── local_engine.spec                  PyInstaller spec
    │   ├── api/v1/{computer, system, router}.py
    │   ├── controllers/computer_use/
    │   │   ├── controller.py / handlers.py
    │   │   └── win_executor/                  ★ pynput / win32api / mss / pyautogui
    │   │       ├── app.py / core/
    │   │       └── handlers/{mouse, keyboard, screen, clipboard, window, filesystem, image_utils}.py
    │   ├── core/{base, registry, models}.py   router.py 已删
    │   ├── shared/                            空 placeholder
    │   ├── build_scripts/                     Nuitka + spec 打包链
    │   └── scripts/{check_vm_task.ps1, service_wrapper.py, stop_services.py}
    │
    ├── frontend/                              ★ Electron + React
    │   ├── package.json + tsconfig.json + electron/tsconfig.json   ★ P4 新增
    │   ├── vite.config.ts / tailwind.config.ts / postcss.config.js
    │   ├── app/globals.css                    重建 (P4)
    │   ├── electron/
    │   │   ├── main.ts (1692 行) / preload.ts (150 行) / vncProxy.ts
    │   │   └── services/                      vmInstaller / serviceDeployer / vmShareManager / localEngineManager / computerPoolManager / computerConfigParser
    │   ├── types/electron.d.ts                单一类型来源（47 方法）
    │   └── src/
    │       ├── App.tsx (13 行) / main.tsx (37 行)
    │       ├── pages/BenchmarkRunnerPage.tsx
    │       ├── features/
    │       │   ├── benchmark/                 ★ NEW (P4 + P5)：BenchmarkRunner + ModelSelector + TaskInput + TrajectoryView + VmControl + api + types
    │       │   └── workspace/
    │       │       ├── screen-viewer/         ★ 完整保留：VNC + 5 hooks + VmInstallPanel + ConnectionTopBar + ShutdownModal
    │       │       └── hooks/useAgentStatus.ts
    │       ├── components/{AlertDialog, DropdownMenu, InfoDialog}.tsx
    │       ├── config/runtimeEnv.ts
    │       ├── i18n/config.ts                 已 stub（占位翻译）
    │       └── types/computer.ts              ThisPC + VM 配置类型
    │
    └── scripts/
        ├── start_all.bat                      启动 agent.api + frontend
        ├── start_local_engine.bat             VM 内启动 local_engine.exe
        └── build_all.bat
```

---

## 4. 规模对比

| 模块 | 起始 LOC (估算) | P4 末态 LOC | 缩减 |
|---|---:|---:|---:|
| AI_Run | ~70,000 | ~15,000 | **-79%** |
| engineering_agent/backend | ~7,000 | 0 | **-100%** |
| engineering_agent/local_engine | ~7,400 | ~5,500 | -26% (Windows VM 工具链保留) |
| engineering_agent/frontend | ~80,000 | ~13,000 | -84% |
| **新增 `agent/` + `scripts/`** | 0 | ~1,200 | — |
| **合计** | **~164,400** | **~35,000** | **-79%** |

Git 统计（main → P4）：`1174 files changed, 5003 insertions(+), 344338 deletions(-)`。

---

## 5. 验证现状

### 5.1 已通过

| 项 | 结果 |
|---|---|
| `python -c "import agent"` | ✅ 干净 |
| `BenchmarkAgent(model="claude-4.6-opus[benchmark]").` 构建 planner | ✅（装上 `anthropic` SDK 后） |
| `agent.api:app` FastAPI 启动 + `GET /health` + `GET /models` | ✅ (`/models` 返回 23 个 profile) |
| `python scripts/run_benchmark.py --help` | ✅ |
| Frontend `pnpm typecheck` (renderer) | ✅ 0 errors |
| Electron `tsc -p electron/tsconfig.json` | ✅ 0 errors |
| local_engine 静态文件扫描（16 文件 AST + 死 import grep） | ✅ |

### 5.2 未验证（需真实 Windows + Hyper-V 环境）

- ⏳ `local_engine.exe` 在 Windows VM 内启动并响应 `/api/v1/computer/step`
- ⏳ Electron 主进程启动、VNC 连上、`vm-install` / `service-deploy` 端到端跑通
- ⏳ `BenchmarkRunner` UI 实际拉 `/run_task` SSE 并渲染 trajectory
- ⏳ 任意一个 mm_agent (Claude 4.6 Opus / UITars 1.5 等) 完成一个 OSWorld-style 任务全流程

P6 就是要补齐这些。

---

## 6. 待办（P6）

P5（Hyper-V 快照集成）已完成，详见上文 §2。剩余的工作就是真实环境验证。

### P6 — 端到端验证

> 详细的"从 `git clone` 到第一个任务跑通"步骤已经写到
> [`docs/P6_QUICKSTART.md`](./docs/P6_QUICKSTART.md)；下方仅做摘要。
>
> 同时已经做的 env 简化（**P6 准备工作**）：
> - 新增 `agent/config.py`（`Settings.from_env()` 单一来源）+ `.env.example`
> - CLI / FastAPI / `BenchmarkAgent` 全部走 Settings；vendor key 自动按 `prompt_family` 匹配
> - 新增 `scripts/check_env.py`（暴露为 `osworld-bench-check`）做预检
> - `osworld-bench --show-env` 一行查看解析后的配置（密钥已 redact）

**前置条件（用户侧）**：

- 一台 Windows 11 Pro/Enterprise 宿主机，启用 Hyper-V
- 至少一个 Hyper-V VM（推荐用 `vm-install` 向导从 Windows ISO 装）
- 在 VM 内通过 `serviceDeployer` 部署好 `local_engine.exe`（Scheduled Task 注册为 `UseItLocalEngine`）
- 至少一个模型的 API key（如 `ANTHROPIC_API_KEY` 跑 Claude 4.6 Opus）

**验证步骤**：

1. **环境构建**
   - 宿主：`uv sync --extra anthropic`、`cd engineering_agent/frontend && pnpm install`
   - VM 内：使用 `engineering_agent/local_engine/build_scripts/build_nuitka.py` 打包 `local_engine.exe`，通过 frontend `service-deploy` 推到 VM

2. **冒烟测试（Python 直调）**
   ```bash
   python scripts/run_benchmark.py \
     --model "claude-4.6-opus[benchmark]" \
     --api-key "$ANTHROPIC_API_KEY" \
     --base-url "https://api.anthropic.com" \
     --task "Open Notepad and type 'Hello, OSWorld!'" \
     --computer-url "http://<vm-ip>:8324" \
     --max-steps 15 \
     --output runs/p6-smoke
   ```
   - 期望：trajectory 中至少出现 click / type 行为，最终截图能看到 Notepad

3. **UI 验证**
   ```bash
   # 终端 A
   uv run uvicorn agent.api:app --host 127.0.0.1 --port 8326
   # 终端 B
   cd engineering_agent/frontend && pnpm dev:electron
   ```
   - 期望：VNC 看到 VM 桌面，ModelSelector 拉到 23 个 profile，Start task 后能逐步看到 step 卡片

4. **多模型回归**
   - 至少跑通 Claude 4.6 Opus + UITars 1.5（前者走 anthropic SDK，后者走自部署 vLLM 端点 / Doubao API），验证 BenchmarkPlanner 的路由分支都 OK

5. **失败兜底**
   - 故意拔网线 / 关 VM，观察 agent 是否优雅退出（应该 `halted_reason: "error"` 而不是死锁）

---

## 7. 已知风险 / 后续待优化

| 项 | 说明 |
|---|---|
| `gui_v3/agent.py` 仍含非 BENCHMARK 分支 | 按用户指示先不裁，等真实跑过后再判断哪些分支可删 |
| 6 个 mm_agent SDK 各自不同 | UITars / Doubao 需要自部署端点 / 火山 SDK；Qwen3-VL 走 dashscope；EvoCUA 走 OpenAI-兼容端点；安装时按 `[extras]` 拆开装 |
| Electron 主进程 IPC 还有部分函数已无 UI 调用 | 例如 `vm-install-cancel` 等；保留不删，等 P6 看是否真的失联 |
| `i18n` 已 stub 为空翻译 | VmInstallPanel 中的中文文案目前直接显示 key fallback；需要时补回 locale JSON |
| `pyproject.toml` 的 `[tool.setuptools.packages.find]` 跨目录组合 | 当前以 `AI_Run/useit_ai_run` + `./agent` 两源安装；如果未来重命名 `AI_Run/`，需同步改 setup |
| **没有自动化测试** | Python 仅做了 import 烟测；React 仅做了 tsc。CI 应在 P6 之后追加 |
| Evaluator 是 stub | VLM 评判逻辑等用户后续填，目前 `--evaluator vlm` 会 raise `NotImplementedError` |

---

## 8. 如何从这里接着干

### 8.1 在真实环境跑 P6

详见上文 §6 的 P6 步骤。

### 8.2 合并到 main

P1～P4 已 fast-forward 推到 main。P5 在 `cursor/p5-hyperv-snapshot-integration-54a8` 分支上，待 review 后同样 fast-forward 合入。

---

## 9. 一句话状态

> **当前可交付的最小可演示状态**：宿主机能起 agent FastAPI（含 4 个 VM 控制端点），CLI `--vm-name --vm-snapshot` 可驱动 Hyper-V revert，Electron BenchmarkRunner 里有 "Restore snapshot before run" 选项。**真实 VM 跑通仅剩 P6（用户在 Windows 主机上跑通 1 个 Claude / 1 个 UITars 任务）**。
