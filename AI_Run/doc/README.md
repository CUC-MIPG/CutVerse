# AI Run 事件系统文档

## 概述

本目录包含 AI Run 统一事件系统的完整文档。

## 文档索引

### 1. 设计文档

- **[event_system_design.md](./event_system_design.md)** - 事件系统架构设计
  - 设计目标和原则
  - 系统架构图
  - 事件类型定义
  - 事件转换映射

### 2. 使用指南

- **[event_system_usage.md](./event_system_usage.md)** - 使用指南
  - 快速开始
  - 事件类型说明
  - 高级用法
  - 前端集成
  - 调试技巧

### 3. 迁移指南

- **[event_system_migration.md](./event_system_migration.md)** - 迁移指南
  - 迁移策略
  - 各层代码迁移示例
  - 向后兼容策略
  - 测试计划
  - 性能优化

## 快速开始

### 安装依赖

```bash
pip install pydantic
```

### 基本使用

```python
from useit_ai_run.events import StreamEventManager, EventFilter

async def generate_events():
    # 1. 创建事件管理器
    manager = StreamEventManager()

    # 2. 获取原始事件流
    raw_stream = useit_loop_async_langchain(...)

    # 3. 转换和过滤
    standard_stream = manager.stream_events(raw_stream)
    filtered_stream = EventFilter.filter_for_frontend(standard_stream)

    # 4. yield 标准事件
    async for event in filtered_stream:
        yield event.dict()
```

### 运行示例

```bash
# 进入 AI_Run 目录
cd d:\develop\Useit-New\AI_Run

# 运行示例代码
python examples/event_system_example.py
```

## 核心组件

### 1. Event Schemas (`useit_ai_run/events/schemas.py`)

定义所有标准事件类型：

- `TextEvent` - 文本增量
- `CUAStartEvent` - CUA 开始
- `CUADeltaEvent` - CUA 思考增量
- `CUAUpdateEvent` - CUA 内容更新
- `CUARequestEvent` - CUA 数据请求
- `CUAEndEvent` - CUA 结束
- `ErrorEvent` - 错误事件
- `InternalNodeEvent` - 内部事件（不发送给前端）

### 2. Event Adapter (`useit_ai_run/events/adapter.py`)

将现有代码的事件格式转换为标准格式：

```python
from useit_ai_run.events import EventAdapter

# 转换旧格式事件
raw_event = {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "...", "role": "planner"}
standard_event = EventAdapter.convert(raw_event, trace_id="trace_123")
```

### 3. Stream Manager (`useit_ai_run/events/manager.py`)

管理事件流生命周期：

```python
from useit_ai_run.events import StreamEventManager

manager = StreamEventManager(trace_id="custom_trace_id")
standard_stream = manager.stream_events(raw_event_stream)

# 获取统计信息
stats = manager.get_stats()
```

### 4. Event Filter (`useit_ai_run/events/filter.py`)

过滤事件流：

```python
from useit_ai_run.events import EventFilter

# 过滤前端可见事件
frontend_stream = EventFilter.filter_for_frontend(standard_stream)

# 按类型过滤
cua_stream = EventFilter.filter_by_type(standard_stream, {"cua_start", "cua_end"})

# 按 CUA ID 过滤
cua_1_stream = EventFilter.filter_by_cua_id(standard_stream, "cua_1")
```

## 事件格式示例

### 文本事件

```json
{
  "type": "text",
  "delta": "好的，我来帮您操作。\n",
  "timestamp": 1234567890.123,
  "trace_id": "trace_abc123"
}
```

### CUA 开始事件

```json
{
  "type": "cua_start",
  "cuaId": "cua_1",
  "step": 1,
  "title": "第1步：点击搜索框",
  "screenshotIndex": 0,
  "timestamp": 1234567890.123,
  "trace_id": "trace_abc123"
}
```

### CUA 思考增量事件

