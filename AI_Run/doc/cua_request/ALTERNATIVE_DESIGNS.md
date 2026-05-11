# CUA Request 替代设计方案

## 方案对比总览

| 方案 | 复杂度 | 实时性 | 可靠性 | 扩展性 | 推荐度 |
|------|--------|--------|--------|--------|--------|
| 回调端点 + Future | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| WebSocket | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| 消息队列 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| 轮询 | ⭐ | ⭐⭐ | ⭐⭐⭐ | ⭐⭐ | ⭐ |

## 方案A：双向 WebSocket（重构版）

### 架构

```
前端 ←─WebSocket─→ Backend ←─WebSocket─→ AI Run
```

### 实现

```python
# AI Run 服务
from fastapi import WebSocket

@app.websocket("/ws/workflow/{task_id}")
async def workflow_websocket(websocket: WebSocket, task_id: str):
    await websocket.accept()

    try:
        async for event in useit_loop_async_langchain(...):
            # 发送事件
            await websocket.send_json(event)

            # 如果是 cua_request，等待响应
            if event["type"] == "cua_request":
                response = await websocket.receive_json()
                # 将响应注入到 workflow 中
                ...

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for {task_id}")
```

```typescript
// 前端
const ws = new WebSocket('ws://backend/workflow/stream');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);

  if (data.type === 'cua_request') {
    // 获取数据
    const responseData = await getRequestedData(data);

    // 发送回服务器
    ws.send(JSON.stringify({
      requestId: data.requestId,
      data: responseData
    }));
  }
};
```

### 优点

- ✅ 真正的双向通信
- ✅ 实时性最好
- ✅ 符合直觉

### 缺点

- ❌ 需要重构整个架构（从 SSE 改为 WebSocket）
- ❌ 复杂度高
- ❌ 需要处理连接管理、重连等问题

### 适用场景

- 需要频繁双向通信
- 对实时性要求极高
- 愿意投入重构成本

## 方案B：Redis Pub/Sub（分布式版）

### 架构

```
AI Run ─→ Redis Pub ─→ Backend ─→ 前端
         ↑                    │
         └─ Redis Sub ←───────┘
```

### 实现

```python
# AI Run 服务
import redis
import json

redis_client = redis.Redis()
pubsub = redis_client.pubsub()

async def excel_analysis_node(...):
    request_id = f"req_excel_{uuid.uuid4().hex}"

    # 发布请求
    redis_client.publish(
        'cua_requests',
        json.dumps({
            "requestId": request_id,
            "requestType": "excel_snapshot",
            "params": {...}
        })
    )

    # 订阅响应通道
    pubsub.subscribe(f'cua_response:{request_id}')

    # 等待响应
    for message in pubsub.listen():
        if message['type'] == 'message':
            data = json.loads(message['data'])
            break

    # 使用数据
    ...
```

```python
# Backend
async def handle_cua_requests():
    """监听 cua_requests 通道"""
    pubsub = redis_client.pubsub()
    pubsub.subscribe('cua_requests')

    for message in pubsub.listen():
        if message['type'] == 'message':
            request = json.loads(message['data'])

            # 转发给前端
            await send_to_frontend(request)

            # 等待前端响应
            response = await wait_for_frontend_response(request['requestId'])

            # 发布响应
            redis_client.publish(
                f'cua_response:{request["requestId"]}',
                json.dumps(response)
            )
```

### 优点

- ✅ 支持分布式部署
- ✅ 解耦
- ✅ 可靠性高（Redis 持久化）

### 缺点

- ❌ 引入外部依赖（Redis）
- ❌ 增加系统复杂度
- ❌ 对于单机场景过度设计

### 适用场景

- 分布式部署
- 多个 AI Run 实例
- 需要高可用

## 方案C：混合方案（SSE + HTTP 长轮询）

### 架构

```
前端 ←─SSE─── Backend ←─SSE─── AI Run
 │                          ↑
 └──HTTP Long Polling───────┘
```

### 实现

