# Windows-VM OSWorld-style Benchmark 精简版仓库 — 删减与重构方案 (v3)

> 📌 **本文档是最初的方案讨论稿（v1 → v3 经三轮反馈定稿）。**
> 想看**实际执行进度**和按 phase 划分的改动清单，请去 [`PROGRESS.md`](./PROGRESS.md)。
> 想看**当前用法**（CLI / Python / FastAPI 三种入口），请去 [`README.md`](./README.md)。
> 截至 P5：方案中规划的 6 个 Phase 已完成 5 个（P1～P5），剩余 P6（真实 Windows + Hyper-V 主机端到端验证）。

---

> **核心约束（来自用户 5/12 反馈，方案敲定的前提）：**
> 1. Benchmark **跑在 Windows VM 中**（Hyper-V），不需要 Linux/Ubuntu 后端。 `local_engine/controllers/computer_use/win_executor/` 全部原样保留。
> 2. **VM 全套基础设施保留**：Hyper-V 安装 / VM 创建 / VM 启停 / IP 获取 / VNC / Z: 盘共享 / Local Engine 部署进 VM / `.ps1` 检查脚本 / PyInstaller 打包 `local_engine.exe`、`local_engine.spec`。这一块是产品稳定运行的"底座"，整体保留。
> 3. Frontend 保留**人眼调试 prompt** 所需的核心部分（VNC、单步轨迹、模型/参数表单、任务输入），删除工程化无关 feature。
> 4. 6 个 mm_agent **全部保留**：Claude 4.6 Opus / Qwen3-VL / UITars 1.5 / EvoCUA / GPT-5.3 Codex / Gemini 3 Flash。
> 5. 坐标系处理位置 = Windows（保留现在的 `set_screen_resolution()` / `convert_action_coords_to_screen()` 在 Python 侧的实现）。
> 6. Python 依赖管理用 `pyproject.toml + uv`；JS 沿用 `pnpm`。

---

## 0. 目标架构（一图）

```
┌───────────────────────────────── HOST (Windows) ────────────────────────────────┐
│                                                                                │
│  Electron Frontend (BenchmarkRunner UI)                                        │
│  ├ VNC viewer (看 VM 桌面)                                                     │
│  ├ TaskInput / ModelSelector / TrajectoryView                                  │
│  └ → 直接 HTTP 调用本地的 agent FastAPI（localhost:8326）                     │
│                                                                                │
│  Agent FastAPI (Python，本地进程)                                              │
│  ├ POST /run_task              SSE 流：planner_step / action / done            │
│  ├ POST /predict_step          OSWorld-style 单步预测                          │
│  ├ benchmark/mm_agent/*        ← 6 个模型 planner                              │
│  └ → HTTP 调 VM 内 local_engine.exe (http://<vm-ip>:8324)                      │
│                                                                                │
│  Electron services 管理：                                                       │
│  ├ vmInstaller        从 ISO 创建 Hyper-V VM                                   │
│  ├ serviceDeployer    把 local_engine.exe 打包并部署进 VM                       │
│  ├ vmShareManager     宿主 projects 目录 → VM Z:\                              │
│  ├ vncProxy           VNC over electron 内网                                   │
│  └ localEngineManager (可选) 在宿主直接跑 local_engine 做调试                  │
│                                                                                │
└──────────────────────────────────┬────────────────────────────────────────────┘
                                    │ Hyper-V API + VNC
                                    ▼
┌────────────────────────── Windows VM (UseIt-Dev-VM) ───────────────────────────┐
│                                                                                │
│  local_engine.exe   (port 8324)                                                │
│  ├ /api/v1/computer/step       OpenAI-CUA action 调度                          │
│  ├ /api/v1/computer/screenshot / screen                                        │
│  ├ controllers/computer_use/controller.py                                      │
│  └ controllers/computer_use/win_executor/handlers/{mouse,keyboard,screen,...}  │
│       └ pynput / win32api / mss / pyautogui    ← **保留**                      │
│                                                                                │
│  以 Scheduled Task (UseItLocalEngine) 形式开机自启，运行在交互式 Session 1+   │
│                                                                                │
└────────────────────────────────────────────────────────────────────────────────┘
```

**关键变化（vs v1 方案）：**
- 取消 Ubuntu/Linux 后端方案；`win_executor/` 不动。
- **保留**整套 Hyper-V VM 装配链路：`vmInstaller.ts` + `serviceDeployer.ts` + `vmShareManager.ts` + `electron/main.ts` 中所有 VM IPC + `local_engine/build_scripts/` + `local_engine.spec` + `scripts/check_vm_task.ps1` + `start_*.bat`。
- 取消 backend 服务，frontend → agent FastAPI 直连。

---

## 1. 删 / 留矩阵速查（按目录）

