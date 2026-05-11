# CUA Request 设计方案

## 背景

### 架构概览

```
┌─────────┐         SSE          ┌────────────────────┐         SSE          ┌────────────────┐
│  前端   │ ←─────────────────── │ Engineering Agent  │ ←─────────────────── │  AI Run 服务   │
│         │   event stream       │   Backend          │   event stream       │  (Workflow)    │
│         │                       │  - executor.py     │                       │                │
└─────────┘                       └────────────────────┘                       └────────────────┘
     ↑                                      ↑                                          │
     │                                      │                                          │
     │         HTTP POST                    │         HTTP POST                        │
     │      (data response)                 │      (data response)                     │
     └──────────────────────────────────────┘                                          │
                                                                                        │
                                            需要时：发出 cua_request ─────────────────┘
```

### 问题场景

AI Run 在执行 workflow 时，某些 node 需要特定信息才能继续：

**示例1：Excel 数据分析 Node**
- Node 需要分析 Excel 文件
- 需要获取 Excel 的完整数据快照（包括公式、图表）
- 数据来源：前端客户端的 Excel 应用程序

**示例2：AutoCAD 图纸分析 Node**
- Node 需要分析 CAD 图纸
- 需要获取图层信息、实体列表等
- 数据来源：前端客户端的 AutoCAD 应用程序

**示例3：Word 文档上下文 Node**
- Node 需要理解当前文档上下文
- 需要获取文档结构、样式信息
- 数据来源：前端客户端的 Word 应用程序

### 核心挑战

1. **单向通信限制**：SSE 是单向的（服务器 → 客户端），无法直接从客户端获取数据
2. **流式中断**：AI Run 需要"暂停"流式输出，等待数据返回
3. **状态同步**：需要在 AI Run、Backend、前端之间同步请求状态
4. **超时处理**：如果前端无法提供数据，需要超时机制

## 设计方案对比


### 方案2：回调端点 + 异步等待 ✅ (推荐)

```
AI Run                    Backend                   前端
  │                          │                        │
  ├─ cua_request ─────────→ │                        │
  │  (requestId: "req_1")    │                        │
  │                          ├─ 转发 ──────────────→ │
  │                          │                        │
  │  [异步等待]              │                        │
  │  await future            │  [等待前端响应]        │
  │                          │                        │
  │                          │ ←─ POST /response ─── │
  │                          │    {requestId, data}   │
  │                          │                        │
  │  [future.set_result]     │                        │
  │ ← 数据就绪 ──────────────┤                        │
  │                          │                        │
  └─ 继续执行                │                        │
```

**实现机制**：
```python
# AI Run 内部
request_futures = {}  # {requestId: asyncio.Future}

# 发出请求时
future = asyncio.Future()
request_futures["req_1"] = future

yield {"type": "cua_request", "requestId": "req_1", ...}

# 等待数据
data = await future  # 阻塞，等待 future 被设置

# Backend 回调端点
@app.post("/ai-run/response/{request_id}")
async def receive_data(request_id: str, data: dict):
    # 通知 AI Run
    future = request_futures.get(request_id)
    if future:
        future.set_result(data)
```

**优点**：
- ✅ 实时响应，无轮询开销
- ✅ 使用 Python 原生的 asyncio
- ✅ 清晰的异步流程

**缺点**：
- ⚠️ 需要暴露回调端点
- ⚠️ 需要管理 Future 状态

### 2. 核心组件设计

#### 2.1 AI Run 服务端

**文件**: `app_async_langchain.py`

