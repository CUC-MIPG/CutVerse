# Excel action_type 接入 `ActionTypeDispatcher`（设计文档，仅方案不落代码）

## 背景

在 AI_Run 里，`computer-use` 节点支持通过 `node.data.action_type` 做二级分发（`gui/autocad/excel/word`）。

目前：

- `useit_ai_run/node_handler/functional_nodes/computer_use/action_type_dispatcher.py` 里已经注册了 `ActionType.EXCEL`，但 `_handle_excel()` **仍然回退到 GUI handler**。
- `useit_ai_run/loop/useit_loop_async_langchain.py` 当前也 **没有真正使用 dispatcher**，而是直接调用 `computer_use_node_inference_streaming(...)` 并把 `action_type` 作为参数传入（见注释“未来可以分发到不同处理器”）。

你现在已经把 Excel 节点的 **后端 planning** 放在：

- `useit_ai_run/node_handler/functional_nodes/computer_use/excel/`
  - `planner.py`：planning（LLM：解析指令 + 生成脚本）
  - `context.py`：snapshot 压缩（后端不读 Excel 文件）

目标：把这个 Excel planning 组件 **接到 dispatcher 上**，让 `action_type=excel` 的 computer-use 节点能走 Excel handler。

> 本文档仅描述接入方式与数据/事件契约，不在本次提交实现代码。

---

## 目标运行时流程（你描述的 Excel Node）

### 高层闭环

- **输入 = node 固定信息 + 前端运行时信息**  
  - 固定信息来自 workflow graph 的 `node_dict.data.*`
  - 运行时信息来自前端采集的 Excel 内容（`SheetSnapshot`）
- **后端（本文件夹）做 planning**
  - `SheetSnapshot + user_instruction (+ node config)` → `operation_intent + generated_code`
- **后端把 planning 结果发回前端**
  - 前端执行代码操作 Excel（并把执行结果/新 snapshot 回传）
- **后端收到执行结果后更新节点完成状态**

这意味着 Excel 节点天然是一个 **至少两阶段**的节点：

1. planning 阶段：产出待执行脚本（节点可能尚未完成）
2. execution 阶段：前端执行并回传结果（节点完成或进入 retry）

---

## CUA 工作流程中的 Excel 节点事件流设计

### Excel 节点在 CUA Workflow 中的输出格式

Excel 节点作为非 GUI 节点，需要与标准 CUA 工作流程保持一致。以下是推荐的事件输出序列：

#### 第 1 步：CUA 步骤开始
```python
yield {"type": "cua_start", "cuaId": "cua_2", "step": 2, "title": "Excel 数据处理", "screenshotIndex": 0}
```

#### 第 2 步：Planning 思考过程（流式输出）
```python
# Planner 分析用户意图和Excel上下文
yield {"type": "cua_delta", "cuaId": "cua_2", "reasoning": "分析 Excel 文件结构，检测到销售数据表格", "kind": "planner"}
yield {"type": "cua_delta", "cuaId": "cua_2", "reasoning": "用户需要生成月度销售趋势图表", "kind": "planner"} 
yield {"type": "cua_delta", "cuaId": "cua_2", "reasoning": "将使用 PowerShell Excel COM 对象来处理数据", "kind": "planner"}
```

#### 第 3 步：Actor 执行代码生成
```python
yield {
    "type": "cua_update",
    "cuaId": "cua_2", 
    "content": {
        "type": "code",
        "metadata": {
            "tool_name": "excel",
            "config": {
                "language": "powershell",
                "execution_mode": "local",
                "sheet_name": "SalesData",
                "table_range": "A1:F360"
            },
            "execution": {
                "code": "$excel = New-Object -ComObject Excel.Application\n$workbook = $excel.Workbooks.Open('C:\\Reports\\sales_data.xlsx')\n$worksheet = $workbook.Sheets['SalesData']\n# 生成图表代码...\n$excel.Quit()",
                "timeout": 120,
                "retry_count": 0,
                "validation_rules": ["check_file_exists", "validate_chart_output"]
            },
            "result": {
                "status": "pending", // 初始状态为 pending，等待前端执行
                "output": "",
                "generated_files": [],
                "execution_time": 0,
                "side_effects": []
            }
        }
    },
    "kind": "actor"
}
```