| 模块 | 原行数 | 操作 | 关键决策依据 |
|---|---:|---|---|
| **AI_Run（agent framework）** | ~70k | 大幅精简至 ~15k | 只保留 `gui_v3/benchmark/` 和必要的 LLM/utils 层 |
| **engineering_agent/backend** | ~7k | **整体删除** | 唯一职责"AI_Run SSE → 前端转发 + tool_call callback"已不需要 |
| **engineering_agent/local_engine** | ~7.4k | 精简至 ~5.5k（保留 Windows VM 全套） | 砍掉其他 controllers，**保留 win_executor、build_scripts、scripts/.ps1、spec、main.py** |
| **engineering_agent/frontend** | ~80k | 精简至 ~18k | **保留全部 VM/electron 基础设施 + screen-viewer**；删除 workflow / auth / file-explorer / skills 等 |

---

## 2. AI_Run 详细删减表

### 2.1 顶层文件

| 文件 | 行数 | 操作 |
|---|---:|---|
| `app.py` | 1223 | **重写为 < 250 行** `agent/api.py`（FastAPI，仅 `/run_task` SSE 和 `/predict_step`） |
| `pdf_parser.py`, `s3_cleanup.py`, `test*.py`, `workflow_visualizer.html`, `test_table_*.py`, `start_server.sh`, `Dockerfile`, `SKILLS_IMPLEMENTATION_COMPLETE.md`, `TOKEN_STREAMING_SUMMARY.md`, `USAGE_SHARED_TYPES.md` | — | 全部删除 |
| `SKILLS/`, `doc/`, `doc_extract_output/`, `docling_output/`, `stable_diffusion_extract/`, `tests/`, `offline_test/`, `ai_run_cache/`, `test_table_output/` | — | 全部删除（与 benchmark 无关） |
| `config/api_keys.json`, `config/config.yaml` | — | 保留并精简（仅 API key + 模型 profile 路径） |

### 2.2 useit_ai_run 子目录

| 路径 | 操作 | 说明 |
|---|---|---|
| `loop/useit_loop_async_langchain.py` (568) | **删除**，由 `agent/loop.py`（~200 行）替代 | OSWorld-style 单任务 loop，不需要 workflow dispatch |
| `loop/node_inference/{computer_use, flow_control, functional, mcp, tool_execution}.py` (1414) | **全部删除** | 都是 workflow 节点 dispatch 逻辑 |
| `workflow_management/{graph_manager, flow_processor, knowledge_manager, node_types, graph_manager_file_based_backup}.py` (~1980) | **全部删除** | benchmark loop 不需要节点图 |
| `runtime/{state_store/, transformers/, state_manager, models, protocols}.py` (~1712) | **全部删除** | Redis state_store 是多后端持久化；transformers 是 frontend SSE 格式适配（已废） |
| `events/{adapter, filter, manager, schemas}.py` (1014) | **全部删除** | EventManager 是为多消费者 SSE 设计；新版直接 yield Pydantic 事件 |
| `database/supabase_client.py` (145) | **删除** | 无云端 |
| `skills/{skill_file_reader, skill_loader, skill_prompts}.py` (911) | **全部删除** | skill 是产品 feature |
| `request_manager.py` | **删除** | CUA request 排队/取消，新 loop 是同步顺序，不需要 |
| `node_handler/{base_v2, registry, node_handler_factory}.py` | **删除** | V2 节点框架 |
| `node_handler/logic_nodes/{start, end, if_else, adapters, base, loop/*}.py` | **全部删除** | workflow control |
| `node_handler/functional_nodes/browser_use/` | **全部删除** | OSWorld 用真实浏览器在 VM 内运行 |
| `node_handler/functional_nodes/tool_use/` | **全部删除** | LLM tool calling / 文件上传 |
| `node_handler/functional_nodes/human_in_the_loop/` | **全部删除** |  |
| `node_handler/functional_nodes/computer_use/{excel_v2, excel_v2_backup, word_v2, ppt_v2, autocad, office_agent}` | **全部删除** | Office 桌面自动化，CutVerse benchmark 只考核 GUI 通用任务 |
| `node_handler/functional_nodes/computer_use/{gui_v2, "gui_v3 copy"}` | **全部删除** | 历史版本 |
| `node_handler/functional_nodes/computer_use/gui_v3/core/{planner, actor, intent_refiner, autonomous_planner, unified_planner}.py` | **全部删除** | benchmark 路径不经过这些；`BenchmarkPlanner` 直接出 `UnifiedPlannerOutput` |
| `node_handler/functional_nodes/computer_use/gui_v3/agent.py` (979) | **裁剪至 ~250 行** | 删除 `PlannerType` 中除 `BENCHMARK` 外的全部分支；删除 `IntentRefiner` / `CompletionSummarizer` / Planner+Actor 双轨；只留 `_step_unified` 风格的一次 LLM 调用 |
| `node_handler/functional_nodes/computer_use/gui_v3/handler_v2.py` (700+) | **删除** | V2 node handler 接口适配层，被 `agent/loop.py` 替代 |
| `node_handler/functional_nodes/computer_use/gui_v3/benchmark/` (~9600) | **完整保留**（全部 6 个 mm_agent + planner.py + model_profiles.py + hard_code.yaml） | ★ 核心资产 |
| `node_handler/functional_nodes/computer_use/gui_v3/{models, prompts, utils}.py / 子目录` | **保留** | DeviceAction / ActionType / CoordinateSystem 等基础类型 |
| `llm_utils/adapters/{claude, gemini, openai, vllm, responses_api_wrapper}.py` | **全部保留** | 6 个 benchmark 模型都需要；UITars 走 vLLM |
| `llm_utils/{unified_client, base/, config, message_builder, token_counter, llm_utils}.py` | **保留** |  |
| `llm_utils/{request_token_tracker, examples, test_unified_llm}.py` | **删除** | 简化 |
| `utils/{logger_utils, image_utils, env_utils, api_utils, run_logger}.py` | **保留** |  |
| `utils/{s3_downloader, s3_uploader, user_usage/, attached_files_router, clean_graph, visualize_utils}.py` | **删除** | S3 / 用户用量 / 工作流附件路由 / 图可视化都是产品 feature |
| `utils/__init__.py` 导出 | 同步精简 |  |

