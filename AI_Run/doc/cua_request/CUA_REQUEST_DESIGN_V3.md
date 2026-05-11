# CUA Request 设计方案 v3（完善版）

> 基于现有代码结构的详细设计方案

## 目录

1. [架构概览](#架构概览)
2. [核心设计](#核心设计)
3. [实现细节](#实现细节)
4. [数据格式定义](#数据格式定义)
5. [错误处理](#错误处理)
6. [扩展性设计](#扩展性设计)
7. [讨论要点](#讨论要点)

---

## 架构概览

### 真实架构

```
┌──────────────┐         ┌───────────────────────┐         ┌──────────────┐
│   前端 UI    │         │   Backend Executor    │         │  AI Run      │
│   (显示层)   │         │   + Interaction Mgr   │         │  服务        │
└──────┬───────┘         └───────────┬───────────┘         └──────┬───────┘
       │                             │                             │
       │  SSE 事件流（只显示）        │  SSE 事件流（所有事件）      │
       │←────────────────────────────┤←────────────────────────────┤
       │                             │                             │
       │                   ┌─────────┴──────────┐                 │
       │                   │ WorkflowInteraction│                 │
       │                   │ Manager (单例)     │                 │
       │                   │ - _pending_requests│                 │
       │                   │ - wait_for_result()│                 │
       │                   │ - submit_result()  │                 │
       │                   └─────────┬──────────┘                 │
       │                             │                             │
       │                             │ HTTP/WebSocket              │
       │                             ↓                             │
       │                   ┌──────────────────┐                   │
       ↓                   │  Local Engine    │                   │
┌──────────────┐           │  (客户机)        │                   │
│ EventSource  │           │  - screenshot    │                   │
│ 监听事件     │           │  - screen_info   │                   │
│ - cua_start  │           │  + get_excel_*   │ ← 需要扩展       │
│ - cua_request│           │  + get_autocad_* │                   │
│ - cua_update │           │  + get_word_*    │                   │
│ - cua_end    │           └──────────────────┘                   │
└──────────────┘                                                   │
```

### 关键组件角色

| 组件 | 职责 | 文件位置 |
|------|------|----------|
| **AI Run Node** | 发出 `cua_request`，等待数据 | `AI_Run/useit_ai_run/loop/node_inference/*.py` |
| **RequestManager** | 管理 AI Run 端的 Future | `AI_Run/app_async_langchain.py` (待实现) |
| **AIRunWorkflowExecutor** | 处理事件流，协调 cua_request | `backend/app/services/workflow/executor.py` |
| **WorkflowInteractionManager** | Backend 与 Local Engine 的 Future 管理 | `backend/app/services/workflow/interaction_manager.py` |
| **Local Engine** | 执行实际操作（COM 调用等） | 客户机上的服务 |
| **前端 UI** | 显示 cua_request 状态 | 前端 EventSource 监听器 |

---

## 核心设计

### 设计原则

1. **复用现有机制**：100% 复用 `WorkflowInteractionManager` 的 Future 模式
2. **单一职责**：`cua_request` 有两个独立用途
   - **显示**：通过 SSE 发给前端，显示 "AI 正在请求 Excel 数据..."
   - **功能**：Backend 通过 `interaction_manager` 向 Local Engine 请求数据
3. **最小改动**：只修改必要的文件，不重构现有架构
4. **向后兼容**：不影响现有的 `screenshot`、`screen_info` 等功能

### 完整流程

```
┌─────────────┐    ┌─────────────┐    ┌───────────────┐    ┌──────────┐    ┌──────────┐
│  AI Run     │    │  Backend    │    │ Interaction   │    │  Local   │    │  前端    │
│  Node       │    │  Executor   │    │  Manager      │    │  Engine  │    │  UI      │
└──────┬──────┘    └──────┬──────┘    └───────┬───────┘    └────┬─────┘    └────┬─────┘
       │                  │                    │                 │               │
       │ 1. 创建 Future   │                    │                 │               │
       ├─────────────────→│                    │                 │               │
       │ request_manager  │                    │                 │               │
       │ .create_request()│                    │                 │               │
       │                  │                    │                 │               │
       │ 2. yield         │                    │                 │               │
       │ cua_request      │                    │                 │               │
       ├─────────────────→│                    │                 │               │
       │                  │                    │                 │               │
       │ 3. await Future  │ 4. 接收事件        │                 │               │
       │ (阻塞等待)       │←───────────────────┤                 │               │
       │                  │                    │                 │               │
       │                  │ 5. 转发显示        │                 │               │
       │                  ├───────────────────────────────────────────────────→│
       │                  │                    │                 │               │
       │                  │ 6. 生成 Local      │                 │               │
       │                  │ Engine 请求        │                 │               │
       │                  ├───────────────────→│                 │               │
       │                  │ _make_client_      │ 7. 创建 Future  │               │
       │                  │ action_request()   │                 │               │
       │                  │                    │                 │               │
       │                  │                    │ 8. yield        │               │
       │                  │                    │ client_action_  │               │
       │                  │                    │ request         │               │
       │                  │←───────────────────┤                 │               │
       │                  │                    │                 │               │
       │                  │                    │ 9. wait_for_    │               │
       │                  │                    │ result()        │               │
       │                  │                    │ (阻塞等待)      │               │
       │                  │                    │                 │               │
       │                  │ 10. 发送请求       │                 │               │
       │                  ├─────────────────────────────────────→│               │
       │                  │ POST /execute      │                 │               │
       │                  │                    │                 │               │
       │                  │                    │                 │ 11. 执行COM   │
       │                  │                    │                 │ 获取Excel数据 │
       │                  │                    │                 │               │
       │                  │ 12. 返回数据       │                 │               │
       │                  │←─────────────────────────────────────┤               │
       │                  │ POST /callback     │                 │               │
       │                  │                    │                 │               │
       │                  │ 13. submit_result()│                 │               │
       │                  ├───────────────────→│                 │               │
       │                  │                    │ (Future 唤醒)   │               │
       │                  │                    │                 │               │
       │                  │ 14. 获得数据       │                 │               │
       │                  │←───────────────────┤                 │               │
       │                  │                    │                 │               │
       │                  │ 15. 验证数据       │                 │               │
       │                  │                    │                 │               │
       │                  │ 16. POST 数据      │                 │               │
       │                  │ 给 AI Run          │                 │               │
       │ 17. 回调端点     │                    │                 │               │
       │ /request-response│                    │                 │               │
       │ /{request_id}    │                    │                 │               │
       │←─────────────────┤                    │                 │               │
       │                  │                    │                 │               │
       │ 18. set_result() │                    │                 │               │
       │ (Future 唤醒)    │                    │                 │               │
       │                  │                    │                 │               │
       │ 19. 使用数据     │                    │                 │               │
       │ 继续处理         │                    │                 │               │
       │                  │                    │                 │               │
```

---

## 实现细节

### 1. AI Run 服务端

#### 1.1 RequestManager 类

**文件**: `AI_Run/useit_ai_run/request_manager.py` (新建)

```python
import asyncio
import uuid
import logging
from typing import Dict, Optional, Any

logger = logging.getLogger(__name__)

class RequestManager:
    """
    管理 cua_request 的 Future

    职责：
    - 创建请求和对应的 Future
    - 等待响应
    - 处理超时和错误
    """

    def __init__(self):
        # request_id -> Future
        self._pending_requests: Dict[str, asyncio.Future] = {}

    def create_request(self, request_id: str) -> asyncio.Future:
        """
        创建请求，返回 Future

        Args:
            request_id: 请求唯一标识

        Returns:
            asyncio.Future: 等待数据的 Future
        """
        if request_id in self._pending_requests:
            logger.warning(f"[RequestManager] Request {request_id} already exists, replacing")

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._pending_requests[request_id] = future

        logger.info(f"[RequestManager] Created request: {request_id}")
        return future

    async def wait_for_response(
        self,
        request_id: str,
        timeout: float = 60.0
    ) -> Any:
        """
        等待响应数据

        Args:
            request_id: 请求ID
            timeout: 超时时间（秒）

        Returns:
            响应数据

        Raises:
            asyncio.TimeoutError: 超时
            ValueError: 请求不存在
        """
        if request_id not in self._pending_requests:
            raise ValueError(f"Request {request_id} not found")

        future = self._pending_requests[request_id]

        try:
            logger.info(f"[RequestManager] Waiting for response: {request_id}")
            result = await asyncio.wait_for(future, timeout=timeout)
            logger.info(f"[RequestManager] Received response: {request_id}")
            return result
        except asyncio.TimeoutError:
            logger.error(f"[RequestManager] Request {request_id} timed out")
            raise
        finally:
            # 清理
            self._pending_requests.pop(request_id, None)

    def resolve_request(self, request_id: str, data: Any) -> bool:
        """
        解决请求（设置 Future 结果）

        Args:
            request_id: 请求ID
            data: 响应数据

        Returns:
            bool: 是否成功
        """
        if request_id not in self._pending_requests:
            logger.warning(f"[RequestManager] Request {request_id} not found for resolve")
            return False

        future = self._pending_requests[request_id]
        if not future.done():
            future.set_result(data)
            logger.info(f"[RequestManager] Resolved request: {request_id}")
            return True
        else:
            logger.warning(f"[RequestManager] Request {request_id} already resolved")
            return False

    def reject_request(self, request_id: str, error_message: str) -> bool:
        """
        拒绝请求（设置 Future 异常）

        Args:
            request_id: 请求ID
            error_message: 错误信息

        Returns:
            bool: 是否成功
        """
        if request_id not in self._pending_requests:
            logger.warning(f"[RequestManager] Request {request_id} not found for reject")
            return False

        future = self._pending_requests[request_id]
        if not future.done():
            future.set_exception(Exception(error_message))
            logger.info(f"[RequestManager] Rejected request: {request_id}, error: {error_message}")
            return True
        else:
            logger.warning(f"[RequestManager] Request {request_id} already done")
            return False
```

#### 1.2 回调端点

**文件**: `AI_Run/app_async_langchain.py`

```python
from useit_ai_run.request_manager import RequestManager

# 全局单例
request_manager = RequestManager()

@app.post("/ai-run/request-response/{request_id}")
async def receive_request_response(request_id: str, request: Request):
    """
    接收来自 Backend 的数据响应

    请求体格式:
    {
        "data": {...},  # 成功时的数据
        "error": null   # 或错误信息
    }
    """
    try:
        body = await request.json()

        if body.get("error"):
            # 错误情况
            request_manager.reject_request(request_id, body["error"])
            logger.warning(f"[AI Run] Request {request_id} failed: {body['error']}")
        else:
            # 成功情况
            request_manager.resolve_request(request_id, body.get("data"))
            logger.info(f"[AI Run] Request {request_id} completed successfully")

        return {"status": "ok", "request_id": request_id}

    except Exception as e:
        logger.error(f"[AI Run] Error handling response for {request_id}: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}, 400
```

#### 1.3 Node 中使用

**文件**: `AI_Run/useit_ai_run/loop/node_inference/excel_node.py` (示例)

```python
from useit_ai_run.request_manager import request_manager
import uuid

async def excel_analysis_node(
    state: dict,
    cua_id: str,
    **kwargs
) -> AsyncGenerator[dict, None]:
    """
    Excel 分析节点 - 请求并分析 Excel 数据
    """

    # 1. 生成请求 ID
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

    # 2. 创建 Future
    future = request_manager.create_request(request_id)

    # 3. 发出请求事件
    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": "excel_snapshot",
        "params": {
            "file_path": state.get("excel_file_path"),
            "snapshot_type": "full",
            "include_formulas": True,
            "include_charts": True
        },
        "timeout": 60,
        "description": "获取 Excel 文件完整数据"
    }

    # 4. 等待数据
    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)

        # 5. 验证数据
        if not excel_data or "sheets" not in excel_data:
            raise ValueError("Invalid Excel data received")

        # 6. 分析数据
        analysis_result = await analyze_excel_data(excel_data)

        # 7. 返回结果
        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": f"Excel 分析完成：\n{analysis_result}",
            "kind": "actor"
        }

    except asyncio.TimeoutError:
        yield {
            "type": "error",
            "cuaId": cua_id,
            "content": "Excel 数据获取超时，请检查文件是否可访问"
        }

    except Exception as e:
        yield {
            "type": "error",
            "cuaId": cua_id,
            "content": f"Excel 分析失败：{str(e)}"
        }
```

### 2. Backend Executor 端

#### 2.1 事件处理主循环（修改点）

**文件**: `engineering_agent/backend/app/services/workflow/executor.py`

**修改位置**: 在事件处理循环中添加 `cua_request` 处理

```python
async def execute(...) -> AsyncGenerator[Dict[str, Any], None]:
    """执行工作流"""

    # ... 现有代码（截图获取、初始化等）...

    # === 主循环：自动化工作流执行 ===
    while not self.workflow_completed and self.current_iteration < self.max_iterations:
        self.current_iteration += 1

        # ... 现有代码（截图验证等）...

        async with self.ai_run_client:
            async for ai_run_event in self.ai_run_client.stream_computer_use_action(...):
                # 转换事件格式
                converted_event = self.event_converter.convert_to_engineering_format(ai_run_event)

                # 添加工作流上下文信息
                converted_event["workflow_name"] = self.workflow_id
                converted_event["workflow_run_id"] = workflow_run_id or self.workflow_run_id

                # ==================== 新增：处理 cua_request ====================
                event_type = converted_event.get("type")

                if event_type == "cua_request":
                    # 异步处理 cua_request（不阻塞事件流）
                    asyncio.create_task(
                        self._handle_cua_request(
                            converted_event,
                            interaction_manager
                        )
                    )
                    # 转发给前端显示
                    yield converted_event
                    continue

                # ==================== 现有代码继续 ====================
                yield converted_event

                # ... 现有的 action 处理逻辑 ...
```

#### 2.2 cua_request 处理方法（新增）

**文件**: `engineering_agent/backend/app/services/workflow/executor.py`

```python
async def _handle_cua_request(
    self,
    request_event: Dict[str, Any],
    interaction_manager: Optional[WorkflowInteractionManager]
):
    """
    处理 cua_request 事件

    职责：
    1. 通过 interaction_manager 向 Local Engine 请求数据
    2. 将数据发送回 AI Run

    注意：前端显示已经在主循环中处理（yield request_event）
    """
    request_id = request_event.get("requestId")
    request_type = request_event.get("requestType")
    params = request_event.get("params", {})
    timeout = request_event.get("timeout", 60)

    logger.info(f"[Executor] 处理 cua_request: {request_id}, type: {request_type}")

    try:
        if not interaction_manager:
            raise ValueError("interaction_manager is required for cua_request")

        # 1. 生成 Local Engine 请求
        local_request_id, local_action_event = self._make_local_engine_request(
            request_type=request_type,
            params=params,
            original_request_id=request_id
        )

        logger.info(
            f"[Executor] 向 Local Engine 请求: {local_request_id}, "
            f"action: {local_action_event.get('action')}"
        )

        # 2. 等待 Local Engine 返回数据（复用现有机制）
        result_data = await interaction_manager.wait_for_result(
            local_request_id,
            timeout=timeout
        )

        logger.info(f"[Executor] Local Engine 返回数据: {local_request_id}")

        # 3. 验证数据
        validated_data = self._validate_request_result(request_type, result_data)

        # 4. 将数据发送给 AI Run
        await self._send_data_to_ai_run(request_id, validated_data)

        logger.info(f"[Executor] cua_request {request_id} 处理成功")

    except asyncio.TimeoutError:
        error_msg = f"请求超时：{request_type} (timeout={timeout}s)"
        logger.error(f"[Executor] cua_request {request_id} 超时")
        await self._send_error_to_ai_run(request_id, error_msg)

    except Exception as e:
        error_msg = f"请求失败：{str(e)}"
        logger.error(f"[Executor] cua_request {request_id} 失败: {e}", exc_info=True)
        await self._send_error_to_ai_run(request_id, error_msg)

def _make_local_engine_request(
    self,
    request_type: str,
    params: Dict[str, Any],
    original_request_id: str
) -> Tuple[str, Dict[str, Any]]:
    """
    将 cua_request 转换为 Local Engine 能理解的 client_action_request

    Returns:
        (local_request_id, client_action_request_event)
    """
    import uuid

    local_request_id = f"local_{uuid.uuid4().hex[:8]}"

    # 请求类型映射
    action_map = {
        "excel_snapshot": {
            "action": "get_excel_snapshot",
            "params": params
        },
        "autocad_layers": {
            "action": "get_autocad_layers",
            "params": params
        },
        "word_context": {
            "action": "get_word_context",
            "params": params
        },
        "screenshot_region": {
            "action": "get_screenshot_region",
            "params": params
        },
    }

    if request_type not in action_map:
        raise ValueError(f"Unsupported request type: {request_type}")

    action_config = action_map[request_type]

    # 生成 client_action_request 事件（与现有 screenshot 请求格式一致）
    event = {
        "type": "client_action_request",
        "requestId": local_request_id,
        "action": action_config["action"],
        "params": action_config["params"],
        # 保存原始请求ID用于调试
        "metadata": {
            "cua_request_id": original_request_id,
            "request_type": request_type
        }
    }

    return local_request_id, event

async def _send_data_to_ai_run(
    self,
    request_id: str,
    data: Dict[str, Any]
):
    """将数据发送给 AI Run 回调端点"""
    url = f"{self.ai_run_url}/ai-run/request-response/{request_id}"

    payload = {
        "data": data,
        "error": None
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(
                url,
                json=payload,
                headers={"Content-Type": "application/json"}
            )
            resp.raise_for_status()
            logger.info(f"[Executor] 成功发送数据给 AI Run: {request_id}")
        except Exception as e:
            logger.error(f"[Executor] 发送数据给 AI Run 失败: {e}", exc_info=True)
            raise

async def _send_error_to_ai_run(
    self,
    request_id: str,
    error_message: str
):
    """通知 AI Run 请求失败"""
    url = f"{self.ai_run_url}/ai-run/request-response/{request_id}"

    payload = {
        "data": None,
        "error": error_message
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
        except Exception as e:
            logger.error(f"[Executor] 发送错误给 AI Run 失败: {e}", exc_info=True)

def _validate_request_result(
    self,
    request_type: str,
    result_data: Any
) -> Dict[str, Any]:
    """
    验证 Local Engine 返回的数据

    确保数据格式正确，必要字段存在
    """
    if not result_data:
        raise ValueError(f"Empty result for request type: {request_type}")

    # 根据类型验证
    if request_type == "excel_snapshot":
        if not isinstance(result_data, dict):
            raise ValueError("Excel snapshot must be a dict")
        required_fields = ["workbook_name", "sheets"]
        for field in required_fields:
            if field not in result_data:
                raise ValueError(f"Missing field in Excel snapshot: {field}")

    elif request_type == "autocad_layers":
        if not isinstance(result_data, dict) or "layers" not in result_data:
            raise ValueError("AutoCAD layers must contain 'layers' field")

    elif request_type == "word_context":
        if not isinstance(result_data, dict) or "document_name" not in result_data:
            raise ValueError("Word context must contain 'document_name' field")

    return result_data
```

### 3. Local Engine 扩展

#### 3.1 新增动作处理器

**文件**: `local_engine/action_handlers.py` (扩展)

```python
async def handle_action(action: str, params: dict) -> dict:
    """
    动作处理器路由
    """
    handlers = {
        # 现有动作
        "screenshot": handle_screenshot,
        "screen_info": handle_screen_info,

        # === 新增：CUA Request 动作 ===
        "get_excel_snapshot": handle_get_excel_snapshot,
        "get_autocad_layers": handle_get_autocad_layers,
        "get_word_context": handle_get_word_context,
        "get_screenshot_region": handle_get_screenshot_region,
    }

    handler = handlers.get(action)
    if not handler:
        raise ValueError(f"Unknown action: {action}")

    return await handler(params)

async def handle_get_excel_snapshot(params: dict) -> dict:
    """
    获取 Excel 文件快照

    参数:
        file_path: Excel 文件路径
        snapshot_type: "full" | "partial" | "formulas_only"
        specific_sheet: 指定工作表名称（可选）
        include_formulas: 是否包含公式
        include_charts: 是否包含图表信息
        include_pivot_tables: 是否包含数据透视表

    返回:
        {
            "workbook_name": "销售数据.xlsx",
            "sheets": [
                {
                    "name": "Sheet1",
                    "used_range": {"rows": 100, "columns": 10},
                    "values": [[...], [...]],
                    "formulas": [[...], [...]],
                    "charts": [{"name": "图表1", "type": 4}]
                }
            ]
        }
    """
    import win32com.client
    import pythoncom

    # COM 初始化（必须）
    pythoncom.CoInitialize()

    try:
        file_path = params.get("file_path")
        if not file_path:
            raise ValueError("file_path is required")

        snapshot_type = params.get("snapshot_type", "full")
        specific_sheet = params.get("specific_sheet")
        include_formulas = params.get("include_formulas", True)
        include_charts = params.get("include_charts", True)
        include_pivot_tables = params.get("include_pivot_tables", False)

        # 打开 Excel
        excel = win32com.client.Dispatch("Excel.Application")
        excel.Visible = False
        excel.DisplayAlerts = False

        workbook = excel.Workbooks.Open(file_path, ReadOnly=True)

        snapshot = {
            "workbook_name": workbook.Name,
            "sheets": []
        }

        # 遍历工作表
        sheets_to_process = (
            [workbook.Sheets(specific_sheet)] if specific_sheet
            else list(workbook.Sheets)
        )

        for sheet in sheets_to_process:
            sheet_data = {
                "name": sheet.Name,
                "used_range": {
                    "rows": sheet.UsedRange.Rows.Count,
                    "columns": sheet.UsedRange.Columns.Count
                }
            }

            # 根据 snapshot_type 决定获取的数据
            if snapshot_type in ["full", "partial"]:
                used_range = sheet.UsedRange

                # 获取值
                sheet_data["values"] = [
                    [cell.Value for cell in row]
                    for row in used_range.Rows
                ]

                # 获取公式
                if include_formulas:
                    sheet_data["formulas"] = [
                        [cell.Formula if cell.HasFormula else None for cell in row]
                        for row in used_range.Rows
                    ]

            elif snapshot_type == "formulas_only":
                # 只获取有公式的单元格
                formulas = []
                for cell in sheet.UsedRange:
                    if cell.HasFormula:
                        formulas.append({
                            "address": cell.Address,
                            "formula": cell.Formula,
                            "value": cell.Value
                        })
                sheet_data["formulas"] = formulas

            # 图表信息
            if include_charts:
                charts = []
                for chart_obj in sheet.ChartObjects():
                    charts.append({
                        "name": chart_obj.Name,
                        "type": chart_obj.Chart.ChartType,
                        "top": chart_obj.Top,
                        "left": chart_obj.Left
                    })
                sheet_data["charts"] = charts

            # 数据透视表
            if include_pivot_tables:
                pivots = []
                for pivot in sheet.PivotTables():
                    pivots.append({
                        "name": pivot.Name,
                        "cache_name": pivot.CacheIndex
                    })
                sheet_data["pivot_tables"] = pivots

            snapshot["sheets"].append(sheet_data)

        workbook.Close(SaveChanges=False)
        excel.Quit()

        return snapshot

    finally:
        pythoncom.CoUninitialize()

async def handle_get_autocad_layers(params: dict) -> dict:
    """
    获取 AutoCAD 图层信息

    参数:
        drawing_path: DWG 文件路径
        layer_filter: 图层名称过滤（正则表达式，可选）
        include_properties: 是否包含详细属性

    返回:
        {
            "drawing_name": "平面图.dwg",
            "layers": [
                {
                    "name": "墙体",
                    "color": 7,
                    "linetype": "Continuous",
                    "on": True,
                    "frozen": False
                }
            ]
        }
    """
    import win32com.client
    import pythoncom
    import re

    pythoncom.CoInitialize()

    try:
        drawing_path = params.get("drawing_path")
        layer_filter = params.get("layer_filter")
        include_properties = params.get("include_properties", True)

        # 连接 AutoCAD
        acad = win32com.client.Dispatch("AutoCAD.Application")
        doc = acad.Documents.Open(drawing_path, ReadOnly=True)

        layers = []
        filter_pattern = re.compile(layer_filter) if layer_filter else None

        for layer in doc.Layers:
            # 过滤
            if filter_pattern and not filter_pattern.search(layer.Name):
                continue

            layer_info = {
                "name": layer.Name,
            }

            if include_properties:
                layer_info.update({
                    "color": layer.Color,
                    "linetype": layer.Linetype,
                    "on": layer.LayerOn,
                    "frozen": layer.Freeze,
                    "locked": layer.Lock
                })

            layers.append(layer_info)

        result = {
            "drawing_name": doc.Name,
            "layers": layers,
            "total_count": len(layers)
        }

        doc.Close(SaveChanges=False)

        return result

    finally:
        pythoncom.CoUninitialize()

async def handle_get_word_context(params: dict) -> dict:
    """
    获取 Word 文档上下文

    参数:
        document_path: Word 文件路径
        include_styles: 是否包含样式信息
        include_toc: 是否包含目录
        include_comments: 是否包含批注

    返回:
        {
            "document_name": "报告.docx",
            "paragraphs_count": 120,
            "styles": [...],
            "toc": [...],
            "comments": [...]
        }
    """
    import win32com.client
    import pythoncom

    pythoncom.CoInitialize()

    try:
        document_path = params.get("document_path")
        include_styles = params.get("include_styles", True)
        include_toc = params.get("include_toc", True)
        include_comments = params.get("include_comments", False)

        # 打开 Word
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False

        doc = word.Documents.Open(document_path, ReadOnly=True)

        result = {
            "document_name": doc.Name,
            "paragraphs_count": doc.Paragraphs.Count,
            "pages_count": doc.ComputeStatistics(2)  # wdStatisticPages = 2
        }

        # 样式
        if include_styles:
            styles = []
            for style in doc.Styles:
                styles.append({
                    "name": style.NameLocal,
                    "type": style.Type
                })
            result["styles"] = styles

        # 目录（提取标题）
        if include_toc:
            headings = []
            for para in doc.Paragraphs:
                style_name = para.Style.NameLocal
                if "标题" in style_name or "Heading" in style_name:
                    headings.append({
                        "level": style_name,
                        "text": para.Range.Text.strip()
                    })
            result["toc"] = headings

        # 批注
        if include_comments:
            comments = []
            for comment in doc.Comments:
                comments.append({
                    "author": comment.Author,
                    "text": comment.Range.Text,
                    "date": str(comment.Date)
                })
            result["comments"] = comments

        doc.Close(SaveChanges=False)
        word.Quit()

        return result

    finally:
        pythoncom.CoUninitialize()
```

---

## 数据格式定义

### 请求格式

#### cua_request 事件

```typescript
interface CUARequestEvent {
  type: "cua_request";
  cuaId: string;               // CUA 操作ID
  requestId: string;           // 请求唯一ID（用于关联响应）
  requestType: CUARequestType; // 请求类型
  params: Record<string, any>; // 请求参数
  timeout?: number;            // 超时时间（秒），默认 60
  description?: string;        // 描述（用于前端显示）
}

enum CUARequestType {
  EXCEL_SNAPSHOT = "excel_snapshot",
  AUTOCAD_LAYERS = "autocad_layers",
  AUTOCAD_ENTITIES = "autocad_entities",
  WORD_CONTEXT = "word_context",
  SCREENSHOT_REGION = "screenshot_region",
  CLIPBOARD_CONTENT = "clipboard_content"
}
```

#### 请求参数定义

```typescript
// Excel 快照
interface ExcelSnapshotParams {
  file_path: string;                    // 文件路径
  snapshot_type?: "full" | "partial" | "formulas_only"; // 快照类型
  specific_sheet?: string;              // 指定工作表
  include_formulas?: boolean;           // 包含公式（默认 true）
  include_charts?: boolean;             // 包含图表（默认 true）
  include_pivot_tables?: boolean;       // 包含数据透视表（默认 false）
}

// AutoCAD 图层
interface AutoCADLayersParams {
  drawing_path: string;                 // 图纸路径
  layer_filter?: string;                // 图层过滤（正则表达式）
  include_properties?: boolean;         // 包含详细属性（默认 true）
}

// Word 上下文
interface WordContextParams {
  document_path: string;                // 文档路径
  include_styles?: boolean;             // 包含样式（默认 true）
  include_toc?: boolean;                // 包含目录（默认 true）
  include_comments?: boolean;           // 包含批注（默认 false）
}
```

### 响应格式

#### Excel 快照响应

```typescript
interface ExcelSnapshotResult {
  workbook_name: string;
  sheets: Array<{
    name: string;
    used_range: {
      rows: number;
      columns: number;
    };
    values?: any[][];           // 单元格值
    formulas?: (string | null)[][];  // 公式
    charts?: Array<{
      name: string;
      type: number;
      top: number;
      left: number;
    }>;
    pivot_tables?: Array<{
      name: string;
      cache_name: number;
    }>;
  }>;
}
```

#### AutoCAD 图层响应

```typescript
interface AutoCADLayersResult {
  drawing_name: string;
  layers: Array<{
    name: string;
    color?: number;
    linetype?: string;
    on?: boolean;
    frozen?: boolean;
    locked?: boolean;
  }>;
  total_count: number;
}
```

#### Word 上下文响应

```typescript
interface WordContextResult {
  document_name: string;
  paragraphs_count: number;
  pages_count: number;
  styles?: Array<{
    name: string;
    type: number;
  }>;
  toc?: Array<{
    level: string;
    text: string;
  }>;
  comments?: Array<{
    author: string;
    text: string;
    date: string;
  }>;
}
```

---

## 错误处理

### 错误场景

| 错误场景 | 处理策略 |
|---------|---------|
| **超时** | Backend 等待超时 → 发送错误给 AI Run → Node 捕获 TimeoutError |
| **文件不存在** | Local Engine 返回错误 → Backend 验证失败 → 发送错误给 AI Run |
| **权限不足** | Local Engine COM 调用失败 → Backend 捕获异常 → 发送错误给 AI Run |
| **文件被占用** | Local Engine 返回错误 → Backend 可以重试或降级 |
| **数据格式错误** | Backend 验证失败 → 发送错误给 AI Run |
| **Local Engine 离线** | InteractionManager 超时 → Backend 捕获 → 发送错误给 AI Run |

### 错误响应格式

```python
# AI Run 回调端点接收的错误格式
{
    "data": None,
    "error": "文件不存在: C:\\data.xlsx"
}
```

### Node 端错误处理

```python
async def excel_analysis_node(...):
    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)

        # 正常处理
        ...

    except asyncio.TimeoutError:
        # 超时降级策略
        yield {
            "type": "cua_update",
            "content": "Excel 数据获取超时，使用默认分析模板"
        }
        # 使用默认值
        excel_data = get_default_template()

    except Exception as e:
        # 错误提示
        yield {
            "type": "error",
            "content": f"Excel 分析失败：{str(e)}"
        }
        # 停止当前 CUA
        return
```

---

## 扩展性设计

### 1. 新增请求类型

**只需修改 3 个地方**：

#### 步骤 1：定义请求类型

**文件**: `shared/request_types.py`

```python
class CUARequestType(str, Enum):
    # 现有类型
    EXCEL_SNAPSHOT = "excel_snapshot"
    # ...

    # 新增类型
    PDF_EXTRACT = "pdf_extract"  # 新增！
```

#### 步骤 2：实现 Local Engine 处理器

**文件**: `local_engine/action_handlers.py`

```python
async def handle_get_pdf_extract(params: dict) -> dict:
    """提取 PDF 文本和结构"""
    # 实现 PDF 提取逻辑
    ...
```

#### 步骤 3：添加 Backend 映射

**文件**: `executor.py` 的 `_make_local_engine_request`

```python
action_map = {
    # 现有映射
    "excel_snapshot": {...},

    # 新增映射
    "pdf_extract": {
        "action": "get_pdf_extract",
        "params": params
    }
}
```

完成！无需修改其他代码。

### 2. 数据大小限制

**问题**：Excel 文件可能很大（100MB+）

**方案**：

1. **限制行数**：只获取前 N 行
```python
params = {
    "file_path": "...",
    "max_rows": 1000  # 限制最多 1000 行
}
```

2. **压缩传输**：
```python
import gzip
import base64

# Local Engine 端
data_json = json.dumps(snapshot)
compressed = gzip.compress(data_json.encode())
encoded = base64.b64encode(compressed).decode()

return {"data": encoded, "compressed": True}

# Backend 端
if result_data.get("compressed"):
    decoded = base64.b64decode(result_data["data"])
    decompressed = gzip.decompress(decoded)
    data = json.loads(decompressed)
```

3. **分块传输**：
```python
# 对于超大文件，分多次请求
for chunk_index in range(total_chunks):
    yield {
        "type": "cua_request",
        "requestType": "excel_snapshot_chunk",
        "params": {
            "file_path": "...",
            "chunk_index": chunk_index,
            "chunk_size": 1000
        }
    }
```

### 3. 并发请求

**场景**：一个 Node 需要同时请求多个数据源

```python
async def multi_data_node(...):
    """同时请求 Excel + Word + CAD"""

    # 1. 创建多个请求
    req_ids = {
        "excel": f"req_excel_{uuid.uuid4().hex[:8]}",
        "word": f"req_word_{uuid.uuid4().hex[:8]}",
        "cad": f"req_cad_{uuid.uuid4().hex[:8]}"
    }

    # 2. 创建 Futures
    futures = {
        key: request_manager.create_request(req_id)
        for key, req_id in req_ids.items()
    }

    # 3. 并发发送请求
    yield {
        "type": "cua_request",
        "requestId": req_ids["excel"],
        "requestType": "excel_snapshot",
        ...
    }
    yield {
        "type": "cua_request",
        "requestId": req_ids["word"],
        "requestType": "word_context",
        ...
    }
    yield {
        "type": "cua_request",
        "requestId": req_ids["cad"],
        "requestType": "autocad_layers",
        ...
    }

    # 4. 并发等待（最快的优先返回）
    results = await asyncio.gather(
        request_manager.wait_for_response(req_ids["excel"], timeout=60),
        request_manager.wait_for_response(req_ids["word"], timeout=60),
        request_manager.wait_for_response(req_ids["cad"], timeout=60),
        return_exceptions=True  # 部分失败不影响其他
    )

    excel_data, word_data, cad_data = results

    # 5. 处理结果（即使部分失败）
    if isinstance(excel_data, Exception):
        yield {"type": "error", "content": f"Excel 获取失败: {excel_data}"}
        excel_data = None

    # 使用可用的数据继续...
```

---

## 讨论要点

### 1. Local Engine 当前能力评估

**问题**：Local Engine 是否已经支持 COM 调用？

**需要确认**：
- [ ] 是否已安装 `pywin32`？
- [ ] 是否有 Excel/AutoCAD/Word 的 COM 访问权限？
- [ ] 是否需要处理 COM 线程模型（STA/MTA）？
- [ ] 是否需要处理多用户会话？

**建议**：
- 先实现 `get_excel_snapshot` 作为原型
- 测试性能和稳定性
- 再扩展到其他类型

### 2. 超时时间配置

**问题**：不同请求的超时时间差异很大

**建议默认超时**：
- `excel_snapshot`: 60s（可能很大）
- `autocad_layers`: 45s（图纸加载慢）
- `word_context`: 30s（通常较快）
- `screenshot_region`: 10s（应该很快）

**可配置**：
```python
yield {
    "type": "cua_request",
    "requestType": "excel_snapshot",
    "timeout": 120  # 覆盖默认 60s
}
```

### 3. 请求优先级

**问题**：多个请求并发时，哪个优先？

**方案 A**：FIFO（先进先出）
- 简单
- 可能导致重要请求等待

**方案 B**：优先级队列
```python
yield {
    "type": "cua_request",
    "requestType": "excel_snapshot",
    "priority": "high"  # high | normal | low
}
```

### 4. 缓存策略

**问题**：同一个文件可能被多次请求

**方案**：Backend 端缓存
```python
class CUARequestCache:
    def __init__(self, ttl: int = 300):  # 5分钟过期
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._ttl = ttl

    def get(self, cache_key: str) -> Optional[Any]:
        if cache_key in self._cache:
            timestamp, data = self._cache[cache_key]
            if time.time() - timestamp < self._ttl:
                return data
            else:
                del self._cache[cache_key]
        return None

    def set(self, cache_key: str, data: Any):
        self._cache[cache_key] = (time.time(), data)

# 使用
cache_key = f"{request_type}:{json.dumps(params, sort_keys=True)}"
cached_data = request_cache.get(cache_key)

if cached_data:
    # 直接返回缓存
    await self._send_data_to_ai_run(request_id, cached_data)
else:
    # 请求 Local Engine
    result_data = await interaction_manager.wait_for_result(...)
    request_cache.set(cache_key, result_data)
```

### 5. 安全性

**问题**：文件路径来自 AI，可能有安全风险

**建议**：
1. **路径白名单**：
```python
ALLOWED_DIRECTORIES = [
    "C:\\Documents",
    "C:\\Projects",
    "D:\\Data"
]

def validate_file_path(file_path: str) -> bool:
    normalized = os.path.normpath(file_path)
    return any(
        normalized.startswith(allowed)
        for allowed in ALLOWED_DIRECTORIES
    )
```

2. **只读访问**：
```python
# 所有 COM 调用使用 ReadOnly=True
workbook = excel.Workbooks.Open(file_path, ReadOnly=True)
```

3. **资源限制**：
```python
# 限制文件大小
max_file_size = 100 * 1024 * 1024  # 100MB
if os.path.getsize(file_path) > max_file_size:
    raise ValueError(f"File too large: {file_path}")
```

---

## 实施计划

### 阶段 1：核心基础设施（2-3 天）

- [ ] 实现 `RequestManager` 类
- [ ] 添加 AI Run 回调端点
- [ ] 修改 Backend Executor 事件处理
- [ ] 编写单元测试

### 阶段 2：Excel 原型（1-2 天）

- [ ] 实现 Local Engine `get_excel_snapshot`
- [ ] 编写 Excel 分析 Node 示例
- [ ] 端到端测试

### 阶段 3：扩展其他类型（3-5 天）

- [ ] AutoCAD 图层
- [ ] Word 上下文
- [ ] 其他类型...

### 阶段 4：优化和完善（2-3 天）

- [ ] 错误处理完善
- [ ] 性能优化（缓存、压缩）
- [ ] 文档和示例

---

## 总结

### 核心优势

1. ✅ **复用现有基础设施**：100% 复用 `interaction_manager`
2. ✅ **最小改动**：只修改 3 个核心文件
3. ✅ **清晰的职责分离**：每个组件职责明确
4. ✅ **易于扩展**：新增请求类型只需 3 步
5. ✅ **完善的错误处理**：超时、验证、降级策略

### 待讨论问题

1. Local Engine 当前能力如何？需要哪些扩展？
2. 超时时间配置是否合理？
3. 是否需要缓存策略？
4. 数据大小限制如何设置？
5. 安全性措施是否足够？

---

## 附录

### A. 完整事件流示例

```
[AI Run Node]
  │
  ├─ create_request("req_excel_1")      → RequestManager
  │
  ├─ yield cua_request                  → Backend Executor
  │  {
  │    type: "cua_request",
  │    requestId: "req_excel_1",
  │    requestType: "excel_snapshot",
  │    params: { file_path: "C:\\data.xlsx" }
  │  }
  │
  ├─ await wait_for_response()          → 阻塞等待
  │
  │  [Backend Executor]
  │    │
  │    ├─ yield cua_request             → 前端（显示）
  │    │
  │    ├─ _make_local_engine_request()
  │    │  → (local_req_id, event)
  │    │
  │    ├─ interaction_manager           → Local Engine
  │    │  .wait_for_result(local_req_id)
  │    │
  │    │  [Local Engine]
  │    │    │
  │    │    ├─ handle_get_excel_snapshot()
  │    │    │  - 打开 Excel
  │    │    │  - 读取数据
  │    │    │  - 关闭 Excel
  │    │    │
  │    │    └─ POST /callback           → Backend
  │    │       { requestId: local_req_id, result: {...} }
  │    │
  │    ├─ 接收 Local Engine 数据
  │    │
  │    ├─ _validate_request_result()
  │    │
  │    └─ _send_data_to_ai_run()        → AI Run
  │       POST /ai-run/request-response/req_excel_1
  │       { data: {...}, error: null }
  │
  ├─ 回调端点接收数据
  │  request_manager.resolve_request("req_excel_1", data)
  │
  └─ Future 唤醒，获得数据
     继续执行...
```

### B. 代码文件清单

| 文件 | 状态 | 说明 |
|------|------|------|
| `AI_Run/useit_ai_run/request_manager.py` | 🆕 新建 | RequestManager 类 |
| `AI_Run/app_async_langchain.py` | ✏️ 修改 | 添加回调端点 |
| `AI_Run/useit_ai_run/loop/node_inference/*.py` | ✏️ 修改 | Node 中使用 |
| `backend/app/services/workflow/executor.py` | ✏️ 修改 | 事件处理和转发 |
| `backend/app/services/workflow/interaction_manager.py` | ✅ 保持 | 无需修改 |
| `local_engine/action_handlers.py` | ✏️ 修改 | 新增动作处理器 |
| `shared/request_types.py` | 🆕 新建 | 类型定义（可选） |

### C. 性能考虑

| 操作 | 预估耗时 | 优化方案 |
|------|---------|---------|
| Excel 快照（小文件，< 1MB） | 2-5s | 无需优化 |
| Excel 快照（大文件，> 10MB） | 10-30s | 限制行数、压缩 |
| AutoCAD 图层 | 5-15s | 缓存图纸信息 |
| Word 上下文 | 1-3s | 无需优化 |
| 网络传输（Backend ↔ Local Engine） | < 1s | 使用 HTTP/2 |
| 网络传输（Backend ↔ AI Run） | < 1s | 本地部署 |

---

## 参考资料

- [WorkflowInteractionManager 源码](../../../engineering_agent/backend/app/services/workflow/interaction_manager.py)
- [AIRunWorkflowExecutor 源码](../../../engineering_agent/backend/app/services/workflow/executor.py)
- [asyncio Future 文档](https://docs.python.org/3/library/asyncio-future.html)
- [Python win32com 文档](https://mhammond.github.io/pywin32/)
