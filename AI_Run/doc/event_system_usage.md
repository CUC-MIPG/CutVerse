# AI Run 事件系统使用指南

## 快速开始

### 1. 基本使用

在 Flask API 中集成事件系统：

```python
from useit_ai_run.events import StreamEventManager, EventFilter
from useit_ai_run.loop import useit_loop_async_langchain

async def generate_ai_run_events(run_instance_id: str, ...):
    """生成AI Run事件流"""

    # 1. 创建事件管理器
    stream_manager = StreamEventManager(trace_id=run_instance_id)

    # 2. 调用业务逻辑获取原始事件流
    raw_event_stream = useit_loop_async_langchain(
        flow_processor=flow_processor,
        query=query,
        # ... 其他参数
    )

    # 3. 转换为标准事件流
    standard_event_stream = stream_manager.stream_events(raw_event_stream)

    # 4. 过滤前端可见事件
    frontend_event_stream = EventFilter.filter_for_frontend(standard_event_stream)

    # 5. yield标准格式事件
    async for event in frontend_event_stream:
        yield event.dict()
```

### 2. SSE响应

创建 Server-Sent Events 响应：

```python
from flask import Response, stream_with_context
import json

@app.route('/api/ai-run/stream/<run_instance_id>', methods=['POST'])
async def ai_run_stream(run_instance_id: str):
    """流式AI Run API"""

    async def sse_generator():
        async for event_dict in generate_ai_run_events(run_instance_id):
            # SSE格式: data: <json>\n\n
            yield f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"

        # 结束标记
        yield "data: [DONE]\n\n"

    return Response(
        stream_with_context(sse_generator()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        }
    )
```

## 事件类型说明

### 1. 文本事件 (text)

用于向前端发送文本说明：

```python
from useit_ai_run.events import TextEvent

event = TextEvent(delta="好的，我来帮您操作。\n")
```

前端接收：
```json
{"type": "text", "delta": "好的，我来帮您操作。\n", "timestamp": 1234567890.123, "trace_id": "trace_..."}
```

### 2. CUA事件系列

#### CUA Start (cua_start)

```python
from useit_ai_run.events import CUAStartEvent

event = CUAStartEvent(
    cuaId="cua_1",
    step=1,
    title="第1步：点击搜索框",
    screenshotIndex=0
)
```

#### CUA Delta (cua_delta)

思考过程增量：

```python
from useit_ai_run.events import CUADeltaEvent

# Planner思考
event = CUADeltaEvent(
    cuaId="cua_1",
    reasoning="我看到了界面上有一个搜索框...",
    kind="planner"
)

# Actor思考
event = CUADeltaEvent(
    cuaId="cua_1",
    reasoning="准备点击坐标(500, 100)...",
    kind="actor"
)
```

#### CUA Update (cua_update)

动作更新：

```python
from useit_ai_run.events import CUAUpdateEvent

event = CUAUpdateEvent(
    cuaId="cua_1",
    content={
        "type": "click",
        "x": 500,
        "y": 100
    },
    kind="actor"
)
```

#### CUA Request (cua_request)

请求客户端数据：

```python
from useit_ai_run.events import CUARequestEvent

# 请求Excel数据
event = CUARequestEvent(
    cuaId="cua_2",
    requestId="req_excel_1",
    requestType="excel_snapshot",
    params={
        "file_path": "C:\\Reports\\data.xlsx",
        "application": "excel",
        "snapshot_type": "full"
    },
    timeout=60
)
```

#### CUA End (cua_end)

```python
from useit_ai_run.events import CUAEndEvent

event = CUAEndEvent(
    cuaId="cua_1",
    status="completed",
    title="点击搜索框",
    action={"type": "click", "x": 500, "y": 100}
)
```

### 3. 错误事件 (error)

```python
from useit_ai_run.events import ErrorEvent

event = ErrorEvent(
    content="操作失败：元素未找到",
    error_code="ELEMENT_NOT_FOUND",
    details={"element_id": "search_box"}
)
```

## 高级用法

### 1. 自定义事件过滤

只保留特定类型的事件：

```python
from useit_ai_run.events import EventFilter

# 只保留CUA相关事件
cua_events = EventFilter.filter_by_type(
    event_stream,
    event_types={"cua_start", "cua_delta", "cua_update", "cua_end"}
)

# 只保留特定CUA的事件
cua_1_events = EventFilter.filter_by_cua_id(event_stream, cua_id="cua_1")
```

### 2. 事件统计

获取事件流统计信息：