**裁剪后 AI_Run 估算：** 70k 行 → **~15k 行**（其中 9.6k 是 6 个 mm_agent）。

---

## 3. local_engine 详细删减表 — **保留 Windows VM 全套**

### 3.1 保留（含原行数）

| 路径 | 行数 | 说明 |
|---|---:|---|
| `local_engine/main.py` | 305 | **精简至 ~180 行**：去掉对 office/autocad/browser 控制器的注册，仅留 computer + system 路由 |
| `local_engine/logging_config.py` | — | 保留 |
| `local_engine/api/v1/computer.py` | 264 | ★ 核心：`/step` `/screen` `/screenshot` 已是 OpenAI-CUA action schema |
| `local_engine/api/v1/system.py` | 80 | 健康检查 |
| `local_engine/api/v1/router.py` / `__init__.py` | — | 路由聚合 |
| `local_engine/controllers/computer_use/controller.py` | 756 | ★ Action dispatcher |
| `local_engine/controllers/computer_use/handlers.py` | 18 |  |
| `local_engine/controllers/computer_use/GUI_INTERFACE.md` | — | 接口约定文档 |
| `local_engine/controllers/computer_use/win_executor/app.py` | 317 | **保留** |
| `local_engine/controllers/computer_use/win_executor/core/{dependencies, models}.py` | — | **保留** |
| `local_engine/controllers/computer_use/win_executor/handlers/{mouse, keyboard, screen, clipboard, window, filesystem, image_utils}.py` | 1616 | ★ **全部保留**（Windows 自动化的核心） |
| `local_engine/core/{base, registry, router, models}.py` | 268 | **精简**（去掉对 excel / autocad / word / ppt / notification 的注册路由） |
| `local_engine/shared/types.py` | — | 保留 |
| `local_engine/build_scripts/` 全套 | — | ★ **保留**：`build_nuitka.py`、`BUILD_README.md`、`scripts/{checks, config, deployer, nuitka_builder, release, utils}.py`、`specs/local_engine.spec`（用来把 `local_engine.exe` 打包给 VM 用） |
| `local_engine/local_engine.spec` | 53 | ★ **保留** PyInstaller 主 spec |
| `local_engine/scripts/{check_vm_task.ps1, service_wrapper.py, stop_services.py}` | — | ★ **保留**（PowerShell + 服务包装 + 服务停止） |
| `local_engine/docs/` | — | 可删可留（只是文档）；建议删 |

### 3.2 删除

| 路径 | 原因 |
|---|---|
| `local_engine/api/v1/{autocad, browser, excel, ppt, word, notification, project}.py` | benchmark 不评估这些 |
| `local_engine/controllers/{autocad, autocad_v2, browser_use, code, excel, notification, ppt, word}/` | 同上 |
| `local_engine/controllers/shared/skill_executor.py` | skill 框架已废 |
| `local_engine/debug_memory.py` / `debug_screenshot*.py` / `debug_tray*.py` | 调试脚本 |
| `local_engine/docs/AUTOCAD*.md` / `PPT_API.md` | 控制器相关文档 |

**裁剪后 local_engine：** 7.4k → **~5.5k 行**。

---

## 4. engineering_agent/backend 处理

**结论：整体删除**。其原本作用：

| 功能 | 处理 |
|---|---|
| `services/workflow/ai_run_client.py` (391) - 调用 AI_Run SSE + 事件过滤 | 废弃。新方案 frontend 直连 agent FastAPI |
| `services/workflow/executor.py` (798) - 工作流执行编排 | 废弃 |
| `services/workflow/event_adapter.py` (180) - 老→新 schema 适配 | 废弃 |
| `services/workflow/interaction_manager.py` (104) - tool_call 回调期货管理 | 废弃。新 loop 是同步调 local_engine /step，没有 callback Future 概念 |
| `services/workflow/{credits, user_keys, models, constants, exceptions}` | 废弃 |
| `services/channels/{telegram, email, manager}` | 删除（多渠道通知） |
| `services/project/manager.py` | 删除 |
| `services/demo_parser_client.py` | 删除 |
| `api/v1/endpoints/{auth, files_upload, files_sync, files_delete, project, remote, workflow, channels}.py` (~3800 行) | 全删 |
| `schemas/agent_schema.py` | 删除 |
| `utils/{diff_tools, export_drawing_to_template, separate_template_components}` | 删除 |
| `apprunner.yaml`, `Dockerfile`, `env.example` | 删除 |