```json
{
  "type": "cua_delta",
  "cuaId": "cua_1",
  "reasoning": "我看到了界面上的搜索框...",
  "kind": "planner",
  "timestamp": 1234567890.123,
  "trace_id": "trace_abc123"
}
```

### CUA 更新事件

```json
{
  "type": "cua_update",
  "cuaId": "cua_1",
  "content": {
    "type": "click",
    "x": 500,
    "y": 100
  },
  "kind": "actor",
  "timestamp": 1234567890.123,
  "trace_id": "trace_abc123"
}
```

### CUA 结束事件

```json
{
  "type": "cua_end",
  "cuaId": "cua_1",
  "status": "completed",
  "title": "点击搜索框",
  "action": {
    "type": "click",
    "x": 500,
    "y": 100
  },
  "timestamp": 1234567890.123,
  "trace_id": "trace_abc123"
}
```

## 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                         Frontend                             │
│                   (接收标准事件格式)                          │
└──────────────────────────┬──────────────────────────────────┘
                           │ SSE / WebSocket
┌──────────────────────────┴──────────────────────────────────┐
│                    Flask API Layer                           │
│              使用 StreamEventManager                          │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────┴──────────────────────────────────┐
│                   EventFilter Layer                          │
│              过滤前端不需要的事件                             │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────┴──────────────────────────────────┐
│                  EventAdapter Layer                          │
│            转换旧格式事件为标准格式                           │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────┴──────────────────────────────────┐
│              Business Logic Layer                            │
│         (Loop, Planner, Actor - 生成原始事件)                │
└─────────────────────────────────────────────────────────────┘
```

## 优势

1. **统一格式** - 所有事件遵循统一的 Schema
2. **类型安全** - Pydantic 提供运行时类型检查
3. **易于扩展** - 新增事件类型只需定义 Schema
4. **向后兼容** - Adapter 模式兼容现有代码
5. **可观测性** - trace_id 追踪整个请求链路
6. **灵活过滤** - 控制前端可见性

## 开发指南

### 添加新事件类型

1. 在 `schemas.py` 中定义新的事件类
2. 在 `adapter.py` 中添加转换逻辑（如果需要兼容旧格式）
3. 在 `filter.py` 中决定是否前端可见
4. 更新文档

### 调试事件流

```python
# 查看所有事件（包括内部事件）
async for event in stream_manager.stream_events(raw_stream):
    print(f"Event: {event.type}")
    print(f"Data: {event.dict()}")
    yield event.dict()
```

### 性能监控

```python
# 获取统计信息
stats = stream_manager.get_stats()
print(f"Total events: {stats['total_events']}")
print(f"Event types: {stats['event_type_stats']}")
print(f"Elapsed time: {stats['elapsed_time']:.2f}s")
```

## 常见问题

### Q: 为什么需要 EventAdapter？

A: 现有代码生成的事件格式不统一，EventAdapter 提供向后兼容性，逐步迁移到标准格式。

### Q: 内部事件和前端事件有什么区别？

A: 内部事件（如 `internal.node_complete`）仅用于后端日志和调试，不会发送给前端。

### Q: 如何确保事件顺序？

A: 事件系统保证顺序，使用 `timestamp` 字段标记时间，`trace_id` 追踪整个请求链路。

### Q: 如何处理大量事件？

A: 使用流式处理，不在内存中累积。可以使用批处理或采样策略优化。

## 相关资源

- [Pydantic 文档](https://docs.pydantic.dev/)
- [Server-Sent Events 规范](https://html.spec.whatwg.org/multipage/server-sent-events.html)
- [OpenAI Streaming API](https://platform.openai.com/docs/api-reference/streaming)
- [LangChain Streaming](https://python.langchain.com/docs/expression_language/streaming)

## 贡献

欢迎提交 Issue 和 Pull Request 改进事件系统！

## License

内部项目，请遵守公司代码规范。