```python
from typing import Dict
import asyncio

# 全局请求管理器
class RequestManager:
    """管理 cua_request 的异步等待"""

    def __init__(self):
        self.pending_requests: Dict[str, asyncio.Future] = {}
        self.request_timeout = 60  # 默认60秒超时

    def create_request(self, request_id: str) -> asyncio.Future:
        """创建一个新的请求并返回 Future"""
        future = asyncio.Future()
        self.pending_requests[request_id] = future
        return future

    def resolve_request(self, request_id: str, data: dict):
        """解决请求，设置 Future 的结果"""
        future = self.pending_requests.pop(request_id, None)
        if future and not future.done():
            future.set_result(data)

    def reject_request(self, request_id: str, error: str):
        """拒绝请求，设置 Future 的异常"""
        future = self.pending_requests.pop(request_id, None)
        if future and not future.done():
            future.set_exception(Exception(error))

    async def wait_for_response(
        self,
        request_id: str,
        timeout: int = None
    ) -> dict:
        """等待请求响应（带超时）"""
        future = self.pending_requests.get(request_id)
        if not future:
            raise ValueError(f"Request {request_id} not found")

        try:
            return await asyncio.wait_for(
                future,
                timeout=timeout or self.request_timeout
            )
        except asyncio.TimeoutError:
            self.pending_requests.pop(request_id, None)
            raise TimeoutError(f"Request {request_id} timed out")

# 全局实例
request_manager = RequestManager()

# 回调端点
@app.post("/ai-run/request-response/{request_id}")
async def receive_request_response(request_id: str, data: dict):
    """
    接收来自 Backend 的数据响应

    Request body:
    {
        "data": {...},  # 实际数据
        "error": null   # 或错误信息
    }
    """
    try:
        if data.get("error"):
            request_manager.reject_request(request_id, data["error"])
        else:
            request_manager.resolve_request(request_id, data["data"])

        return {"status": "ok", "request_id": request_id}

    except Exception as e:
        return {"status": "error", "message": str(e)}, 400
```

**在 Node 中使用**：

```python
# 在需要数据的 Node 中
async def excel_analysis_node(...):
    """Excel 数据分析节点"""

    # 1. 生成请求ID
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

    # 2. 创建 Future
    future = request_manager.create_request(request_id)

    # 3. 发出 cua_request 事件
    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": "excel_snapshot",
        "params": {
            "file_path": "C:\\Reports\\sales_data.xlsx",
            "snapshot_type": "full",
            "include_formulas": True,
        },
        "timeout": 60
    }

    # 4. 等待响应（阻塞，但不阻塞整个事件循环）
    try:
        excel_data = await request_manager.wait_for_response(
            request_id,
            timeout=60
        )

        # 5. 使用数据继续处理
        analysis_result = analyze_excel_data(excel_data)

        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": analysis_result,
            "kind": "actor"
        }

    except TimeoutError:
        # 超时处理
        yield {
            "type": "error",
            "content": f"Request {request_id} timed out"
        }

    except Exception as e:
        # 错误处理
        yield {
            "type": "error",
            "content": f"Failed to get Excel data: {str(e)}"
        }
```

#### 2.2 Backend Executor

**文件**: `executor.py`

```python
class AIRunWorkflowExecutor:
    """工作流执行器 - 增强版，支持 cua_request"""

    def __init__(self, ai_run_url: str = None):
        self.ai_run_url = ai_run_url or os.getenv("AI_RUN_URL")
        self.ai_run_client = AIRunClient(base_url=self.ai_run_url)

        # cua_request 响应队列
        self.pending_requests: Dict[str, asyncio.Queue] = {}

    async def execute_workflow_with_interaction(
        self,
        workflow_run_id: str,
        initial_input: dict,
        on_event: Callable,  # 事件回调（发送给前端）
    ):
        """
        执行工作流，支持交互式请求

        Args:
            workflow_run_id: 工作流运行ID
            initial_input: 初始输入
            on_event: 事件回调函数，用于发送事件给前端
        """

        # 调用 AI Run 服务的流式端点
        async for event in self.ai_run_client.stream_computer_use_action(
            instruction=initial_input.get("query"),
            screenshot_base64=initial_input.get("screenshot"),
            task_id=workflow_run_id,
            # ...
        ):
            event_type = event.get("type")

            # 处理 cua_request
            if event_type == "cua_request":
                await self._handle_cua_request(event, on_event)

            # 其他事件直接转发给前端
            else:
                await on_event(event)

    async def _handle_cua_request(
        self,
        request_event: dict,
        on_event: Callable
    ):
        """
        处理 cua_request 事件

        流程:
        1. 转发请求给前端
        2. 等待前端响应
        3. 将响应发送给 AI Run
        """
        request_id = request_event.get("requestId")

        # 1. 创建响应队列
        response_queue = asyncio.Queue(maxsize=1)
        self.pending_requests[request_id] = response_queue

        # 2. 转发给前端
        await on_event(request_event)

        # 3. 等待前端响应（带超时）
        timeout = request_event.get("timeout", 60)

        try:
            # 阻塞等待前端通过 handle_request_response 提供数据
            response_data = await asyncio.wait_for(
                response_queue.get(),
                timeout=timeout
            )

            # 4. 将响应发送给 AI Run
            await self._send_response_to_ai_run(request_id, response_data)

        except asyncio.TimeoutError:
            # 超时 - 通知 AI Run
            await self._send_response_to_ai_run(
                request_id,
                {"error": f"Request {request_id} timed out"}
            )

        finally:
            # 清理
            self.pending_requests.pop(request_id, None)

    async def handle_request_response(
        self,
        request_id: str,
        data: dict
    ):
        """
        接收来自前端的数据响应

        这个方法会被 API 端点调用
        """
        queue = self.pending_requests.get(request_id)
        if queue:
            await queue.put(data)
        else:
            logger.warning(f"No pending request for {request_id}")

    async def _send_response_to_ai_run(
        self,
        request_id: str,
        data: dict
    ):
        """将响应数据发送给 AI Run"""
        url = f"{self.ai_run_url}/ai-run/request-response/{request_id}"

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json={"data": data}) as resp:
                if resp.status != 200:
                    logger.error(f"Failed to send response to AI Run: {resp.status}")
```

