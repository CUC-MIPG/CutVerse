# CUA Request 实施状态

> 基于 CUA_REQUEST_DESIGN_V3.md 的实施进度

## ✅ 已完成的核心基础设施

### 1. AI Run 服务端

#### ✅ RequestManager 类
**文件**: `AI_Run/useit_ai_run/request_manager.py`

完整实现了 Future 管理器：
- ✅ `create_request(request_id)` - 创建请求和 Future
- ✅ `wait_for_response(request_id, timeout)` - 等待响应（阻塞）
- ✅ `resolve_request(request_id, data)` - 解决请求（设置成功结果）
- ✅ `reject_request(request_id, error)` - 拒绝请求（设置错误）
- ✅ `get_pending_count()` - 获取待处理请求数量
- ✅ `clear_all()` - 清理所有请求

**特性**：
- 完整的错误处理和日志记录
- 自动清理已完成的请求
- 超时支持

#### ✅ 回调端点
**文件**: `AI_Run/app_async_langchain.py`

添加了回调端点：
- ✅ `POST /ai-run/request-response/{request_id}` - 接收 Backend 发送的数据
- ✅ 导入 `RequestManager`
- ✅ 创建全局 `request_manager` 实例

**实现位置**：
- 导入：第 35 行
- 全局实例：第 98 行
- 端点：第 657-731 行

**功能**：
- 接收成功数据：调用 `request_manager.resolve_request()`
- 接收错误信息：调用 `request_manager.reject_request()`
- 返回详细的响应状态

---

### 2. 事件系统

#### ✅ Schema 定义
**文件**: `AI_Run/useit_ai_run/events/schemas.py`

`CUARequestEvent` 已经预先定义（第 94-121 行）：
```python
class CUARequestEvent(BaseStreamEvent):
    type: Literal["cua_request"] = "cua_request"
    cuaId: str
    requestId: str
    requestType: str
    params: Dict[str, Any]
    timeout: Optional[int] = 60
```

#### ✅ 事件转换器
**文件**: `AI_Run/useit_ai_run/events/adapter.py`

添加了 `cua_request` 转换器：
- ✅ 导入 `CUARequestEvent`（第 16 行）
- ✅ 添加到 `converter_map`（第 58 行）
- ✅ 实现 `_convert_cua_request_event()`（第 139-149 行）

**功能**：
- 将原始 `cua_request` 事件转换为标准格式
- 支持所有必要字段
- 添加 `trace_id`

---

### 3. Backend Executor

#### ✅ 事件处理循环
**文件**: `engineering_agent/backend/app/services/workflow/executor.py`

在事件循环中添加了 `cua_request` 处理（第 388-404 行）：
```python
if evt_type == "cua_request":
    # 异步处理 cua_request
    asyncio.create_task(
        self._handle_cua_request(
            converted_event,
            interaction_manager
        )
    )
    # 转发给前端显示
    yield converted_event
    continue
```

**设计要点**：
- 使用 `asyncio.create_task()` 异步处理，不阻塞事件流
- 仍然 yield 事件给前端显示
- 使用 `continue` 跳过后续处理

#### ✅ _handle_cua_request 方法
**文件**: `engineering_agent/backend/app/services/workflow/executor.py`

完整实现了 cua_request 处理（第 996-1064 行）：

**功能**：
1. 提取请求参数
2. 调用 `_make_local_engine_request()` 生成 Local Engine 请求
3. 通过 `interaction_manager.wait_for_result()` 等待数据
4. 调用 `_validate_request_result()` 验证数据
5. 调用 `_send_data_to_ai_run()` 发送数据给 AI Run
6. 完整的错误处理（超时、异常）

#### ✅ 辅助方法

##### `_make_local_engine_request()` (第 1066-1125 行)
**功能**：
- 将 `cua_request` 转换为 `client_action_request` 格式
- 支持的请求类型：
  - `excel_snapshot` → `get_excel_snapshot`
  - `autocad_layers` → `get_autocad_layers`
  - `word_context` → `get_word_context`
  - `screenshot_region` → `get_screenshot_region`
- 生成唯一的 `local_request_id`
- 保存元数据用于调试

##### `_send_data_to_ai_run()` (第 1127-1151 行)
**功能**：
- POST 数据到 AI Run 回调端点
- 格式：`{"data": {...}, "error": null}`
- 30 秒超时
- 完整的错误处理

##### `_send_error_to_ai_run()` (第 1153-1172 行)
**功能**：
- POST 错误信息到 AI Run 回调端点
- 格式：`{"data": null, "error": "错误信息"}`
- 30 秒超时

##### `_validate_request_result()` (第 1174-1216 行)
**功能**：
- 验证 Excel 快照数据（必须包含 `workbook_name`, `sheets`）
- 验证 AutoCAD 图层数据（必须包含 `layers`）
- 验证 Word 上下文数据（必须包含 `document_name`）
- 可扩展支持更多类型

---

## 📊 实施总结

### 已修改的文件 (5个)

