# CUA Request 设计方案 v2

## 架构理解（修正版）

### 真实架构

```
┌──────────┐                  ┌───────────────────┐                  ┌──────────────┐
│  前端    │                  │   Backend         │                  │  AI Run      │
│ (显示层) │                  │   Executor        │                  │  服务        │
└────┬─────┘                  └────────┬──────────┘                  └──────┬───────┘
     │                                 │                                     │
     │  SSE事件流（显示）              │   SSE事件流                        │
     │←────────────────────────────────┤←────────────────────────────────────┤
     │                                 │                                     │
     │                                 │                                     │
     │                        ┌────────┴─────────┐                          │
     │                        │ Interaction      │                          │
     │                        │ Manager          │                          │
     │                        │ (Future管理)     │                          │
     │                        └────────┬─────────┘                          │
     │                                 │                                     │
     │                                 │ HTTP/WebSocket                      │
     │                                 ↓                                     │
     ↓                        ┌──────────────────┐                          │
┌──────────┐                 │  Local Engine    │                          │
│ 前端UI   │                 │  (客户机)        │                          │
│          │                 │  - 截图          │                          │
│          │                 │  - Excel COM     │                          │
│          │                 │  - AutoCAD API   │                          │
└──────────┘                 └──────────────────┘                          │
                                                                             │
```

### 关键点

1. **cua_request 有两个用途**：
   - **显示用**：通过 SSE 发给前端，显示 "AI 正在请求 Excel 数据..."
   - **功能用**：Backend 通过 `interaction_manager` 向 Local Engine 请求实际数据

2. **interaction_manager 已经实现**：
   - 使用 `asyncio.Future` 管理异步请求
   - `wait_for_result(request_id, timeout)` - 等待客户端返回
   - `submit_result(request_id, result)` - 客户端提交结果

3. **Local Engine**：
   - 运行在客户机上
   - 负责实际操作（截图、COM 调用等）
   - 通过 HTTP/WebSocket 与 Backend 通信

## 设计方案：扩展现有架构

### 核心思路

**复用 `interaction_manager` 的 Future 机制**，扩展支持 `cua_request`。

### 完整流程

```
┌─────────────┐         ┌─────────────┐         ┌──────────────┐       ┌──────────────┐
│   AI Run    │         │   Backend   │         │ Local Engine │       │   前端UI     │
│   Node      │         │  Executor   │         │  (客户机)    │       │   (显示)     │
└──────┬──────┘         └──────┬──────┘         └──────┬───────┘       └──────┬───────┘
       │                       │                        │                      │
       │ 1. 需要Excel数据      │                        │                      │
       │                       │                        │                      │
       │ 2. yield cua_request  │                        │                      │
       ├──────────────────────→│                        │                      │
       │ {                     │                        │                      │
       │   type: "cua_request" │                        │                      │
       │   requestId: "req_1"  │                        │                      │
       │   requestType: "..."  │ 3. 转发显示            │                      │
       │ }                     ├───────────────────────────────────────────────→│
       │                       │                        │                      │
       │ 4. await Future       │ 5. 调用Local Engine    │                      │
       │    (阻塞等待)         ├───────────────────────→│                      │
       │                       │ POST /execute          │                      │
       │                       │ {                      │                      │
       │                       │   action: "get_excel", │ 6. 执行COM调用       │
       │                       │   requestId: "req_1"   │    获取Excel数据     │
       │                       │ }                      │                      │
       │                       │                        │                      │
       │                       │ 7. 接收数据            │                      │
       │                       │←───────────────────────┤                      │
       │                       │ {                      │                      │
       │                       │   requestId: "req_1"   │                      │
       │                       │   data: {...}          │                      │
       │                       │ }                      │                      │
       │                       │                        │                      │
       │                       │ 8. submit_result()     │                      │
       │                       │    (唤醒Future)        │                      │
       │                       │                        │                      │
       │ 9. Future解除阻塞     │                        │                      │
       │    获得数据           │                        │                      │
       │                       │                        │                      │
       │ 10. POST数据给AI Run  │                        │                      │
       │←──────────────────────┤                        │                      │
       │                       │                        │                      │
       │ 11. 继续执行          │                        │                      │
       │     使用Excel数据     │                        │                      │
       │                       │                        │                      │
```