**唯一需要保留的概念："Frontend visible events 过滤集"** — 把这份集合直接搬到 `agent/api.py` 里做 SSE 输出过滤即可。

---

## 5. frontend 详细删减表 — **保留 VM/Hyper-V 全套**

### 5.1 ★ 保留（VM/electron 基础设施 — 一行不动或最小修改）

| 路径 | 行数 | 说明 |
|---|---:|---|
| `electron/services/vmInstaller.ts` | 1126 | ★ **保留**：从 ISO 创建 Hyper-V VM、自动登录、提权安装、Sysprep 等 |
| `electron/services/serviceDeployer.ts` | 1512 | ★ **保留**：把 `local_engine.exe` 复制进 VM、注册为 Scheduled Task `UseItLocalEngine`、启停服务、版本管理 |
| `electron/services/vmShareManager.ts` | 414 | ★ **保留**：宿主机 projects → VM `Z:\` SMB 共享（OSWorld-style 任务初始文件、产物收集都靠这个） |
| `electron/services/localEngineManager.ts` | 256 | ★ **保留**：宿主端 local_engine 启停（开发调试用） |
| `electron/services/computerConfigParser.ts` | 250 | ★ **保留**：`~/.useit/computers` 配置文件解析（保留 1 个 ThisPC + 多 VM 的模型） |
| `electron/vncProxy.ts` | 120 | ★ **保留**：noVNC over electron |
| `electron/main.ts` 中的 VM IPC 段 | ~1200 行（占 2922 总行的 40%） | ★ **保留**：`check-hyperv-enabled`、`check-vm-exists`、`get-vm-ip`、`get-vm-status`、`start-vm`、`stop-vm`、`delete-vm`、`vm-ensure-vnc`、`get-vm-specs`、`set-vm-specs`、`vm-select-iso`、`vm-select-install-dir`、`vm-install`、`vm-select-restore-dir`、`vm-restore-from-folder`、`list-vm-snapshots`、`restore-vm-snapshot`、`fix-hyperv-permission`、`vm-share-ensure`、`vm-select-export-dir`、`vm-export-to-folder` |
| `electron/main.ts` 中的 window 控制段 | ~250 行 | 保留 |
| `electron/main.ts` 中的 local_engine 启停段 | ~100 行 | 保留 |
| `electron/preload.ts` 中对应保留 IPC 的部分 | — | 保留 + 同步精简 |
| `src/features/workspace/screen-viewer/` 全套 | ~1500 行 | ★ **保留**：ScreenViewer.tsx + ConnectionTopBar + EmptyStatePanel + ShutdownModal + VmInstallPanel + 5 个 hooks（VncConnection / LocalVmAutoConnect / RemoteConnection / VmShutdown / VmEnvironment）+ services（vmElectronApi / vmErrorClassifier / vncClient） |
| `src/features/workspace/hooks/useAgentStatus.ts` | — | 保留（检查 VM 内 agent 是否就绪） |
| `src/components/{AlertDialog, InfoDialog, DropdownMenu}.tsx` | — | 保留（VmInstallPanel 用到） |
| `src/components/PageTransition.tsx` | — | 保留（用户体验） |
| `src/types/computer.ts` | — | **保留并精简**（VM/ThisPC 配置类型，computerPoolManager 用） |
| `src/lib/` | — | **删除 supabase.ts**，保留其它（如有） |
| `vite.config.ts`, `tailwind.config.ts`, `tsconfig*.json`, `electron-builder.json`, `package.json`, `pnpm-lock.yaml` | — | 保留 + 按删除依赖精简 |
| `public/` 静态资源（VNC client、图标） | — | 保留 |

### 5.2 保留 + 大幅裁剪

| 路径 | 原始 | 目标 | 操作 |
|---|---:|---:|---|
| `electron/main.ts` | 2922 | ~1700 | 删：项目管理 IPC（create/open/delete/import-project）、Supabase 用户 IPC、附件上传 IPC、Cloud Backend Demo Parser、录制器 IPC、多 computer 池 IPC。<br/>留：上文 § 5.1 列出的 VM/local_engine/window 全部 |
| `electron/preload.ts` | 683 | ~250 | 按 main.ts 同步精简 |
| `src/pages/` | 9 个文件 | 1 个（BenchmarkRunnerPage.tsx） | 删 8 个：Login/Register/AuthCallback/Home/PrivacyPolicy/TermsOfService/ProjectSelection/WorkspacePage |
| `src/App.tsx` | 132 | ~30 | 只有 1 个 Route 指向 BenchmarkRunner |
| `src/features/chat/components/` | ~3000 | ~1200 | 保留：CUACard.tsx (639)、MessageList.tsx (780)、CardRenderer.tsx (333)、StatusIcons.tsx (222)、ImagePreviewModal.tsx (46)、Header.tsx (132)（轨迹/动作/截图可视化所需）<br/>删除：AgentDropdown、ChatInput（用 TaskInput 替代）、ComputerConflictDialog、ComputerSelector、SyncStatusCard、CompletionCard、NodeCard |
| `src/features/chat/hooks/useChat.ts` | 1077 | ~250 | 删：多渠道、远程任务、回调、附件、credits、interaction_manager；只留 SSE → 消息流 |
| `src/features/chat/handlers/eventHandler.ts` | 741 | ~250 | 只处理新 v4 unified schema 的事件 |
| `src/features/chat/handlers/persistenceHandler.ts` | 467 | **删除** | 不再本地持久化 |
| `src/features/chat/handlers/types.ts` | 513 | ~150 | 精简 |
| `src/features/chat/handlers/localEngine/{guiHandler, router, types, index}.ts` | ~1200 | ~600 | 保留并精简，去掉 Office/Browser/AutoCAD 分支与 backend callback |
| `electron/services/computerPoolManager.ts` | 339 | ~120 | 精简：去掉 status 缓存、session 绑定等；保留"This PC + 多 VM"配置模型 |
| `electron/services/computerStateManager.ts` | 195 | ~80 | 精简（如不再用可整段删） |

### 5.3 删除（不会影响 Windows VM benchmark）

| 路径 | 原因 |
|---|---|
| `src/contexts/{AuthContext, ProjectContext}.tsx` | 单机本地工具无需登录 / 项目 |
| `src/components/{ActivationCodeDialog, AuthLayout, ProtectedRoute, CircuitBackground}.tsx` |  |
| `src/features/workflow/` 全部 | 工作流编辑器整体删除 |
| `src/features/onboarding/` | 用户引导 |
| `src/features/workspace/{file-explorer, skills, api-panel, sidebar, settings, components}/` | 工程化产品 feature |
| `src/features/workspace/SkillsExplorer.tsx`, `skillsNavigationEvent.ts`, `useSkillsList.ts`, `useSkillsRootPath.ts` | skill |
| `src/features/workspace/ChatPanel.tsx`, `ProgressBar.tsx` | 整合进 BenchmarkRunner |
| `src/features/workspace/control-panel/` | 重新写 ModelSelector |
| `src/web/` | 单 Electron 形态 |
| `src/desktop/{services, stores}` | 若主要为 web 服务，删；本地化逻辑搬到 features/benchmark |
| `src/lib/supabase.ts` | 无云端 |
| `src/hooks/useApiKeySource.ts` | API key 来源选择，简单 form 即可 |
| `src/services/apiKeySourceService.ts` | 同上 |
| `src/services/computerRouter.ts` | 旧 router |
| `src/types/project.ts` | 项目类型 |
| `src/utils/{messageLoader, workflowPersistence, screenshotStorage, testLocalEngine}.ts` | 多余工具 |
| `electron/recorder/` | 录屏录键 |
| `electron/services/{computerServerManager, presignedDownloader, presignedUploader}.ts` | computer_server 已被 local_engine 替代；S3 上传/下载 |
| `electron/types/` 内的 uiohook 类型 | 录制器依赖 |

### 5.4 新增（极简 BenchmarkRunner）

```
src/features/benchmark/
├── BenchmarkRunner.tsx        主面板（左 VNC + 右轨迹）
├── TaskInput.tsx              任务描述 textarea + 提交按钮
├── ModelSelector.tsx          model dropdown + base_url + api_key + max_steps
├── TrajectoryView.tsx         按步展示：截图 / observation / reasoning / action
├── api.ts                     直接 fetch /run_task SSE → 解析事件
└── types.ts
src/pages/
└── BenchmarkRunnerPage.tsx    路由唯一目标
```

**裁剪后 frontend：** ~80k → **~18k 行**（VNC + VM IPC 占大头，benchmark UI 约 2k）。

---

## 6. 新增的关键文件（agent/ 入口与适配）

### 6.1 `agent/api.py`（~250 行）

```python
"""
唯一对外入口：FastAPI + Python 直调皆可。
Electron frontend 通过 HTTP 调用；CLI 通过 import 调用。
"""