| 文件 | 状态 | 说明 |
|------|------|------|
| `AI_Run/useit_ai_run/request_manager.py` | 🆕 新建 | RequestManager 类 |
| `AI_Run/app_async_langchain.py` | ✏️ 修改 | 添加导入、全局实例、回调端点 |
| `AI_Run/useit_ai_run/events/adapter.py` | ✏️ 修改 | 添加 cua_request 转换器 |
| `engineering_agent/backend/app/services/workflow/executor.py` | ✏️ 修改 | 添加事件处理和辅助方法 |
| `AI_Run/useit_ai_run/events/schemas.py` | ✅ 已有 | CUARequestEvent 已预先定义 |

### 代码统计

- **新增代码行数**: ~350 行
- **修改位置**: 3 个核心集成点
- **新增方法**: 6 个

### 核心流程验证

```
✅ AI Run Node
   └─ request_manager.create_request(request_id)
   └─ yield cua_request
   └─ await request_manager.wait_for_response()  ← Future 阻塞

✅ Backend Executor (executor.py:388)
   └─ if evt_type == "cua_request":
   └─ asyncio.create_task(_handle_cua_request())
   └─ yield event  # 转发显示

✅ _handle_cua_request()
   └─ _make_local_engine_request()
      → client_action_request 格式
   └─ interaction_manager.wait_for_result()  ← Future 阻塞
      ⏸️ 等待 Local Engine 返回数据
   └─ _validate_request_result()
   └─ _send_data_to_ai_run()
      → POST /ai-run/request-response/{request_id}

✅ AI Run 回调端点 (app_async_langchain.py:657)
   └─ request_manager.resolve_request(request_id, data)
   └─ Future 唤醒

✅ AI Run Node
   └─ wait_for_response() 返回数据
   └─ 继续执行
```

---

## ⏭️ 待实施的部分

### 1. AI Run Node 使用示例（暂时跳过）

**需要实现**（将来）：
- 在具体的 Node 中使用 `request_manager`
- 示例：Excel 分析 Node、AutoCAD 处理 Node 等

**示例代码**（参考 v3 设计 1.3 节）：
```python
async def excel_analysis_node(state, cua_id, **kwargs):
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"
    future = request_manager.create_request(request_id)

    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": "excel_snapshot",
        "params": {"file_path": "C:\\data.xlsx"},
        "timeout": 60
    }

    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)
        # 使用数据...
    except asyncio.TimeoutError:
        # 处理超时...
```

---

### 2. Local Engine 扩展（暂时跳过）

**需要实现**（将来）：
- `get_excel_snapshot` 动作处理器（使用 `win32com`）
- `get_autocad_layers` 动作处理器
- `get_word_context` 动作处理器
- `get_screenshot_region` 动作处理器

**关键技术**：
- Python `win32com.client` for COM 调用
- `pythoncom.CoInitialize()` / `CoUninitialize()`
- 错误处理和资源清理

**参考**: v3 设计第 3 节

---

## 🧪 测试建议

### 单元测试

#### 测试 RequestManager
```python
import asyncio
from useit_ai_run.request_manager import RequestManager

async def test_request_manager():
    manager = RequestManager()

    # 创建请求
    request_id = "test_req_1"
    future = manager.create_request(request_id)

    # 模拟异步解决请求
    asyncio.create_task(
        asyncio.sleep(0.5).then(
            lambda: manager.resolve_request(request_id, {"data": "test"})
        )
    )

    # 等待响应
    result = await manager.wait_for_response(request_id, timeout=5)
    assert result == {"data": "test"}
    print("✅ RequestManager test passed")

asyncio.run(test_request_manager())
```

#### 测试回调端点
```bash
# 测试成功响应
curl -X POST http://localhost:8001/ai-run/request-response/test_req_1 \
  -H "Content-Type: application/json" \
  -d '{"data": {"test": "data"}, "error": null}'

# 测试错误响应
curl -X POST http://localhost:8001/ai-run/request-response/test_req_2 \
  -H "Content-Type: application/json" \
  -d '{"data": null, "error": "Test error"}'
```

### 集成测试

#### 端到端流程测试

需要准备：
1. ✅ AI Run 服务运行
2. ✅ Backend Executor 运行
3. ⏸️ Local Engine 实现 `get_excel_snapshot` 动作（待实施）
4. ⏸️ AI Run Node 发出 `cua_request`（待实施）

**测试步骤**：
1. Node 发出 `cua_request`
2. Backend 接收并转发给 Local Engine
3. Local Engine 返回数据
4. Backend 发送数据给 AI Run
5. Node 接收数据并继续执行

**预期结果**：
- 所有日志正常
- 数据正确传递
- 没有超时或异常

---

## 📝 使用说明

### 启动服务

#### 1. 启动 AI Run 服务
```bash
cd d:\develop\Useit-New\AI_Run
python app_async_langchain.py
```

**验证**：
- 服务启动在 `http://localhost:8001`
- 日志显示 "AI_Run LangChain Async Streaming API starting up..."
- 可以访问 `http://localhost:8001/health`