#### 第 4 步：执行完成后更新结果
```python
# 前端执行完成后，后端更新result状态
yield {
    "type": "cua_update", 
    "cuaId": "cua_2",
    "content": {
        "type": "code",
        "metadata": {
            "tool_name": "excel",
            "result": {
                "status": "success",
                "output": "图表已生成并保存至 C:\\Reports\\chart.png",
                "generated_files": ["C:\\Reports\\chart.png", "C:\\Reports\\summary.xlsx"],
                "execution_time": 45.2,
                "side_effects": ["modified_worksheet", "created_chart"]
            }
        }
    },
    "kind": "actor"
}
```

#### 第 5 步：CUA 步骤完成
```python
yield {"type": "cua_end", "cuaId": "cua_2", "status": "completed", "title": "Excel 数据处理完成", "action": {"type": "excel_operation", "files_generated": 2}}
```

### Metadata 字段规范

为保持可扩展性，metadata 结构设计如下：

- **tool_name**: 工具标识 (`excel|word|powerpoint|autocad`)
- **config**: 工具特定配置
  - `language`: 执行语言 (`powershell|python|vba`)
  - `execution_mode`: 执行模式 (`local|remote|sandbox`)
  - `sheet_name`, `table_range` 等 Excel 特定参数
- **execution**: 执行相关信息
  - `code`: 生成的可执行代码
  - `timeout`: 超时时间（秒）
  - `retry_count`: 重试次数
  - `validation_rules`: 验证规则列表
- **result**: 执行结果（支持状态更新）
  - `status`: 执行状态 (`pending|success|failed|retry`)
  - `output`: 执行输出信息
  - `generated_files`: 生成的文件路径列表
  - `execution_time`: 执行耗时（秒）
  - `side_effects`: 副作用记录

---

## 接入点 1：在 `ActionTypeDispatcher` 挂载 Excel handler

### 需要做的改变（未来要落代码的地方）

文件：`useit_ai_run/node_handler/functional_nodes/computer_use/action_type_dispatcher.py`

将 `_handle_excel()` 从“fallback 到 GUI”改为：

- import Excel 专用 handler（建议在本目录新增一个对外入口，例如 `excel/handler.py` 或在 `excel/planner.py` 中新增 async wrapper）
- `async for event in excel_handler_streaming(**kwargs): yield event`

**建议的导入路径（示例）**

- `from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import excel_node_inference_streaming`

> 注意：dispatcher 的 handler 约束是 **AsyncGenerator[dict]**，所以需要一个 async generator 入口；当前 `excel/planner.py::plan_excel_sheet()` 是同步函数，后续要用 async wrapper 包一下（本文档只定义形态）。

---

## 接入点 2：让 loop 实际使用 dispatcher（推荐）

只改 dispatcher 还不够：因为 `useit_loop_async_langchain.py` 目前并不调用 dispatcher。

### 推荐改法（未来落代码）

在 `useit_ai_run/loop/useit_loop_async_langchain.py` 的 computer-use 分支里：

- 用 `dispatch_by_action_type(node_dict=current_node_dict, **kwargs...)`
  替代直接调用 `computer_use_node_inference_streaming(...)`

这样 action_type 的二级分发逻辑就统一收敛在 `ActionTypeDispatcher` 中。

---

## Excel handler 的输入契约（从 dispatcher 接收到的 kwargs）

dispatcher 的 `dispatch()` 会把 loop 传来的参数原样透传，所以 Excel handler 建议支持以下 key（与 `computer_use_node_inference_streaming` 对齐）：

- **流程上下文**
  - `flow_processor`
  - `active_node_id`
  - `current_node_dict`
  - `current_node_state`
  - `current_node_type`（通常为 `"computer-use"`）
- **会话上下文**
  - `task_id`
  - `query`（整体任务 query）
  - `action_history`
  - `log_folder`
  - `history_md`
- **前端/环境数据**
  - `uia_data`（建议在这里承载 Excel snapshot，见下文）
  - `screenshot_path`（Excel node 可以不用，但保留兼容）
- **模型与 key**
  - `planner_model`
  - `planner_api_keys`
- **action_type**
  - `action_type`（Enum 或 string）

---

## Excel Node 的 node.data（workflow graph 固定信息）建议

为了让 planning 可控且可复现，建议 Excel computer-use 节点的数据结构至少包含：

- **基础字段**
  - `type`: `"computer-use"`
  - `action_type`: `"excel"`
  - `title` / `description`：给 human 可读的节点说明