## 详细设计

### 1. Backend Executor 改造

#### 1.1 处理 cua_request 事件

**文件**: `executor.py`

```python
async def execute(
    self,
    workflow_id: str,
    user_input: str,
    interaction_manager: Optional[WorkflowInteractionManager] = None,
    **kwargs
) -> AsyncGenerator[Dict[str, Any], None]:
    """执行工作流"""

    # ... 现有代码 ...

    # 调用 AI Run 服务
    async for event in self.ai_run_client.stream_computer_use_action(...):
        event_type = event.get("type")

        # === 新增：处理 cua_request ===
        if event_type == "cua_request":
            # 处理 cua_request
            await self._handle_cua_request(
                event,
                interaction_manager,
                on_frontend_event=lambda e: yield e  # 发给前端显示
            )
        else:
            # 其他事件正常转发
            yield event

async def _handle_cua_request(
    self,
    request_event: Dict[str, Any],
    interaction_manager: WorkflowInteractionManager,
    on_frontend_event: Callable
):
    """
    处理 cua_request 事件

    职责：
    1. 转发给前端显示（让用户看到 AI 在请求什么）
    2. 通过 interaction_manager 向 Local Engine 请求数据
    3. 将数据发送回 AI Run
    """
    request_id = request_event.get("requestId")
    request_type = request_event.get("requestType")
    params = request_event.get("params", {})
    timeout = request_event.get("timeout", 60)

    logger.info(f"[Executor] 处理 cua_request: {request_id}, type: {request_type}")

    # 1. 转发给前端显示
    await on_frontend_event(request_event)

    # 2. 根据请求类型，调用 Local Engine
    try:
        if not interaction_manager:
            raise ValueError("interaction_manager is required for cua_request")

        # 生成 Local Engine 请求
        local_engine_request_id, local_engine_event = self._make_local_engine_request(
            request_type=request_type,
            params=params,
            original_request_id=request_id
        )

        # （可选）发送"正在获取数据"的提示给前端
        await on_frontend_event({
            "type": "text",
            "delta": f"\n[获取数据] {self._get_request_description(request_type)}...\n"
        })

        # 3. 等待 Local Engine 返回数据
        result_data = await interaction_manager.wait_for_result(
            local_engine_request_id,
            timeout=timeout
        )

        # 4. 验证数据
        validated_data = self._validate_request_result(request_type, result_data)

        # 5. 将数据发送给 AI Run
        await self._send_data_to_ai_run(request_id, validated_data)

        logger.info(f"[Executor] cua_request {request_id} 处理成功")

    except asyncio.TimeoutError:
        error_msg = f"请求超时：{request_type}"
        logger.error(f"[Executor] cua_request {request_id} 超时")

        # 通知 AI Run 超时
        await self._send_error_to_ai_run(request_id, error_msg)

        # （可选）通知前端
        await on_frontend_event({
            "type": "error",
            "content": error_msg
        })

    except Exception as e:
        error_msg = f"请求失败：{str(e)}"
        logger.error(f"[Executor] cua_request {request_id} 失败: {e}", exc_info=True)

        # 通知 AI Run 错误
        await self._send_error_to_ai_run(request_id, error_msg)

        # 通知前端
        await on_frontend_event({
            "type": "error",
            "content": error_msg
        })

def _make_local_engine_request(
    self,
    request_type: str,
    params: Dict[str, Any],
    original_request_id: str
) -> Tuple[str, Dict[str, Any]]:
    """
    生成 Local Engine 请求

    将 cua_request 转换为 Local Engine 能理解的格式
    """
    import uuid

    local_request_id = f"local_{uuid.uuid4().hex[:8]}"

    # 根据请求类型，生成不同的 Local Engine 动作
    action_map = {
        "excel_snapshot": {
            "action": "get_excel_snapshot",
            "params": {
                "file_path": params.get("file_path"),
                "snapshot_type": params.get("snapshot_type", "full"),
                "include_formulas": params.get("include_formulas", True),
                "include_charts": params.get("include_charts", True),
            }
        },
        "autocad_layers": {
            "action": "get_autocad_layers",
            "params": {
                "drawing_path": params.get("drawing_path"),
                "layer_filter": params.get("layer_filter"),
            }
        },
        "word_context": {
            "action": "get_word_context",
            "params": {
                "document_path": params.get("document_path"),
                "include_styles": params.get("include_styles", True),
            }
        },
        # ... 更多类型
    }

    action_config = action_map.get(request_type)
    if not action_config:
        raise ValueError(f"Unsupported request type: {request_type}")

    # 生成事件（发送给 Local Engine）
    event = {
        "type": "client_action_request",
        "requestId": local_request_id,
        "action": action_config["action"],
        "params": action_config["params"],
        # 保存原始请求ID，用于关联
        "metadata": {
            "cua_request_id": original_request_id
        }
    }

    return local_request_id, event

async def _send_data_to_ai_run(
    self,
    request_id: str,
    data: Dict[str, Any]
):
    """将数据发送给 AI Run"""
    url = f"{self.ai_run_url}/ai-run/request-response/{request_id}"

    async with aiohttp.ClientSession() as session:
        async with session.post(
            url,
            json={"data": data, "error": None},
            headers={"Content-Type": "application/json"}
        ) as resp:
            if resp.status != 200:
                raise Exception(f"Failed to send data to AI Run: {resp.status}")

async def _send_error_to_ai_run(
    self,
    request_id: str,
    error_message: str
):
    """通知 AI Run 请求失败"""
    url = f"{self.ai_run_url}/ai-run/request-response/{request_id}"

    async with aiohttp.ClientSession() as session:
        async with session.post(
            url,
            json={"data": None, "error": error_message},
            headers={"Content-Type": "application/json"}
        ) as resp:
            if resp.status != 200:
                logger.error(f"Failed to send error to AI Run: {resp.status}")

def _validate_request_result(
    self,
    request_type: str,
    result_data: Any
) -> Dict[str, Any]:
    """
    验证 Local Engine 返回的数据

    确保数据格式正确，必要时进行转换
    """
    if not result_data:
        raise ValueError(f"Empty result for request type: {request_type}")

    # 根据类型进行验证
    if request_type == "excel_snapshot":
        # 验证 Excel 快照数据格式
        if not isinstance(result_data, dict):
            raise ValueError("Excel snapshot must be a dict")

        required_fields = ["sheets", "workbook_name"]
        for field in required_fields:
            if field not in result_data:
                raise ValueError(f"Missing field in Excel snapshot: {field}")

    elif request_type == "autocad_layers":
        # 验证 AutoCAD 图层数据
        if not isinstance(result_data, dict) or "layers" not in result_data:
            raise ValueError("AutoCAD layers must contain 'layers' field")

    # ... 更多验证

    return result_data

def _get_request_description(self, request_type: str) -> str:
    """获取请求的描述文本（用于前端显示）"""
    descriptions = {
        "excel_snapshot": "获取 Excel 文件数据",
        "autocad_layers": "获取 AutoCAD 图层信息",
        "word_context": "获取 Word 文档上下文",
        "screenshot_region": "获取屏幕区域截图",
    }
    return descriptions.get(request_type, "获取数据")
```

