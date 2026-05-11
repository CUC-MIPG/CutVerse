# 事件系统迁移指南

## 迁移策略

本文档描述如何将现有代码逐步迁移到新的事件系统。

## 迁移阶段

### 阶段1：基础设施搭建 ✅ (已完成)

- [x] 创建事件Schema定义
- [x] 实现EventAdapter
- [x] 实现StreamEventManager
- [x] 实现EventFilter

### 阶段2：API层集成 (进行中)

#### 2.1 修改 Flask API

**原始代码** (`airun_backend.py`):

```python
# ConsoleAiRunDispatchInputApi 当前是同步的
def post(self, run_instance_id: str):
    # ... 同步逻辑
    return response, 200
```

**迁移后代码**:

```python
from useit_ai_run.events import StreamEventManager, EventFilter

class ConsoleAiRunDispatchInputStreamingApi(Resource):
    """新的流式API"""

    @setup_required
    @login_required
    @account_initialization_required
    def post(self, run_instance_id: str):
        """流式处理AI Run请求"""

        async def event_generator():
            # 创建事件管理器
            stream_manager = StreamEventManager(trace_id=run_instance_id)

            # 获取原始事件流
            raw_stream = self._get_raw_event_stream(run_instance_id)

            # 转换并过滤
            standard_stream = stream_manager.stream_events(raw_stream)
            filtered_stream = EventFilter.filter_for_frontend(standard_stream)

            # yield标准事件
            async for event in filtered_stream:
                yield event.dict()

        return self._create_sse_response(event_generator())

    async def _get_raw_event_stream(self, run_instance_id: str):
        """获取原始事件流"""
        # 调用现有的 useit_loop_async_langchain
        async for event in useit_loop_async_langchain(...):
            yield event

    def _create_sse_response(self, event_stream):
        """创建SSE响应"""
        import json
        from flask import Response, stream_with_context

        async def sse_generator():
            async for event_dict in event_stream:
                yield f"data: {json.dumps(event_dict, ensure_ascii=False)}\n\n"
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

#### 2.2 注册新的API端点

在 `controllers/console/__init__.py` 中：

```python
# 保留旧的API（向后兼容）
api.add_resource(ConsoleAiRunDispatchInputApi, '/console/api/ai-run/dispatch/<run_instance_id>')

# 添加新的流式API
api.add_resource(ConsoleAiRunDispatchInputStreamingApi, '/console/api/ai-run/stream/<run_instance_id>')
```

### 阶段3：逐步统一事件生成

#### 3.1 Loop层迁移

**当前代码** (`useit_loop_async_langchain.py`):

```python
# 当前直接yield dict
yield {
    "type": "node_complete",
    "content": {
        "node_id": active_node_id,
        # ...
    }
}
```

**迁移后**:

```python
from useit_ai_run.events import InternalNodeEvent

# 直接生成标准事件
yield InternalNodeEvent(
    type="internal.node_complete",
    node_id=active_node_id,
    node_type=current_node_type,
    metadata={...}
).dict()  # 转为dict以保持接口兼容
```

#### 3.2 Computer Use层迁移

**当前代码** (`computer_use.py`):

```python
yield {
    "type": "cua_delta",
    "cuaId": cua_id,
    "reasoning": "...",
    "role": "planner"
}
```

**迁移后**:

```python
from useit_ai_run.events import CUADeltaEvent

yield CUADeltaEvent(
    cuaId=cua_id,
    reasoning="...",
    kind="planner"
).dict()
```

#### 3.3 Planner/Actor层迁移

**当前代码** (各种planner):

```python
async for planner_event in vlm_gui_planner.plan_streaming(...):
    if planner_event.get("type") == "reasoning_delta":
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": planner_event.get("content", ""),
            "role": "planner"
        }
```

**迁移后**:

```python
from useit_ai_run.events import CUADeltaEvent

async for planner_event in vlm_gui_planner.plan_streaming(...):
    if planner_event.get("type") == "reasoning_delta":
        yield CUADeltaEvent(
            cuaId=cua_id,
            reasoning=planner_event.get("content", ""),
            kind="planner"
        ).dict()
```

### 阶段4：移除Adapter层

当所有层都直接生成标准事件后：

1. 移除 `EventAdapter`
2. 简化 `StreamEventManager`
3. 更新文档

## 向后兼容策略

### 1. 双端点策略

同时提供旧API和新API：

```python
# 旧API（非流式）- 继续工作
/console/api/ai-run/dispatch/<run_instance_id>

# 新API（流式）- 新功能
/console/api/ai-run/stream/<run_instance_id>
```

### 2. 渐进式迁移

前端可以选择使用哪个API：

```typescript
// 旧方式（POST请求）
const response = await fetch(`/console/api/ai-run/dispatch/${runId}`, {
  method: 'POST',
  body: JSON.stringify({content, metadata})
});