- **Excel 目标**
  - `excel_path`: string（或占位符，最终由前端补全）
  - `sheet_name`: string
  - `table_range`: string|null（如 `"1:360" / "A:F" / "A1:F360"`）
- **Planning 配置**
  - `user_instruction`: string（也可以放在 `description`，但建议显式字段）
  - `language`: `"PowerShell" | "Python"`（默认 PowerShell）
  - `llm_model`: string（如 `"gpt-5.1"`）
  - `max_context_tokens`: int（默认 8000）

> 如果你希望 Excel node 的指令来自上游节点输出，也可以把 `user_instruction` 留空，由 `current_state` 或运行时参数注入；但 handler 需要定义优先级。

---

## 前端运行时信息（SheetSnapshot）的承载方式

Excel planning 后端不读文件，因此需要前端把 sheet 内容（或其摘要）传回后端。

在当前 AI_Run 的函数签名里，最容易复用的是 `uia_data`（本来用于 UIA 解析数据），建议约定：

- `uia_data["excel_snapshot"] = SheetSnapshot(dict)`

`SheetSnapshot` 的 dict 结构建议与本目录 `context.py` / `planner.py` 对齐：

- `excel_path`: string
- `sheet_name`: string
- `dimensions`: `{ "rows": int, "cols": int }`
- `merged_cells`: `string[]`
- `data`: `CellData[]`

`CellData`：

- `row`: int
- `col`: string
- `col_idx`: int
- `value`: any（建议前端先转 JSON-safe）
- `formula`: string|null
- `data_type`: string
- `is_merged`: bool

---

## Excel handler 的输出契约（事件流）

为了与 `useit_loop_async_langchain.py` 的现有推进逻辑兼容，Excel handler 最关键的是最终要产出：

- 一个 `type == "node_complete"` 的事件
- 并在 `event["content"]["vlm_plan"]` 中包含 `is_node_completed` 字段

### 推荐的事件类型（最小集合）

- **`status`**：纯文本状态提示（现有系统已广泛使用）
- **`excel_planning_result`**：Excel planning 的结构化输出（建议新增）
  - `content.operation_intent`
  - `content.generated_code`
  - `content.language`
  - `content.warnings`
- **`tool_call`**（可选，但强烈建议沿用）：把“需要前端执行”的动作以 tool_call 方式表达
  - 例如：`action.type = "excel_execute_code"`，payload 包含 `generated_code/language/excel_path/sheet_name`
- **`node_complete`**：供 loop 推进使用

### `vlm_plan` 的建议形态（兼容 FlowProcessor）

Excel handler 在 `node_complete.content.vlm_plan` 中建议包含：

- `is_node_completed`: bool
- `Observation`: string（planning/执行结果摘要）
- `Reasoning`: string（为何这么改）
- `Action`: string（本轮产出的动作摘要，例如“已生成脚本，等待前端执行”）
- `node_completion_summary`: string（节点完成时的总结）
- `token_usage`: dict（如果可得）
- `excel_planning`: object（把 planning result 挂在这里，便于落盘/审计）

> 关键点：`useit_loop_async_langchain.py` 目前用 `handler_result = content.get("vlm_plan", {})` 并读取 `is_node_completed`。因此最小需要该字段存在。

---

## Excel Node 的状态机建议（两阶段）

为了符合“后端 planning → 前端执行 → 回传”的模式，建议 Excel handler 使用 `current_node_state` 维护以下状态：

- `excel_snapshot`：最近一次用于 planning 的 snapshot（可选）
- `planning_result`：最近一次 planning 输出（operation_intent / generated_code / warnings）
- `execution_requested`: bool（是否已发出执行请求）
- `execution_result`: object|null（前端执行回传）

### 典型两轮执行（示例）

**第 1 轮（planning）**

- 如果 `execution_result` 不存在：
  - 读取 `uia_data["excel_snapshot"]`
  - 从 `current_node_dict.data` 取 `user_instruction/sheet_name/...`
  - 调用本目录 `planner.py` 产出 `generated_code`
  - yield `excel_planning_result`
  - yield `tool_call`（请求前端执行）
  - yield `node_complete` 且 `vlm_plan.is_node_completed = False`

**第 2 轮（execution 回传后）**

- 如果 `current_node_state.execution_result` 已存在且成功：
  - yield `node_complete` 且 `vlm_plan.is_node_completed = True`