#### 2.3 Backend API 端点

**文件**: `backend/app/controllers/workflow_api.py`

```python
from flask import request, jsonify

# 全局 executor 实例（或从依赖注入获取）
executor = AIRunWorkflowExecutor()

@app.post("/api/workflow/request-response/<request_id>")
async def handle_workflow_request_response(request_id: str):
    """
    接收来自前端的 cua_request 响应数据

    Request body:
    {
        "data": {
            // Excel 数据、AutoCAD 数据等
        },
        "error": null  // 或错误信息
    }
    """
    try:
        body = request.get_json()

        # 将数据传递给 executor
        await executor.handle_request_response(request_id, body)

        return jsonify({"status": "ok"}), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400
```

#### 2.4 前端处理

**文件**: `frontend/workflow-executor.ts`

```typescript
class WorkflowExecutor {
  private eventSource: EventSource;

  async executeWorkflow(workflowId: string, input: any) {
    // 连接 SSE
    this.eventSource = new EventSource(`/api/workflow/stream/${workflowId}`);

    this.eventSource.onmessage = (event) => {
      const data = JSON.parse(event.data);

      switch (data.type) {
        case 'cua_request':
          this.handleCUARequest(data);
          break;

        case 'cua_delta':
          this.displayThinking(data);
          break;

        // ... 其他事件
      }
    };
  }

  private async handleCUARequest(requestEvent: any) {
    const { requestId, requestType, params } = requestEvent;

    try {
      // 1. 根据请求类型获取数据
      let responseData;

      switch (requestType) {
        case 'excel_snapshot':
          responseData = await this.getExcelSnapshot(params);
          break;

        case 'autocad_layers':
          responseData = await this.getAutoCADLayers(params);
          break;

        case 'word_context':
          responseData = await this.getWordContext(params);
          break;

        default:
          throw new Error(`Unknown request type: ${requestType}`);
      }

      // 2. 发送响应给 Backend
      await fetch(`/api/workflow/request-response/${requestId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: responseData })
      });

    } catch (error) {
      // 发送错误响应
      await fetch(`/api/workflow/request-response/${requestId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          data: null,
          error: error.message
        })
      });
    }
  }

  private async getExcelSnapshot(params: any): Promise<any> {
    // 调用前端的 Excel COM 接口获取数据
    const excelApp = new ActiveXObject("Excel.Application");
    const workbook = excelApp.Workbooks.Open(params.file_path);

    // 提取数据...
    const snapshot = {
      sheets: [...],
      formulas: [...],
      charts: [...]
    };

    workbook.Close();
    return snapshot;
  }
}
```

### 3. 请求类型定义

```python
# useit_ai_run/events/request_types.py

from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel

class RequestType(str, Enum):
    """支持的请求类型"""
    EXCEL_SNAPSHOT = "excel_snapshot"
    AUTOCAD_LAYERS = "autocad_layers"
    AUTOCAD_ENTITIES = "autocad_entities"
    WORD_CONTEXT = "word_context"
    SCREENSHOT_REGION = "screenshot_region"
    CLIPBOARD_CONTENT = "clipboard_content"

class CUARequestParams(BaseModel):
    """CUA 请求参数基类"""
    pass

class ExcelSnapshotParams(CUARequestParams):
    """Excel 快照请求参数"""
    file_path: str
    snapshot_type: str = "full"  # full, partial, formulas_only
    specific_sheet: Optional[str] = None
    include_formulas: bool = True
    include_charts: bool = True

class AutoCADLayersParams(CUARequestParams):
    """AutoCAD 图层请求参数"""
    drawing_path: str
    layer_filter: Optional[str] = None

class WordContextParams(CUARequestParams):
    """Word 上下文请求参数"""
    document_path: str
    include_styles: bool = True
    include_toc: bool = True
```

### 4. 错误处理

```python
class CUARequestError(Exception):
    """CUA 请求错误基类"""
    pass

class CUARequestTimeout(CUARequestError):
    """请求超时"""
    pass

class CUARequestRejected(CUARequestError):
    """请求被拒绝"""
    pass

class CUARequestInvalidData(CUARequestError):
    """返回数据无效"""
    pass

# 在 Node 中使用
try:
    data = await request_manager.wait_for_response(request_id)
except CUARequestTimeout:
    yield {"type": "error", "content": "数据获取超时"}
except CUARequestRejected as e:
    yield {"type": "error", "content": f"请求被拒绝: {e}"}
```

## 时序图

### 成功场景

```mermaid
sequenceDiagram
    participant Node as AI Run Node
    participant Mgr as RequestManager
    participant API as AI Run API
    participant Backend as Backend Executor
    participant Frontend as 前端

    Node->>Mgr: create_request(req_id)
    Mgr-->>Node: Future

    Node->>Frontend: yield cua_request
    Note over Node: await Future (阻塞)

    Frontend->>Frontend: 获取Excel数据
    Frontend->>Backend: POST /response {data}
    Backend->>API: POST /ai-run/response/{req_id}
    API->>Mgr: resolve_request(req_id, data)
    Mgr->>Node: Future.set_result(data)

    Note over Node: Future 解除阻塞
    Node->>Frontend: yield cua_update (使用数据)
```

### 超时场景

```mermaid
sequenceDiagram
    participant Node as AI Run Node
    participant Mgr as RequestManager
    participant Frontend as 前端

    Node->>Mgr: create_request(req_id)
    Node->>Frontend: yield cua_request
    Note over Node: await Future (60s超时)

    Note over Frontend: 60秒内未响应

    Note over Node: asyncio.TimeoutError
    Mgr->>Mgr: cleanup(req_id)
    Node->>Frontend: yield error (超时)
```

## 优势与风险

### 优势

1. ✅ **最小改动**：基于现有 SSE 架构
2. ✅ **实时性好**：asyncio.Future 高效
3. ✅ **类型安全**：使用 Pydantic 定义请求参数
4. ✅ **超时保护**：防止无限等待
5. ✅ **错误处理**：完善的异常机制

### 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|---------|
| Future 泄露 | 内存泄露 | 超时自动清理 |
| 并发请求冲突 | 数据错乱 | 使用唯一 request_id |
| 前端崩溃 | AI Run 永久等待 | 超时机制 + 健康检查 |
| 网络分区 | 请求丢失 | 重试机制 + 幂等性 |

## 下一步

1. **讨论确认**：确认这个方案是否符合需求
2. **细化设计**：讨论特定请求类型的数据格式
3. **原型实现**：实现一个简单的 Excel 请求示例
4. **测试验证**：端到端测试

## 参考

- [asyncio Future 文档](https://docs.python.org/3/library/asyncio-future.html)
- [Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
- [Pydantic 文档](https://docs.pydantic.dev/)