// 新方式（SSE）
const eventSource = new EventSource(`/console/api/ai-run/stream/${runId}`);
```

## 测试计划

### 单元测试

```python
# tests/test_events/test_adapter.py

import pytest
from useit_ai_run.events import EventAdapter, CUADeltaEvent

def test_convert_cua_delta_event():
    raw_event = {
        "type": "cua_delta",
        "cuaId": "cua_1",
        "reasoning": "test",
        "role": "planner"
    }

    event = EventAdapter.convert(raw_event, trace_id="test_trace")

    assert isinstance(event, CUADeltaEvent)
    assert event.cuaId == "cua_1"
    assert event.reasoning == "test"
    assert event.kind == "planner"
    assert event.trace_id == "test_trace"
```

### 集成测试

```python
# tests/test_events/test_integration.py

import pytest
from useit_ai_run.events import StreamEventManager, EventFilter

@pytest.mark.asyncio
async def test_event_flow():
    """测试完整的事件流"""

    async def mock_raw_stream():
        yield {"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "Test"}
        yield {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "...", "role": "planner"}
        yield {"type": "cua_end", "cuaId": "cua_1", "status": "completed"}

    manager = StreamEventManager()
    standard_stream = manager.stream_events(mock_raw_stream())
    filtered_stream = EventFilter.filter_for_frontend(standard_stream)

    events = []
    async for event in filtered_stream:
        events.append(event)

    assert len(events) == 3
    assert events[0].type == "cua_start"
    assert events[1].type == "cua_delta"
    assert events[2].type == "cua_end"
```

## 性能优化

### 1. 事件批处理

对于高频事件（如cua_delta），可以批处理发送：

```python
async def batch_cua_delta_events(event_stream, batch_interval=0.1):
    """批量发送CUA delta事件"""
    import asyncio

    batch = []
    last_send_time = time.time()

    async for event in event_stream:
        if event.type == "cua_delta":
            batch.append(event)

            # 每0.1秒或累积10个事件时发送
            if time.time() - last_send_time > batch_interval or len(batch) >= 10:
                # 合并reasoning
                combined_reasoning = "".join([e.reasoning for e in batch])
                yield CUADeltaEvent(
                    cuaId=batch[0].cuaId,
                    reasoning=combined_reasoning,
                    kind=batch[0].kind
                )
                batch = []
                last_send_time = time.time()
        else:
            # 非delta事件直接发送
            if batch:
                # 先发送累积的delta
                combined_reasoning = "".join([e.reasoning for e in batch])
                yield CUADeltaEvent(
                    cuaId=batch[0].cuaId,
                    reasoning=combined_reasoning,
                    kind=batch[0].kind
                )
                batch = []
            yield event
```

### 2. 内存优化

对于大型事件流，避免在内存中累积所有事件：

```python
# ❌ 不好的做法
events = []
async for event in event_stream:
    events.append(event)  # 内存累积
return events

# ✅ 好的做法
async for event in event_stream:
    yield event  # 流式处理，不累积
```

## 监控和日志

### 添加监控指标

```python
import time
from prometheus_client import Counter, Histogram

# 定义指标
event_counter = Counter('ai_run_events_total', 'Total events', ['event_type'])
event_latency = Histogram('ai_run_event_latency_seconds', 'Event processing latency')

class MonitoredStreamEventManager(StreamEventManager):
    """带监控的事件管理器"""

    async def stream_events(self, raw_event_stream):
        async for raw_event in raw_event_stream:
            start_time = time.time()

            standard_event = EventAdapter.convert(raw_event, self.trace_id)

            if standard_event:
                # 记录指标
                event_counter.labels(event_type=standard_event.type).inc()
                event_latency.observe(time.time() - start_time)

                yield standard_event
```

## 回滚计划

如果新系统出现问题，可以快速回滚：

1. 将前端切换回旧API
2. 禁用新的流式端点
3. 继续使用旧的同步API

## 时间表

- **Week 1**: API层集成和测试
- **Week 2**: Loop层迁移
- **Week 3**: Computer Use层迁移
- **Week 4**: Planner/Actor层迁移
- **Week 5**: 性能优化和监控
- **Week 6**: 移除Adapter层

## 检查清单

- [ ] 所有新事件Schema已定义
- [ ] API层已集成StreamEventManager
- [ ] SSE端点已测试
- [ ] 前端可以正确接收事件
- [ ] 所有旧功能仍然正常工作
- [ ] 性能指标正常（延迟、吞吐量）
- [ ] 日志记录完整
- [ ] 文档已更新
- [ ] 团队培训完成