- 如果失败：
  - 可选择重新 planning（根据错误信息修正），或触发 human-in-the-loop（取决于你后续策略）

---

## “接到 dispatcher 上”的最小改动清单（后续实现时）

- **在 `excel/` 增加一个 async generator 入口**
  - 例如：`excel/handler.py::excel_node_inference_streaming(...)`
  - 内部调用本目录 `planner.py::plan_excel_sheet(...)`
- **修改 `action_type_dispatcher.py::_handle_excel()`**
  - 不再 fallback
  - 直接 `yield from`（async for）Excel handler
- **修改 `useit_loop_async_langchain.py` 的 computer-use 分支（推荐）**
  - 改为通过 `dispatch_by_action_type(...)` 来分发
  - 这样 Excel/AutoCAD/Word 的扩展点一致

---

## 兼容性注意事项

### CUA 事件流兼容性

- **双重事件流支持**：Excel handler 需要同时支持：
  1. **传统事件流**：`status`, `excel_planning_result`, `tool_call`, `node_complete` 
  2. **CUA 事件流**：`cua_start`, `cua_delta`, `cua_update`, `cua_end`
- **ActionTypeDispatcher 适配**：dispatcher 需要能够识别并正确路由包含 `metadata.tool_name="excel"` 的 CUA 事件
- **事件序列保证**：无论使用哪种事件流，最终都必须产出 `node_complete` 事件用于流程推进

### 系统兼容性

- **事件兼容**：务必保证最终会 yield `node_complete`，且 `content.vlm_plan.is_node_completed` 存在。
- **CUA metadata 解析**：前端需要能够解析新的 `metadata` 结构，从 `metadata.execution.code` 中提取可执行代码
- **状态同步**：`metadata.result` 字段支持后端状态更新，前端执行完成后需要通过适当机制回传结果
- **token_usage**：当前本目录 `planner.py` 暂未汇总 token 使用；后续如要计费/统计，需要让底层 LLM 调用返回 token 并向上汇总。
- **Linux 执行**：执行侧在前端；但若前端仍复用 `excel_executor/core/executor.py`，其 PowerShell 执行器默认 `powershell.exe`，在 Linux 环境要替换为 `pwsh` 或其它执行策略。

### ActionTypeDispatcher.py 修改要点

为支持新的 CUA 事件流，`_handle_excel()` 方法需要：

```python
async def _handle_excel(self, **kwargs) -> AsyncGenerator[dict, None]:
    """处理 Excel 类型的 computer-use 节点，支持 CUA 事件流"""
    
    # 导入 Excel CUA handler
    from .excel.handler import excel_cua_node_inference_streaming
    
    # 直接委托给 Excel CUA handler，支持新的事件格式
    async for event in excel_cua_node_inference_streaming(**kwargs):
        yield event
```

新的 handler 需要能够：
1. 解析 `uia_data["excel_snapshot"]` 获取 Excel 上下文
2. 生成符合 CUA 规范的 `cua_start`, `cua_delta`, `cua_update`, `cua_end` 事件序列  
3. 在 `cua_update` 事件中包含正确格式的 `metadata` 结构
4. 确保最终产出的 `node_complete` 事件包含必要的 `vlm_plan` 字段

---

## 前端集成方案：Excel 节点与 Engineering Agent 交互

### 背景与目标

当前系统架构：
- **AI_Run**: 后端 CUA planning，生成 Excel 自动化脚本
- **Engineering Agent**: 前端执行环境，包含 Excel 操作能力
- **Interaction Manager**: 异步交互管理器，处理前后端通信
- **AI_Run_Client**: HTTP 客户端，调用 AI_Run 服务

### 集成架构设计