### 2. AI Run 服务端（保持不变）

AI Run 端的实现和之前的设计一样，使用 `RequestManager` + `asyncio.Future`：

```python
# app_async_langchain.py

# 全局请求管理器
request_manager = RequestManager()

# 回调端点
@app.post("/ai-run/request-response/{request_id}")
async def receive_request_response(request_id: str, data: dict):
    """接收来自 Backend 的数据响应"""
    try:
        if data.get("error"):
            request_manager.reject_request(request_id, data["error"])
        else:
            request_manager.resolve_request(request_id, data["data"])

        return {"status": "ok", "request_id": request_id}
    except Exception as e:
        return {"status": "error", "message": str(e)}, 400

# 在 Node 中使用
async def excel_analysis_node(...):
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

    # 创建 Future
    future = request_manager.create_request(request_id)

    # 发出请求
    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": "excel_snapshot",
        "params": {...},
        "timeout": 60
    }

    # 等待数据
    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)

        # 使用数据继续处理
        result = analyze_excel(excel_data)
        yield {"type": "cua_update", "content": result, ...}

    except TimeoutError:
        yield {"type": "error", "content": "Excel 数据获取超时"}
```

### 3. Local Engine 扩展

#### 3.1 新增动作类型

**文件**: `local_engine/actions.py`