```python
stream_manager = StreamEventManager()

# ... 处理事件流 ...

stats = stream_manager.get_stats()
print(f"Total events: {stats['total_events']}")
print(f"Event types: {stats['event_type_stats']}")
```

### 3. 日志记录

所有内部事件会自动记录到日志：

```python
import logging

# 配置日志级别
logging.basicConfig(level=logging.DEBUG)

# 后端事件会记录为DEBUG级别
# 错误事件会记录为ERROR级别
```

## 事件流示例

完整的事件流示例（处理一个简单的点击操作）：

```python
async def example_event_flow():
    """示例：完整的事件流"""

    # 1. 文本说明
    yield TextEvent(delta="开始执行操作...\n")

    # 2. 请求截图
    yield ClientRequestEvent(requestId="req_1", action="screenshot")

    # 3. CUA开始
    yield CUAStartEvent(cuaId="cua_1", step=1, title="点击按钮", screenshotIndex=0)

    # 4. Planner思考
    yield CUADeltaEvent(cuaId="cua_1", reasoning="分析界面...", kind="planner")
    yield CUADeltaEvent(cuaId="cua_1", reasoning="找到目标按钮...", kind="planner")

    # 5. Actor生成动作
    yield CUADeltaEvent(cuaId="cua_1", reasoning="准备点击...", kind="actor")
    yield CUAUpdateEvent(
        cuaId="cua_1",
        content={"type": "click", "x": 500, "y": 100},
        kind="actor"
    )

    # 6. CUA结束
    yield CUAEndEvent(
        cuaId="cua_1",
        status="completed",
        title="点击按钮",
        action={"type": "click", "x": 500, "y": 100}
    )

    # 7. 文本总结
    yield TextEvent(delta="\n操作完成！\n")
```

## 前端集成

### JavaScript/TypeScript 示例

```typescript
// 连接SSE
const eventSource = new EventSource(`/api/ai-run/stream/${runInstanceId}`);

eventSource.onmessage = (event) => {
  if (event.data === '[DONE]') {
    eventSource.close();
    return;
  }

  const eventData = JSON.parse(event.data);

  switch (eventData.type) {
    case 'text':
      appendText(eventData.delta);
      break;

    case 'cua_start':
      createCUACard(eventData.cuaId, eventData.title);
      break;

    case 'cua_delta':
      appendReasoning(eventData.cuaId, eventData.reasoning, eventData.kind);
      break;

    case 'cua_update':
      updateCUAAction(eventData.cuaId, eventData.content);
      break;

    case 'cua_end':
      completeCUA(eventData.cuaId, eventData.status);
      break;

    case 'error':
      showError(eventData.content);
      break;
  }
};
```

## 调试技巧

### 1. 查看所有事件（包括内部事件）

```python
# 不使用过滤器，直接yield所有事件
async for event in stream_manager.stream_events(raw_stream):
    print(f"Event: {event.type} - {event.dict()}")
    yield event.dict()
```

### 2. 记录事件到文件

```python
import json

async def log_events_to_file(event_stream, filename):
    """将事件流记录到文件"""
    with open(filename, 'w', encoding='utf-8') as f:
        async for event in event_stream:
            f.write(json.dumps(event.dict(), ensure_ascii=False) + '\n')
            yield event
```

### 3. 性能监控

```python
stream_manager = StreamEventManager()

# 处理完成后查看统计
stats = stream_manager.get_stats()
events_per_second = stats['total_events'] / stats['elapsed_time']
print(f"Events per second: {events_per_second:.2f}")
```

## 常见问题

### Q1: 如何添加新的事件类型？

在 `events/schemas.py` 中定义新的事件类：

```python
class CustomEvent(BaseStreamEvent):
    type: Literal["custom_event"] = "custom_event"
    custom_field: str
```

在 `events/filter.py` 中添加到前端可见列表（如果需要）：

```python
FRONTEND_VISIBLE_EVENTS = {
    # ... existing events
    "custom_event",
}
```

### Q2: 如何处理大量事件？

使用批处理或采样：

```python
async def batch_events(event_stream, batch_size=10):
    """批量发送事件"""
    batch = []
    async for event in event_stream:
        batch.append(event)
        if len(batch) >= batch_size:
            yield {"type": "batch", "events": [e.dict() for e in batch]}
            batch = []
```

### Q3: 如何确保事件顺序？

事件系统保证顺序：
- 单个CUA内的事件按生成顺序发送
- 使用 `timestamp` 字段进行时间戳标记
- 使用 `trace_id` 追踪整个请求链路