```
┌─────────────────────┐    ┌───────────────────────────┐    ┌─────────────────────┐
│   Engineering      │    │     AI_Run Service        │    │   Local Engine      │
│   Agent Backend     │    │  (Excel CUA Handler)     │    │  Excel Frontend     │
└─────────────────────┘    └───────────────────────────┘    └─────────────────────┘
          │                              │                              │
          │ 1. Request Excel Planning    │                              │
          ├─────────────────────────────►│                              │
          │                              │                              │
          │ 2. Request Sheet Snapshot    │                              │
          │◄─────────────────────────────┤                              │
          │                              │                              │
          │ 3. Get Sheet Data           │                              │
          ├──────────────────────────────┼─────────────────────────────►│
          │                              │                              │
          │ 4. Return Snapshot          │                              │
          │◄─────────────────────────────┼──────────────────────────────┤
          │                              │                              │
          │ 5. Send Snapshot + Planning │                              │
          ├─────────────────────────────►│                              │
          │                              │                              │
          │ 6. Return Generated Code    │                              │
          │◄─────────────────────────────┤                              │
          │                              │                              │
          │ 7. Execute Code             │                              │
          ├──────────────────────────────┼─────────────────────────────►│
          │                              │                              │
          │ 8. Return Execution Result  │                              │
          │◄─────────────────────────────┼──────────────────────────────┤
          │                              │                              │
          │ 9. Update Planning Status   │                              │
          ├─────────────────────────────►│                              │
```

### 实现细节

#### 1. Engineering Agent 后端修改

在 `engineering_agent/backend/app/services/workflow/` 中新增 Excel 集成模块：

##### 1.1 Excel 服务集成器 (excel_service_integrator.py)

```python
"""
Excel 服务集成器 - 协调 AI_Run 和 Local Engine 的 Excel 操作
"""

import asyncio
import uuid
from typing import Dict, Any, Optional, AsyncGenerator
import logging

from .ai_run_client import AIRunClient, CUAEventConverter
from .interaction_manager import WorkflowInteractionManager

logger = logging.getLogger(__name__)


class ExcelServiceIntegrator:
    """Excel 服务集成器"""
    
    def __init__(
        self,
        ai_run_client: AIRunClient,
        interaction_manager: WorkflowInteractionManager
    ):
        self.ai_run_client = ai_run_client
        self.interaction_manager = interaction_manager
    
    async def process_excel_instruction(
        self,
        instruction: str,
        excel_path: str,
        sheet_name: str = "Sheet1",
        table_range: Optional[str] = None,
        language: str = "PowerShell",
        task_id: Optional[str] = None,
        workflow_id: Optional[str] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理 Excel 指令的完整流程
        
        1. 获取 Excel 快照数据
        2. 调用 AI_Run 进行 planning
        3. 执行生成的代码
        4. 返回执行结果
        """
        
        # Step 1: 请求前端获取 Excel 快照
        snapshot_request_id = f"excel_snapshot_{uuid.uuid4().hex[:8]}"
        
        yield {
            "type": "client_request",
            "requestId": snapshot_request_id,
            "action": "get_excel_snapshot",
            "params": {
                "excel_path": excel_path,
                "sheet_name": sheet_name,
                "table_range": table_range,
                "include_formulas": True
            }
        }
        
        # 等待快照数据
        try:
            snapshot_data = await self.interaction_manager.wait_for_result(
                snapshot_request_id, timeout=30.0
            )
        except asyncio.TimeoutError:
            yield {
                "type": "error",
                "content": "获取 Excel 快照超时"
            }
            return
        
        # Step 2: 构造 AI_Run 请求
        uia_data = {
            "excel_snapshot": snapshot_data,
            "action_type": "excel"
        }
        
        # 调用 AI_Run 进行 planning
        planning_completed = False
        generated_code = None
        operation_intent = None
        
        async for event in self.ai_run_client.stream_computer_use_action(
            instruction=instruction,
            uia_data=uia_data,
            task_id=task_id,
            workflow_id=workflow_id
        ):
            # 转换事件格式
            converted_event = CUAEventConverter.convert_to_engineering_format(event)
            yield converted_event
            
            # 检查是否有代码生成事件
            if event.get("type") == "cua_update" and event.get("kind") == "actor":
                content = event.get("content", {})
                metadata = content.get("metadata", {})
                if metadata.get("tool_name") == "excel":
                    execution_info = metadata.get("execution", {})
                    generated_code = execution_info.get("code")
                    
                    config_info = metadata.get("config", {})
                    language = config_info.get("language", language)
                    
            # 检查是否有 tool_call 执行请求
            elif event.get("type") == "tool_call":
                action = event.get("content", {}).get("action", {})
                if action.get("type") == "excel_execute_code":
                    payload = action.get("payload", {})
                    generated_code = payload.get("generated_code")
                    language = payload.get("language", language)
                    operation_intent = payload.get("operation_intent")
                    
                    # 开始执行阶段
                    if generated_code:
                        yield from self._execute_excel_code(
                            code=generated_code,
                            language=language,
                            excel_path=excel_path,
                            operation_intent=operation_intent,
                            task_id=task_id
                        )
                        planning_completed = True
            
            # 检查节点是否完成 planning 阶段
            elif event.get("type") == "node_complete":
                vlm_plan = event.get("content", {}).get("vlm_plan", {})
                is_completed = vlm_plan.get("is_node_completed", False)
                
                if not is_completed and not planning_completed:
                    # Planning 阶段完成，等待执行
                    continue
                elif is_completed:
                    # 整个节点已完成
                    break
    
    async def _execute_excel_code(
        self,
        code: str,
        language: str,
        excel_path: str,
        operation_intent: Optional[Dict],
        task_id: Optional[str]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """执行 Excel 代码"""
        
        # Step 3: 请求前端执行代码
        execution_request_id = f"excel_execute_{uuid.uuid4().hex[:8]}"
        
        yield {
            "type": "client_request",
            "requestId": execution_request_id,
            "action": "execute_excel_code",
            "params": {
                "code": code,
                "language": language,
                "excel_path": excel_path,
                "timeout": 120,
                "operation_intent": operation_intent
            }
        }
        
        # 等待执行结果
        try:
            execution_result = await self.interaction_manager.wait_for_result(
                execution_request_id, timeout=150.0
            )
            
            # 发送执行结果事件
            yield {
                "type": "excel_execution_result",
                "content": {
                    "success": execution_result.get("success", False),
                    "output": execution_result.get("output", ""),
                    "error": execution_result.get("error", ""),
                    "execution_time": execution_result.get("execution_time", 0),
                    "generated_files": execution_result.get("generated_files", []),
                    "workspace_dir": execution_result.get("workspace_dir", "")
                }
            }
            
            # Step 4: 将执行结果回传给 AI_Run（更新节点状态）
            if execution_result.get("success"):
                yield {
                    "type": "excel_completed",
                    "content": {
                        "message": "Excel 操作成功完成",
                        "files_generated": len(execution_result.get("generated_files", [])),
                        "execution_time": execution_result.get("execution_time", 0)
                    }
                }
            else:
                yield {
                    "type": "excel_failed", 
                    "content": {
                        "message": f"Excel 操作失败: {execution_result.get('error', '未知错误')}",
                        "error_details": execution_result.get("error", "")
                    }
                }
                
        except asyncio.TimeoutError:
            yield {
                "type": "error",
                "content": "Excel 代码执行超时"
            }
```