```python
# 新增的动作类型
class LocalEngineActions:
    """Local Engine 支持的动作"""

    SCREENSHOT = "screenshot"
    SCREEN_INFO = "screen_info"

    # === 新增：CUA Request 相关动作 ===
    GET_EXCEL_SNAPSHOT = "get_excel_snapshot"
    GET_AUTOCAD_LAYERS = "get_autocad_layers"
    GET_WORD_CONTEXT = "get_word_context"
    GET_SCREENSHOT_REGION = "get_screenshot_region"

# 实现
async def handle_get_excel_snapshot(params: dict) -> dict:
    """获取 Excel 文件快照"""
    import win32com.client

    file_path = params.get("file_path")
    snapshot_type = params.get("snapshot_type", "full")
    include_formulas = params.get("include_formulas", True)
    include_charts = params.get("include_charts", True)

    # 打开 Excel
    excel = win32com.client.Dispatch("Excel.Application")
    excel.Visible = False
    workbook = excel.Workbooks.Open(file_path)

    try:
        snapshot = {
            "workbook_name": workbook.Name,
            "sheets": []
        }

        # 遍历所有工作表
        for sheet in workbook.Sheets:
            sheet_data = {
                "name": sheet.Name,
                "used_range": {
                    "rows": sheet.UsedRange.Rows.Count,
                    "columns": sheet.UsedRange.Columns.Count
                }
            }

            if snapshot_type == "full":
                # 获取所有单元格数据
                used_range = sheet.UsedRange
                sheet_data["values"] = [[cell.Value for cell in row] for row in used_range.Rows]

                if include_formulas:
                    sheet_data["formulas"] = [[cell.Formula for cell in row] for row in used_range.Rows]

            if include_charts:
                # 获取图表信息
                sheet_data["charts"] = [
                    {
                        "name": chart.Name,
                        "type": chart.ChartType
                    }
                    for chart in sheet.ChartObjects()
                ]

            snapshot["sheets"].append(sheet_data)

        return snapshot

    finally:
        workbook.Close(SaveChanges=False)
        excel.Quit()

async def handle_get_autocad_layers(params: dict) -> dict:
    """获取 AutoCAD 图层信息"""
    import win32com.client

    drawing_path = params.get("drawing_path")
    layer_filter = params.get("layer_filter")

    # 连接 AutoCAD
    acad = win32com.client.Dispatch("AutoCAD.Application")
    doc = acad.Documents.Open(drawing_path)

    try:
        layers = []
        for layer in doc.Layers:
            if layer_filter and layer_filter not in layer.Name:
                continue

            layers.append({
                "name": layer.Name,
                "color": layer.Color,
                "linetype": layer.Linetype,
                "on": layer.LayerOn,
                "frozen": layer.Freeze
            })

        return {
            "drawing_name": doc.Name,
            "layers": layers
        }

    finally:
        doc.Close(SaveChanges=False)
```