from fastapi import FastAPI
from typing import Optional, AsyncGenerator

class BenchmarkAgent:
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        computer_url: str = "http://localhost:8324",  # VM 内的 local_engine
        os_name: str = "Windows",
        max_steps: int = 30,
        screen_max_side: int = 1024,
    ):
        # 创建 BenchmarkPlanner（model_profiles 自动路由到对应 mm_agent）
        ...

    async def run_task(self, instruction: str) -> Trajectory: ...
    async def run_task_streaming(self, instruction: str) -> AsyncGenerator[dict, None]: ...
    def predict(self, instruction: str, obs: dict) -> dict: ...  # OSWorld-style single step

def make_app() -> FastAPI:
    """启动后由 Electron 当成子进程调起，监听 localhost:8326。"""
    app = FastAPI()
    @app.post("/run_task")        # SSE
    @app.post("/predict_step")    # 单步 JSON
    @app.get("/health")
    @app.get("/models")           # 暴露 PROFILE_REGISTRY 给前端 dropdown
    ...
```

### 6.2 `agent/loop.py`（~200 行）— **替代** `useit_loop_async_langchain.py` + `flow_processor.py`

```python
async def benchmark_loop(
    instruction: str,
    planner: "BenchmarkPlanner",
    computer: "LocalEngineClient",      # HTTP client to VM's local_engine
    max_steps: int = 30,
    log_dir: Optional[str] = None,
) -> Trajectory:
    history_md = ""
    steps = []
    for step in range(max_steps):
        screen_w, screen_h = await computer.screen_size()
        set_screen_resolution(screen_w, screen_h)
        screenshot_path = await computer.screenshot()      # base64 → 本地 png

        output = await planner.plan(
            screenshot_path=screenshot_path,
            task_description=instruction,
            milestone_objective=instruction,
            history_md=history_md,
        )
        actions = output.to_device_actions()

        # 协议保持：UnifiedPlannerOutput → DeviceAction → /api/v1/computer/step
        steps.append(StepRecord(step, screenshot_path, output, actions))

        if output.is_milestone_completed or _all_stop(actions):
            return Trajectory(steps=steps, success=output.is_milestone_completed)

        await computer.execute(actions)                    # POST /step
        history_md += _render_step_md(output, actions)

    return Trajectory(steps=steps, success=False)