##### 1.2 前端消息处理器 (frontend_message_handler.py)

```python
"""
前端消息处理器 - 处理来自 Local Engine 的消息
"""

from typing import Dict, Any, Optional
import logging
import sys
import os

# 添加 Local Engine 路径
sys.path.append(os.path.join(os.path.dirname(__file__), "../../../../../local_engine"))

from .interaction_manager import WorkflowInteractionManager

logger = logging.getLogger(__name__)


class FrontendMessageHandler:
    """前端消息处理器"""
    
    def __init__(self, interaction_manager: WorkflowInteractionManager):
        self.interaction_manager = interaction_manager
    
    def handle_client_response(self, request_id: str, action: str, result: Dict[str, Any]) -> bool:
        """
        处理客户端响应
        
        Args:
            request_id: 请求ID
            action: 动作类型
            result: 返回结果
            
        Returns:
            bool: 是否成功处理
        """
        
        try:
            if action == "get_excel_snapshot":
                # 处理 Excel 快照响应
                snapshot_result = self._process_excel_snapshot_response(result)
                return self.interaction_manager.submit_result(request_id, snapshot_result)
            
            elif action == "execute_excel_code":
                # 处理 Excel 代码执行响应
                execution_result = self._process_excel_execution_response(result)
                return self.interaction_manager.submit_result(request_id, execution_result)
            
            else:
                logger.warning(f"未知的客户端动作类型: {action}")
                return False
                
        except Exception as e:
            logger.error(f"处理客户端响应失败: {e}")
            # 提交错误结果
            error_result = {
                "success": False,
                "error": str(e),
                "action": action
            }
            return self.interaction_manager.submit_result(request_id, error_result)
    
    def _process_excel_snapshot_response(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """处理 Excel 快照响应"""
        
        if not result.get("success", False):
            raise Exception(f"获取 Excel 快照失败: {result.get('error', '未知错误')}")
        
        snapshot_data = result.get("snapshot")
        if not snapshot_data:
            raise Exception("快照数据为空")
        
        # 验证快照数据结构
        required_fields = ["excel_path", "sheet_name", "dimensions", "data"]
        for field in required_fields:
            if field not in snapshot_data:
                raise Exception(f"快照数据缺少必需字段: {field}")
        
        return snapshot_data
    
    def _process_excel_execution_response(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """处理 Excel 代码执行响应"""
        
        return {
            "success": result.get("success", False),
            "output": result.get("output", ""),
            "error": result.get("error", ""),
            "execution_time": result.get("execution_time", 0),
            "generated_files": result.get("generated_files", []),
            "workspace_dir": result.get("workspace_dir", "")
        }
```