### 4. 请求类型定义

**文件**: `shared/request_types.py`

```python
from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel

class CUARequestType(str, Enum):
    """CUA 请求类型"""
    EXCEL_SNAPSHOT = "excel_snapshot"
    AUTOCAD_LAYERS = "autocad_layers"
    AUTOCAD_ENTITIES = "autocad_entities"
    WORD_CONTEXT = "word_context"
    SCREENSHOT_REGION = "screenshot_region"
    CLIPBOARD_CONTENT = "clipboard_content"

class ExcelSnapshotParams(BaseModel):
    """Excel 快照请求参数"""
    file_path: str
    snapshot_type: str = "full"  # full, partial, formulas_only
    specific_sheet: Optional[str] = None
    include_formulas: bool = True
    include_charts: bool = True
    include_pivot_tables: bool = False

class AutoCADLayersParams(BaseModel):
    """AutoCAD 图层请求参数"""
    drawing_path: str
    layer_filter: Optional[str] = None  # 正则表达式过滤
    include_properties: bool = True

class WordContextParams(BaseModel):
    """Word 上下文请求参数"""
    document_path: str
    include_styles: bool = True
    include_toc: bool = True
    include_comments: bool = False

# Excel 快照结果格式
class ExcelSnapshotResult(BaseModel):
    """Excel 快照结果"""
    workbook_name: str
    sheets: list[dict]  # 每个 sheet 的数据
    metadata: Optional[dict] = None
```

## 时序图

### 成功场景

```mermaid
sequenceDiagram
    participant Node as AI Run Node
    participant AIMgr as RequestManager
    participant Backend as Backend Executor
    participant IMgr as InteractionManager
    participant LE as Local Engine
    participant UI as 前端UI

    Node->>AIMgr: create_request(req_id)
    Node->>Backend: yield cua_request
    Note over Node: await Future (阻塞)

    Backend->>UI: 转发 cua_request (显示)
    Backend->>IMgr: wait_for_result(local_req_id)
    Backend->>LE: POST /execute {action: get_excel}
    Note over Backend: await Future (阻塞)

    LE->>LE: 执行 Excel COM 调用
    LE->>IMgr: submit_result(local_req_id, data)
    IMgr->>Backend: Future 唤醒

    Backend->>Backend: validate_result()
    Backend->>AIMgr: POST /ai-run/response/{req_id}
    AIMgr->>Node: Future 唤醒

    Node->>UI: yield cua_update (使用数据)
```

## 关键改进点

### 1. 复用现有基础设施

✅ **复用 `interaction_manager`**
- 不需要新的 Future 管理机制
- 不需要新的回调端点
- 统一的异步等待模式

### 2. 清晰的职责分离

- **AI Run Node**：发出请求，等待数据，使用数据
- **Backend Executor**：
  - 转发事件给前端（显示）
  - 调用 Local Engine（获取数据）
  - 转发数据给 AI Run
- **Local Engine**：执行实际操作（COM 调用等）
- **前端 UI**：显示请求状态

### 3. 错误处理完善

- 超时处理（可配置）
- 数据验证
- 降级策略

## 下一步讨论

1. **请求类型完整性**
   - 是否需要支持其他类型（PDF、图片、剪贴板等）？
   - 每种类型的参数是否完整？

2. **Local Engine 能力**
   - Local Engine 是否已经支持这些操作？
   - 是否需要新增 COM 接口封装？

3. **数据大小限制**
   - Excel 文件可能很大，是否需要压缩或分块传输？
   - 是否需要流式传输大数据？

4. **并发请求**
   - 一个 Node 可能同时请求多个数据源
   - 如何优化并发性能？

5. **错误恢复**
   - 如果 Excel 文件被占用怎么办？
   - 如果 AutoCAD 未启动怎么办？