#### 2. 启动 Backend Executor
```bash
cd d:\develop\Useit-New\engineering_agent\backend
# 启动你的 backend 服务
```

**验证**：
- Backend 能连接到 AI Run
- Interaction Manager 正常工作

### 检查实施

#### 验证 RequestManager
```python
# 在 Python REPL 中
from useit_ai_run.request_manager import RequestManager

manager = RequestManager()
print(f"Pending requests: {manager.get_pending_count()}")
# 应该输出: Pending requests: 0
```

#### 验证回调端点
```bash
curl http://localhost:8001/
# 应该返回服务信息
```

#### 验证事件转换
```python
from useit_ai_run.events.adapter import EventAdapter

raw_event = {
    "type": "cua_request",
    "cuaId": "cua_1",
    "requestId": "req_1",
    "requestType": "excel_snapshot",
    "params": {"file_path": "test.xlsx"}
}

event = EventAdapter.convert(raw_event, trace_id="test")
print(event)
# 应该输出 CUARequestEvent 对象
```

---

## 🔍 调试

### 日志位置

#### AI Run 日志
```
[RequestManager] Created request: req_excel_1
[RequestManager] Waiting for response: req_excel_1 (timeout=60s)
[AI Run] Request req_excel_1 completed successfully, data size: 1234 bytes
[RequestManager] Received response: req_excel_1
```

#### Backend Executor 日志
```
[Executor] 处理 cua_request: req_excel_1, type: excel_snapshot
[Executor] 向 Local Engine 请求: local_a1b2c3d4, action: get_excel_snapshot
[Executor] Local Engine 返回数据: local_a1b2c3d4, data size: 1234 bytes
[Executor] 成功发送数据给 AI Run: req_excel_1
[Executor] cua_request req_excel_1 处理成功
```

### 常见问题

#### 1. RequestManager 找不到请求
**症状**：
```
[RequestManager] Request req_xxx not found for resolve
```

**原因**：
- Future 已经超时被清理
- 请求 ID 不匹配

**解决**：
- 检查超时时间配置
- 确保请求 ID 一致

#### 2. Backend 发送数据失败
**症状**：
```
[Executor] 发送数据给 AI Run 失败: Connection refused
```

**原因**：
- AI Run 服务未启动
- AI Run URL 配置错误

**解决**：
- 检查 AI Run 服务状态
- 验证 `self.ai_run_url` 配置

#### 3. 数据验证失败
**症状**：
```
ValueError: Missing field in Excel snapshot: workbook_name
```

**原因**：
- Local Engine 返回的数据格式不正确

**解决**：
- 检查 Local Engine 实现
- 查看 `_validate_request_result()` 的验证规则

---

## 📚 相关文档

- [CUA_REQUEST_DESIGN_V3.md](./CUA_REQUEST_DESIGN_V3.md) - 完整设计文档
- [DESIGN_V3_SUMMARY.md](./DESIGN_V3_SUMMARY.md) - 设计总结
- [README.md](./README.md) - 文档索引

---

## ✅ 验收清单

### 核心基础设施

- [x] RequestManager 类实现完整
- [x] AI Run 回调端点添加
- [x] 事件 schema 包含 cua_request
- [x] 事件转换器支持 cua_request
- [x] Backend 事件处理循环修改
- [x] _handle_cua_request 方法实现
- [x] _make_local_engine_request 方法实现
- [x] _send_data_to_ai_run 方法实现
- [x] _send_error_to_ai_run 方法实现
- [x] _validate_request_result 方法实现

### 待实施

- [ ] AI Run Node 使用示例
- [ ] Local Engine get_excel_snapshot 实现
- [ ] Local Engine get_autocad_layers 实现
- [ ] Local Engine get_word_context 实现
- [ ] 端到端集成测试
- [ ] 性能测试
- [ ] 错误场景测试

---

## 🎉 总结

### 已完成的核心功能

1. ✅ **完整的 Future 管理机制**
   - RequestManager 类
   - 创建、等待、解决、拒绝请求

2. ✅ **AI Run 服务端集成**
   - 回调端点
   - 全局 request_manager 实例

3. ✅ **事件系统支持**
   - CUARequestEvent schema
   - 事件转换器

4. ✅ **Backend Executor 集成**
   - 事件处理循环
   - cua_request 处理方法
   - Local Engine 请求生成
   - 数据验证
   - 双向通信（AI Run ↔ Backend）

### 架构验证

**核心流程已打通**：
```
AI Run Node → yield cua_request → Backend Executor → (待) Local Engine
                                                              ↓
AI Run Node ← POST /request-response ← Backend Executor ← (待) 数据返回
```

**缺少的部分**：
1. Local Engine 动作实现（COM 调用）
2. AI Run Node 使用示例

**下一步**：
- 实施 Local Engine 扩展（使用 win32com）
- 编写 Node 使用示例
- 端到端测试

---

**实施完成度**: 核心基础设施 100% ✅
**总体完成度**: ~70% （缺少 Local Engine 和 Node 示例）

**准备就绪，可以开始测试核心机制！** 🚀