```

### 6.3 `agent/local_engine_client.py`（~150 行）

> 取代原 backend 的 ai_run_client + tool_call 回调路径。直接调用 VM 内 local_engine HTTP API。

```python
class LocalEngineClient:
    def __init__(self, base_url: str = "http://localhost:8324"): ...
    async def health(self) -> bool: ...
    async def screenshot(self) -> str: ...                 # base64 png → /tmp/.png
    async def screen_size(self) -> tuple[int, int]: ...
    async def execute(self, actions: list[DeviceAction]) -> dict: ...
```

### 6.4 `scripts/run_benchmark.py`（CLI 示例 + OSWorld-style harness）

```bash
python scripts/run_benchmark.py \
  --model claude-sonnet-4-5-20250929 \
  --base-url https://api.anthropic.com \
  --api-key $ANTHROPIC_API_KEY \
  --task "Open Excel and create a new spreadsheet titled 'Q1 Report'" \
  --max-steps 30 \
  --computer-url http://192.168.1.50:8324       # VM IP
```

支持读取一份 task suite YAML（用户的 CutVerse benchmark 形式），逐任务运行 + 收集 trajectory + 保存日志。

---

## 7. 仓库最终目录结构

```
osworld-bench-win/
├── pyproject.toml                ★ uv 依赖管理（包含 agent + local_engine 两份 deps）
├── uv.lock
├── README.md
│
├── agent/                        （原 AI_Run/useit_ai_run 精简）
│   ├── __init__.py
│   ├── api.py                    ★ 新增：FastAPI + Python API
│   ├── loop.py                   ★ 新增：OSWorld-style 单任务 loop
│   ├── local_engine_client.py    ★ 新增：HTTP 客户端
│   ├── gui_agent/                （原 gui_v3）
│   │   ├── models.py             ActionType / DeviceAction / CoordinateSystem ...
│   │   ├── agent.py              裁剪后仅 BENCHMARK 路径
│   │   ├── prompts/__init__.py
│   │   ├── utils/{image_utils, llm_client}.py
│   │   └── benchmark/            ★ 完整保留（6 个 mm_agent + planner + model_profiles + hard_code.yaml）
│   │       ├── planner.py
│   │       ├── model_profiles.py
│   │       ├── hard_code.yaml
│   │       └── mm_agent/
│   │           ├── anthropic/
│   │           ├── qwen3vl_agent/
│   │           ├── uitars15/
│   │           ├── evocua/
│   │           ├── gpt_53_codex/
│   │           └── gemini_3_flash/
│   ├── llm_utils/                保留 unified_client + 5 个 adapter
│   └── utils/                    logger_utils, image_utils, env_utils, api_utils, run_logger
│
├── local_engine/                 （原 engineering_agent/local_engine 精简，**保留 Windows VM 全套**）
│   ├── main.py
│   ├── logging_config.py
│   ├── local_engine.spec         ★ 保留（PyInstaller for VM）
│   ├── api/v1/{computer, system, router}.py
│   ├── controllers/computer_use/
│   │   ├── controller.py
│   │   ├── handlers.py
│   │   ├── GUI_INTERFACE.md
│   │   └── win_executor/          ★ Windows 自动化核心，全部保留
│   │       ├── app.py
│   │       ├── core/{dependencies, models}.py
│   │       └── handlers/{mouse, keyboard, screen, clipboard, window, filesystem, image_utils}.py
│   ├── core/{base, registry, router, models}.py
│   ├── shared/types.py
│   ├── build_scripts/             ★ 保留（打包 .exe 给 VM）
│   │   ├── build_nuitka.py
│   │   ├── BUILD_README.md
│   │   ├── scripts/{checks, config, deployer, nuitka_builder, release, utils}.py
│   │   └── specs/local_engine.spec
│   └── scripts/                   ★ 保留
│       ├── check_vm_task.ps1
│       ├── service_wrapper.py
│       └── stop_services.py
│
├── frontend/                     （原 engineering_agent/frontend 精简，**保留 VM/Hyper-V 基础设施**）
│   ├── package.json
│   ├── pnpm-lock.yaml
│   ├── electron-builder.json
│   ├── vite.config.ts / tailwind.config.ts / tsconfig.json
│   ├── electron/
│   │   ├── main.ts               裁剪至 ~1700 行（仅保留 VM/local_engine/window IPC）
│   │   ├── preload.ts            ~250 行
│   │   ├── vncProxy.ts
│   │   └── services/
│   │       ├── vmInstaller.ts            ★ 全保留
│   │       ├── serviceDeployer.ts        ★ 全保留
│   │       ├── vmShareManager.ts         ★ 全保留
│   │       ├── localEngineManager.ts     ★ 全保留
│   │       ├── computerConfigParser.ts   ★ 保留（精简）
│   │       └── computerPoolManager.ts    保留（精简至 ~120 行）
│   ├── public/
│   ├── resources/services/local_engine/  ★ 打包后存 local_engine.exe 的位置
│   └── src/
│       ├── App.tsx                       1 个 Route
│       ├── main.tsx
│       ├── pages/BenchmarkRunnerPage.tsx ★ 新增
│       ├── features/
│       │   ├── benchmark/                ★ 新增（BenchmarkRunner / TaskInput / ModelSelector / TrajectoryView）
│       │   ├── workspace/screen-viewer/  ★ 全保留（VNC + VM 自动连接）
│       │   ├── workspace/hooks/useAgentStatus.ts
│       │   └── chat/                     仅保留 CUACard / MessageList / CardRenderer / StatusIcons / ImagePreviewModal / Header + 极简 useChat + eventHandler + guiHandler
│       ├── components/{AlertDialog, InfoDialog, DropdownMenu, PageTransition}.tsx
│       ├── types/computer.ts
│       ├── i18n/                         可选保留（多语言）
│       └── shared/                       保留必要工具
│
└── scripts/
    ├── run_benchmark.py          ★ 新增 CLI
    ├── start_dev.bat             Windows 一键启动（agent + local_engine + frontend）
    ├── start_local_engine.bat    保留
    └── start_computer_server.bat 保留（如有用）
