# CUA Request 设计文档

## 概述

`cua_request` 是 AI Run workflow 中用于主动请求前端数据的机制。

### 为什么需要 cua_request？

某些 workflow node 需要特定的上下文数据才能执行：

- **Excel 分析 Node**：需要 Excel 文件的完整数据（公式、图表、数据透视表）
- **AutoCAD 分析 Node**：需要 CAD 图纸的图层信息、实体列表
- **Word 处理 Node**：需要文档结构、样式信息
- **动态截图 Node**：需要特定区域的高清截图

这些数据只能由前端客户端提供（通过 COM 接口、本地 API 等）。

## 核心挑战

```
[AI Run]  ──SSE单向通信──→  [Backend]  ──SSE单向通信──→  [前端]
   ↑                                                           │
   │                                                           │
   └──────────── 如何接收前端的数据响应？ ←──────────────────┘
```

**问题**：
1. SSE 是单向的（服务器 → 客户端）
2. AI Run 需要"暂停"等待数据返回
3. 需要在三方之间同步请求状态

## 文档结构

### 📖 主设计文档（最新）

**[CUA_REQUEST_DESIGN_V3.md](./CUA_REQUEST_DESIGN_V3.md)** ⭐ **推荐阅读**

基于现有代码结构的完善设计方案，包括：
- ✅ **精确的代码集成点**（标注具体行号）
- ✅ **完整的实现代码**（包括 COM 调用）
- ✅ **详细的数据格式规范**（TypeScript + 示例）
- ✅ **扩展性设计**（压缩、分块、缓存、安全）
- ✅ **分阶段实施计划**（MVP → 完整功能）
- ✅ **性能和安全考虑**

**[DESIGN_V3_SUMMARY.md](./DESIGN_V3_SUMMARY.md)** ⭐ **快速概览**

v3 设计的改进总结和讨论要点：
- v2 vs v3 对比
- 重点讨论问题（Local Engine 能力、数据限制、超时配置）
- 实施优先级建议
- 下一步行动

**适合阅读对象**：准备实施的开发者

### 📖 历史版本

**[CUA_REQUEST_DESIGN.md](./CUA_REQUEST_DESIGN.md)** - v1 版本

基础设计方案，包括：
- ✅ **推荐方案**：回调端点 + asyncio.Future
- 完整的实现代码
- 时序图和流程图
- 错误处理机制
- 请求类型定义

**[CUA_REQUEST_DESIGN_V2.md](./CUA_REQUEST_DESIGN_V2.md)** - v2 版本

修正架构理解的版本（前端只显示，Local Engine 提供数据）

### 📖 替代方案文档

**[ALTERNATIVE_DESIGNS.md](./ALTERNATIVE_DESIGNS.md)**

其他可行方案，包括：
- 方案A：WebSocket 双向通信
- 方案B：Redis Pub/Sub（分布式）
- 方案C：SSE + HTTP 长轮询
- 方案D：Generator 暂停/恢复

**适合阅读对象**：架构决策者，需要对比不同方案

## 快速决策

### 你的场景适合哪个方案？

```
Q1: 是否需要分布式部署（多个 AI Run 实例）？
  ├─ 是 → 使用方案B（Redis Pub/Sub）
  └─ 否 → 继续

Q2: 是否愿意重构整个架构（SSE 改为 WebSocket）？
  ├─ 是 → 使用方案A（WebSocket）
  └─ 否 → 继续

Q3: 是否需要持久化请求状态（支持服务重启后恢复）？
  ├─ 是 → 使用方案C（长轮询 + 状态存储）
  └─ 否 → 继续

✅ 推荐：方案2（回调端点 + Future）
```

## 推荐方案概览

### 核心思路

```python
# AI Run 端
request_id = "req_excel_1"
future = create_future(request_id)  # 创建 Future

yield {"type": "cua_request", "requestId": request_id, ...}  # 发出请求

data = await future  # 阻塞等待前端响应

# 使用数据继续执行
```

```python
# Backend 端
@app.post("/ai-run/response/{request_id}")
async def receive_response(request_id: str, data: dict):
    # 接收前端数据，通知 AI Run
    future = get_future(request_id)
    future.set_result(data)  # 解除 AI Run 的阻塞
```

```typescript
// 前端
eventSource.onmessage = (event) => {
  if (event.type === 'cua_request') {
    // 获取数据
    const data = await getExcelData(...);

    // 发送给 Backend
    fetch(`/api/response/${event.requestId}`, {
      method: 'POST',
      body: JSON.stringify({ data })
    });
  }
};
```

### 优势

1. ✅ **最小改动**：基于现有 SSE 架构
2. ✅ **实时性好**：asyncio.Future 高效阻塞/唤醒
3. ✅ **实现简单**：Python 原生特性
4. ✅ **类型安全**：使用 Pydantic 定义请求