```python
# AI Run 服务
class RequestStore:
    """临时存储待响应的请求"""
    def __init__(self):
        self.requests = {}

    def add_request(self, request_id: str, request_data: dict):
        self.requests[request_id] = {
            "data": request_data,
            "response": None,
            "timestamp": time.time()
        }

    def set_response(self, request_id: str, response: dict):
        if request_id in self.requests:
            self.requests[request_id]["response"] = response

request_store = RequestStore()

async def excel_analysis_node(...):
    request_id = f"req_excel_{uuid.uuid4().hex}"

    # 发出请求
    yield {
        "type": "cua_request",
        "requestId": request_id,
        ...
    }

    # 存储请求
    request_store.add_request(request_id, {...})

    # 长轮询等待响应
    response = await poll_for_response(request_id, timeout=60)

    # 使用数据
    ...

async def poll_for_response(request_id: str, timeout: int):
    """轮询等待响应"""
    start_time = time.time()

    while time.time() - start_time < timeout:
        req = request_store.requests.get(request_id)
        if req and req["response"]:
            return req["response"]

        await asyncio.sleep(0.5)  # 每0.5秒检查一次

    raise TimeoutError(f"Request {request_id} timed out")

@app.post("/ai-run/response/{request_id}")
async def receive_response(request_id: str, data: dict):
    """接收响应"""
    request_store.set_response(request_id, data)
    return {"status": "ok"}
```

### 优点

- ✅ 不需要 asyncio.Future
- ✅ 状态可持久化
- ✅ 实现相对简单

### 缺点

- ⚠️ 轮询有延迟（最坏情况0.5秒）
- ⚠️ 需要管理请求状态
- ⚠️ 内存开销（存储请求）

### 适用场景

- 不想使用 Future 的场景
- 需要请求状态持久化
- 可以接受轻微延迟

## 方案D：流式暂停/恢复（Generator 控制）

### 架构

利用 Python Generator 的 `send()` 方法实现暂停和恢复。

### 实现

```python
async def excel_analysis_node_with_pause(...):
    """支持暂停等待的节点"""

    request_id = f"req_excel_{uuid.uuid4().hex}"

    # 发出请求并暂停
    response = yield {
        "type": "cua_request",
        "requestId": request_id,
        "await_response": True,  # 标记需要等待响应
        ...
    }

    # Generator 会在这里暂停
    # 直到外部通过 send(response_data) 恢复

    # 继续处理
    yield {
        "type": "cua_update",
        "content": process_data(response),
        ...
    }

# 控制器
async def workflow_controller(...):
    gen = excel_analysis_node_with_pause(...)

    async for event in gen:
        if event.get("await_response"):
            # 发送给前端
            yield event

            # 等待响应
            response = await wait_for_response(event["requestId"])

            # 恢复 Generator
            await gen.asend(response)
        else:
            yield event
```

### 优点

- ✅ 符合 Python Generator 语义
- ✅ 代码清晰

### 缺点

- ❌ Generator 控制复杂
- ❌ 需要特殊的控制器

### 适用场景

- 喜欢 Generator 模式
- 节点逻辑需要清晰的暂停点

## 推荐决策树

```
开始
  │
  ├─ 是否需要分布式部署？
  │   ├─ 是 → 方案B（Redis Pub/Sub）
  │   └─ 否 ↓
  │
  ├─ 是否愿意重构为 WebSocket？
  │   ├─ 是 → 方案A（WebSocket）
  │   └─ 否 ↓
  │
  ├─ 是否需要状态持久化？
  │   ├─ 是 → 方案C（长轮询）
  │   └─ 否 ↓
  │
  └─ 推荐：方案2（回调端点 + Future）
      理由：最小改动，实时性好，适合单机场景
```

## 总结

对于你的场景（单机部署，实时交互），**推荐使用方案2（回调端点 + Future）**，因为：

1. ✅ 基于现有 SSE 架构，改动最小
2. ✅ asyncio.Future 提供高效的异步等待
3. ✅ 实时性好（无轮询延迟）
4. ✅ 实现简单，易于维护

未来如果需要分布式部署，可以平滑迁移到方案B（Redis Pub/Sub）。