#### 2. Local Engine 前端适配

##### 2.1 Excel 节点前端适配器 (excel_frontend_adapter.py)

```python
"""
Excel 前端适配器 - 连接 Engineering Agent 和 Local Engine Excel 功能
"""

import asyncio
import json
from typing import Dict, Any, Optional, Union
from pathlib import Path
import logging

# 导入现有的 Excel 前端功能
try:
    from controllers.excel.excel_node_frontend.snapshot import build_sheet_snapshot
    from controllers.excel.excel_node_frontend.runtime import execute_generated_code, open_excel_window
except ImportError:
    # 如果导入失败，提供占位符函数
    def build_sheet_snapshot(**kwargs):
        raise NotImplementedError("Excel frontend not available")
    
    def execute_generated_code(**kwargs):
        raise NotImplementedError("Excel frontend not available")
        
    def open_excel_window(**kwargs):
        raise NotImplementedError("Excel frontend not available")

logger = logging.getLogger(__name__)


class ExcelFrontendAdapter:
    """Excel 前端适配器"""
    
    def __init__(self, workspace_dir: Optional[str] = None):
        self.workspace_dir = Path(workspace_dir) if workspace_dir else Path.cwd() / "excel_workspace"
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
    
    async def handle_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理来自 Engineering Agent 的消息
        
        Args:
            message: 包含 action 和 params 的消息
            
        Returns:
            Dict[str, Any]: 处理结果
        """
        
        action = message.get("action")
        params = message.get("params", {})
        request_id = message.get("requestId")
        
        logger.info(f"处理 Excel 前端消息: {action}, requestId: {request_id}")
        
        try:
            if action == "get_excel_snapshot":
                result = await self._get_excel_snapshot(params)
            elif action == "execute_excel_code":
                result = await self._execute_excel_code(params)
            elif action == "open_excel_window":
                result = await self._open_excel_window(params)
            else:
                raise ValueError(f"不支持的动作类型: {action}")
            
            return {
                "success": True,
                "action": action,
                "requestId": request_id,
                **result
            }
            
        except Exception as e:
            logger.error(f"处理 Excel 前端消息失败: {e}")
            return {
                "success": False,
                "action": action,
                "requestId": request_id,
                "error": str(e)
            }
    
    async def _get_excel_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取 Excel 快照"""
        
        excel_path = params.get("excel_path")
        sheet_name = params.get("sheet_name", "Sheet1")
        table_range = params.get("table_range")
        include_formulas = params.get("include_formulas", True)
        include_formats = params.get("include_formats", False)
        max_rows = params.get("max_rows")
        max_cols = params.get("max_cols")
        
        if not excel_path:
            raise ValueError("excel_path 参数必须提供")
        
        # 在线程池中执行同步函数
        loop = asyncio.get_event_loop()
        snapshot = await loop.run_in_executor(
            None,
            lambda: build_sheet_snapshot(
                excel_path=excel_path,
                sheet_name=sheet_name,
                table_range=table_range,
                include_formulas=include_formulas,
                include_formats=include_formats,
                max_rows=max_rows,
                max_cols=max_cols
            )
        )
        
        return {"snapshot": snapshot}
    
    async def _execute_excel_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """执行 Excel 代码"""
        
        code = params.get("code")
        language = params.get("language", "PowerShell")
        timeout = params.get("timeout", 120)
        excel_path = params.get("excel_path", "")
        operation_intent = params.get("operation_intent", {})
        
        if not code:
            raise ValueError("code 参数必须提供")
        
        # 在代码中注入 excel_path（如果需要）
        processed_code = self._inject_excel_path(code, excel_path)
        
        # 在线程池中执行同步函数
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: execute_generated_code(
                code=processed_code,
                language=language,
                workspace_dir=self.workspace_dir,
                timeout=timeout
            )
        )
        
        # 扫描生成的文件
        generated_files = self._scan_generated_files()
        result["generated_files"] = generated_files
        
        return result
    
    async def _open_excel_window(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """打开 Excel 窗口"""
        
        excel_path = params.get("excel_path")
        if not excel_path:
            raise ValueError("excel_path 参数必须提供")
        
        # 在线程池中执行同步函数
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: open_excel_window(excel_path)
        )
        
        return {"window_result": result}
    
    def _inject_excel_path(self, code: str, excel_path: str) -> str:
        """在代码中注入实际的 Excel 文件路径"""
        
        if not excel_path or not code:
            return code
        
        # 简单的路径替换策略
        replacements = {
            "/test/sales.xlsx": excel_path,
            "/test.xlsx": excel_path,
            "placeholder.xlsx": excel_path,
            "{excel_path}": excel_path
        }
        
        processed_code = code
        for placeholder, real_path in replacements.items():
            processed_code = processed_code.replace(placeholder, real_path)
        
        return processed_code
    
    def _scan_generated_files(self) -> list:
        """扫描工作目录中生成的文件"""
        
        try:
            generated_files = []
            for file_path in self.workspace_dir.rglob("*"):
                if file_path.is_file():
                    # 检查文件是否是最近生成的（简单启发式）
                    if any(ext in file_path.suffix.lower() for ext in ['.png', '.jpg', '.jpeg', '.xlsx', '.csv', '.pdf']):
                        generated_files.append(str(file_path))
            
            return generated_files
        
        except Exception as e:
            logger.warning(f"扫描生成文件失败: {e}")
            return []
```