### 完整流程

```
1. AI Run Node 需要 Excel 数据
   ↓
2. 创建 Future，yield cua_request 事件
   ↓
3. Backend 接收事件，转发给前端
   ↓
4. AI Run Node await Future（阻塞等待）
   ↓
5. 前端获取 Excel 数据
   ↓
6. 前端 POST 数据给 Backend
   ↓
7. Backend POST 数据给 AI Run 的回调端点
   ↓
8. AI Run 设置 Future 结果（唤醒 Node）
   ↓
9. Node 继续执行，使用 Excel 数据
```

## 示例场景

### 场景1：Excel 数据分析

```python
# AI Run Node
async def analyze_sales_data():
    # 请求 Excel 数据
    yield {
        "type": "cua_request",
        "requestId": "req_excel_1",
        "requestType": "excel_snapshot",
        "params": {
            "file_path": "C:\\Reports\\sales.xlsx",
            "include_formulas": True
        },
        "timeout": 60
    }

    # 等待数据
    excel_data = await wait_for_response("req_excel_1")

    # 分析数据
    result = analyze(excel_data)

    # 返回结果
    yield {"type": "cua_update", "content": result}
```

### 场景2：AutoCAD 图层分析

```python
async def analyze_cad_drawing():
    # 请求 AutoCAD 图层信息
    yield {
        "type": "cua_request",
        "requestId": "req_cad_1",
        "requestType": "autocad_layers",
        "params": {
            "drawing_path": "C:\\Drawings\\plan.dwg"
        }
    }

    # 等待数据
    layers = await wait_for_response("req_cad_1")

    # 处理图层
    ...
```

## 实现清单

### AI Run 服务需要实现

- [ ] `RequestManager` 类（管理 Future）
- [ ] 回调端点 `/ai-run/request-response/{request_id}`
- [ ] Node 中的请求发起和等待逻辑
- [ ] 超时处理和错误处理

### Backend 需要实现

- [ ] `_handle_cua_request()` 方法（转发请求，等待响应）
- [ ] `handle_request_response()` 方法（接收前端数据）
- [ ] API 端点 `/api/workflow/request-response/{request_id}`
- [ ] 将数据发送给 AI Run 的逻辑

### 前端需要实现

- [ ] 监听 `cua_request` 事件
- [ ] 根据 `requestType` 获取数据（Excel、CAD、Word 等）
- [ ] POST 数据给 Backend
- [ ] 错误处理和超时提示

## 讨论要点

### 1. 请求类型扩展性

**问题**：未来可能会有更多类型的请求（PDF、图片、剪贴板等），如何设计才能易于扩展？

**建议**：
- 定义 `RequestType` 枚举
- 使用 Pydantic 为每种类型定义参数 Schema
- 前端使用策略模式处理不同请求

### 2. 超时时间

**问题**：不同类型的请求，超时时间应该不同（Excel 快照可能需要更长时间）。

**建议**：
- 在 `cua_request` 事件中包含 `timeout` 字段
- 默认 60 秒，可由 Node 指定

### 3. 请求失败处理

**问题**：如果前端无法提供数据（文件不存在、权限不足等），如何优雅处理？

**建议**：
- 前端返回错误信息：`{error: "文件不存在"}`
- AI Run 捕获异常，yield error 事件
- Node 可以有降级策略（使用默认值、跳过等）

### 4. 并发请求

**问题**：一个 Node 可能需要多个数据（同时请求 Excel + Word），如何处理？

**建议**：
```python
# 并发请求
req_ids = ["req_excel_1", "req_word_1"]

# 同时发出多个请求
for req_id, params in requests:
    yield {"type": "cua_request", "requestId": req_id, ...}

# 并发等待
results = await asyncio.gather(
    wait_for_response("req_excel_1"),
    wait_for_response("req_word_1")
)
```

### 5. 数据大小限制

**问题**：Excel 文件可能很大（100MB+），如何处理？

**建议**：
- 限制数据大小（如 10MB）
- 大文件使用流式传输或分块
- 前端压缩数据（gzip）

## 下一步

1. **讨论确认**
   - [ ] 确认推荐方案是否符合需求
   - [ ] 讨论具体的请求类型和参数格式
   - [ ] 确认超时、错误处理策略

2. **原型实现**
   - [ ] 实现一个最小示例（Excel 快照）
   - [ ] 端到端测试

3. **完整实现**
   - [ ] 实现所有组件
   - [ ] 集成到现有系统
   - [ ] 编写测试用例

## 参考资料

- [asyncio Future 文档](https://docs.python.org/3/library/asyncio-future.html)
- [Pydantic 文档](https://docs.pydantic.dev/)
- [Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