```

---

## 8. 依赖管理

### 8.1 Python — `pyproject.toml + uv`

```toml
[project]
name = "osworld-bench-win"
requires-python = ">=3.11,<3.13"
dependencies = [
  # FastAPI / Agent
  "fastapi>=0.110",
  "uvicorn>=0.29",
  "pydantic>=2.6",
  "httpx>=0.27",
  "aiohttp>=3.9",
  "loguru>=0.7",
  "pyyaml>=6.0",
  # LLM SDKs（6 个 mm_agent 一并装齐）
  "openai>=1.40",
  "anthropic>=0.31",
  "google-genai>=0.3",        # gemini 3 flash
  "dashscope>=1.20",          # qwen3vl
  "volcengine-python-sdk",    # doubao for UITars 1.5  (可选)
  # 图像
  "pillow>=10",
  "mss>=9",
  # local_engine (Windows only)
  "pynput>=1.7",
  "pyautogui>=0.9",
  "pyscreeze>=0.1",
  "pywin32>=306; sys_platform == 'win32'",
  "pyperclip>=1.8",
]

[tool.uv.workspace]
members = ["agent", "local_engine"]
```

**已删的 deps：** supabase, redis, boto3, langchain*, fastapi-users, python-jose, passlib, qdrant-client, sentence-transformers, ...

### 8.2 JS — pnpm（沿用）

**已删的 deps：** `@supabase/supabase-js`、`reactflow` / `dagre`、`@dnd-kit/*`、所有 chart / 编辑器 / 录屏依赖。

---

## 9. 分步实施路线（建议合并执行）

| Phase | 内容 | 风险 |
|---|---|---|
| **P1** | 纯删除阶段：删 AI_Run 的 workflow/runtime/events/database/skills/logic_nodes/非 gui_v3 functional_nodes；删 backend/；删 local_engine 中非 computer_use 控制器；删 frontend 的 workflow/auth/file-explorer/skills 等；删 win_executor 之外的所有 OS 控制 | 低（只删，仓库仍可编译但功能不全） |
| **P2** | 重写 agent 入口：新建 `agent/api.py`、`agent/loop.py`、`agent/local_engine_client.py`；裁剪 `gui_v3/agent.py` 至仅 BENCHMARK 分支；裁剪 `gui_v3/models.py` 去掉 frontend transformer 残留 | 中（核心循环要测） |
| **P3** | local_engine 收尾：精简 `main.py` 注册表、`core/router.py`、`api/v1/__init__.py`；保留 `build_scripts` / `local_engine.spec` 不动 | 低 |
| **P4** | frontend 收尾：删除 WorkspacePage / pages 旧路由，新建 BenchmarkRunnerPage + features/benchmark；电视 main.ts 裁至 ~1700 行（保留 VM IPC） | 中（IPC 接口要逐个比对） |
| **P5** | uv + pyproject.toml + README + 一键启动 .bat | 低 |
| **P6** | 端到端验证：在 1 个 Hyper-V VM 上跑通 Claude 4.6 Opus 完成一个 OSWorld-style 任务 | — |

---

## 10. 规模预估

| 模块 | 现状 LOC（Py+TS，不含 deps） | 精简后 LOC | 缩减 |
|---|---:|---:|---:|
| AI_Run | ~70,000 | ~15,000 | **-79%** |
| engineering_agent/backend | ~7,000 | 0 | **-100%** |
| engineering_agent/local_engine | ~7,400 | ~5,500 | -26%（保留 Windows VM 全套） |
| engineering_agent/frontend | ~80,000 | ~18,000 | -78% |
| **合计** | **~164,400** | **~38,500** | **-77%** |

保留 OSWorld-style Windows VM 评测端到端所需的全部能力，包括 Hyper-V VM 安装 / 部署 / VNC / Z: 盘共享 / 6 个 mm_agent / 单任务循环 / 调试用前端。

---

## 11. 最终决策（用户 5/12 已确认）

### 决策 1：评估器（Evaluator）采用 VLM 判断，**先预留接口**

- 在 `agent/` 下新增 `evaluator/` 子模块，定义抽象基类与协议，**实现稍后由用户提供**。
- 我会先把"任务跑完 → 收集 trajectory → 调 evaluator"这条链路接通，evaluator 走 stub 实现（始终返回 `inconclusive`，并把 trajectory + 最终截屏完整传入），以便用户后续在不改 loop 的前提下挂上真实 VLM 评判。

```
agent/evaluator/
├── __init__.py
├── base.py               BaseEvaluator 抽象类 + EvaluationResult dataclass
├── stub_evaluator.py     占位实现：返回 inconclusive
└── vlm_evaluator.py      ★ 预留空壳，由用户后续实现
```

```python
# agent/evaluator/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

@dataclass
class EvaluationResult:
    success: bool                          # True / False / inconclusive 时为 None
    score: Optional[float] = None          # 0.0 ~ 1.0
    reasoning: str = ""                    # VLM 给出的判断依据
    raw_response: Optional[dict] = None

class BaseEvaluator(ABC):
    """所有任务评估器的抽象基类。VLM 评估器后续继承此类实现。"""

    @abstractmethod
    async def evaluate(
        self,
        task_instruction: str,
        trajectory: "Trajectory",                # 全部步骤的 screenshot + reasoning + actions
        final_screenshot_path: str,
        task_config: Optional[dict] = None,      # 任务自带的评估提示（可选）
    ) -> EvaluationResult: ...
```

```python
# agent/loop.py 末尾：
result = await evaluator.evaluate(
    task_instruction=instruction,
    trajectory=trajectory,
    final_screenshot_path=trajectory.steps[-1].screenshot_path,
    task_config=task_config,
)
trajectory.evaluation = result
return trajectory
```

`scripts/run_benchmark.py` 与 frontend `BenchmarkRunner` 都通过 CLI / API 注入 evaluator 实例，**默认 stub**，用户加入 VLM 评估代码后只需替换 `--evaluator` 参数即可。

任务输入格式同样**预留**：先支持最简的 `{"instruction": "...", "vm_snapshot": "<name>", "initial_files": []}` 三字段 YAML / JSON；OSWorld-style 复杂格式后续按需扩展。

### 决策 2：保留 **computerPoolManager 精简版**

- 维持 "This PC + 多个 VM" 的多 computer 模型，但删除剩余冗余：
  - 删除 `computerStateManager.ts`（session 绑定、状态持久化）— 改成进程内内存 cache
  - 删除 `computerServerManager.ts`（port 8080 的旧 computer_server）— 已被 local_engine 替代
  - 删除 status TTL cache 复杂逻辑、status diff 推送、轮询消息
- `computerPoolManager.ts` 从 339 行 → **~150 行**：仅保留 `loadConfig()` / `saveConfig()` / `listComputers()` / `getComputerWithStatus()` 4 个对外接口。
- `computerConfigParser.ts` 全保留（解析 `~/.useit/computers` 配置文件）。
- 配置示例（用户可直接编辑）：

```yaml
# ~/.useit/computers
- id: this-pc
  name: This PC
  type: thispc

- id: bench-vm-1
  name: UseIt-Dev-VM
  type: hyperv
  vmName: UseIt-Dev-VM
  port: 8324

- id: bench-vm-2
  name: UseIt-Bench-VM-2
  type: hyperv
  vmName: UseIt-Bench-VM-2
  port: 8324
```

- BenchmarkRunner 顶栏会有一个简单的 Computer dropdown（选当前评测目标），切换后 `agent/api.py` 用对应 IP 重新建 `LocalEngineClient`。

---

## 12. 下一步（待用户启动）

方案已最终敲定，可启动 Phase 1（删代码）。

- 一次性把 P1 全部删除推一个 PR（动作纯删，diff 巨大但风险最低）；
- P2 / P3 / P4 / P5 / P6 各推一个 PR，便于逐步 review。

请确认是否现在开始 Phase 1？若有任何最后调整也欢迎提出。