#### 3. 消息协议定义

##### 3.1 请求消息格式

```typescript
// 获取 Excel 快照
interface GetExcelSnapshotRequest {
    type: "client_request";
    requestId: string;
    action: "get_excel_snapshot";
    params: {
        excel_path: string;
        sheet_name?: string;
        table_range?: string;
        include_formulas?: boolean;
        include_formats?: boolean;
        max_rows?: number;
        max_cols?: number;
    };
}

// 执行 Excel 代码
interface ExecuteExcelCodeRequest {
    type: "client_request";
    requestId: string;
    action: "execute_excel_code";
    params: {
        code: string;
        language: "PowerShell" | "Python";
        excel_path?: string;
        timeout?: number;
        operation_intent?: object;
    };
}
```

##### 3.2 响应消息格式

```typescript
// Excel 快照响应
interface ExcelSnapshotResponse {
    success: boolean;
    action: "get_excel_snapshot";
    requestId: string;
    snapshot?: {
        excel_path: string;
        sheet_name: string;
        dimensions: { rows: number; cols: number };
        data: CellData[];
        merged_cells: string[];
    };
    error?: string;
}

// Excel 代码执行响应
interface ExcelExecutionResponse {
    success: boolean;
    action: "execute_excel_code";
    requestId: string;
    output?: string;
    error?: string;
    execution_time?: number;
    generated_files?: string[];
    workspace_dir?: string;
}
```

### 部署和集成步骤

1. **在 Engineering Agent 中添加 Excel 集成模块**
   - 创建 `excel_service_integrator.py`
   - 创建 `frontend_message_handler.py`
   - 在工作流服务中注册 Excel 集成器

2. **在 Local Engine 中创建前端适配器**
   - 创建 `excel_frontend_adapter.py`
   - 集成现有的 Excel 前端功能

3. **配置消息路由**
   - 在 Engineering Agent 的 WebSocket 处理中添加 Excel 消息路由
   - 确保 interaction_manager 能够正确处理 Excel 请求

4. **测试集成**
   - 创建端到端测试用例
   - 验证完整的 Excel 操作流程

### 优势总结

✅ **完整的前后端分离**: AI_Run 专注于 planning，Local Engine 专注于执行
✅ **异步交互**: 利用 interaction_manager 实现非阻塞的前后端通信  
✅ **标准化协议**: 统一的消息格式，便于扩展到其他工具
✅ **错误处理**: 完善的超时和错误处理机制
✅ **可复用性**: Excel 集成模式可以扩展到 Word、PowerPoint 等工具


