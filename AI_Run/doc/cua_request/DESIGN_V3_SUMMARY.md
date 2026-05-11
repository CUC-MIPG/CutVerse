# CUA Request 设计 v3 - 改进总结

> 基于现有代码结构完善的设计方案

## v3 主要改进

### 1. 精确的代码集成点

**v2 问题**：只有概念性描述，没有明确的代码插入位置

**v3 改进**：
- ✅ 明确标注 `executor.py` 中的修改位置（第 374-388 行）
- ✅ 展示如何与现有 `event_converter` 集成
- ✅ 展示如何复用 `_make_client_action_request` 模式
- ✅ 保持与现有 `screenshot`、`screen_info` 逻辑一致

```python
# v3 明确指出在哪里插入代码
async with self.ai_run_client:
    async for ai_run_event in self.ai_run_client.stream_computer_use_action(...):
        converted_event = self.event_converter.convert_to_engineering_format(ai_run_event)

        # ==================== 在这里插入！ ====================
        if converted_event.get("type") == "cua_request":
            asyncio.create_task(self._handle_cua_request(...))
            yield converted_event  # 转发给前端显示
            continue
        # ==================================================

        yield converted_event  # 现有逻辑继续
```

### 2. 完整的 Local Engine 实现

**v2 问题**：只有框架代码，没有具体实现

**v3 改进**：
- ✅ 完整的 `handle_get_excel_snapshot` 实现（包括 COM 初始化）
- ✅ 完整的 `handle_get_autocad_layers` 实现
- ✅ 完整的 `handle_get_word_context` 实现
- ✅ 处理 COM 线程模型（`CoInitialize` / `CoUninitialize`）
- ✅ 错误处理和资源清理

### 3. 详细的数据格式规范

**v2 问题**：使用 Pydantic 定义，但不够具体

**v3 改进**：
- ✅ TypeScript 接口定义（前端使用）
- ✅ 明确的字段说明和默认值
- ✅ 实际的响应示例
- ✅ 压缩数据的处理方案

### 4. 扩展性设计

**新增内容**：
- ✅ 如何新增请求类型（只需 3 步）
- ✅ 数据大小限制方案（压缩、分块）
- ✅ 并发请求处理
- ✅ 缓存策略
- ✅ 安全性措施（路径白名单、只读访问）

### 5. 实施计划

**新增内容**：
- ✅ 分阶段实施计划（4 个阶段）
- ✅ 每个阶段的任务清单
- ✅ 性能预估表

---

## 核心流程对比

### v2 流程（概念性）

```
AI Run → yield cua_request → Backend → Local Engine → 返回数据 → AI Run
```

### v3 流程（具体实现）

```
[AI Run Node]
  ├─ RequestManager.create_request("req_1")
  ├─ yield cua_request
  ├─ await RequestManager.wait_for_response()  ← 阻塞
  │
  │  [Backend Executor - Line 384]
  │    ├─ if event_type == "cua_request":
  │    ├─ asyncio.create_task(_handle_cua_request())
  │    └─ yield event  # 转发显示
  │
  │  [_handle_cua_request 方法]
  │    ├─ _make_local_engine_request()
  │    │  → 生成 client_action_request（复用现有模式）
  │    ├─ interaction_manager.wait_for_result()  ← 阻塞
  │    │
  │    │  [Local Engine]
  │    │    ├─ pythoncom.CoInitialize()
  │    │    ├─ excel = win32com.client.Dispatch("Excel.Application")
  │    │    ├─ workbook = excel.Workbooks.Open(file_path, ReadOnly=True)
  │    │    ├─ 读取数据 → snapshot
  │    │    ├─ workbook.Close(); excel.Quit()
  │    │    ├─ pythoncom.CoUninitialize()
  │    │    └─ POST /callback {requestId, result: snapshot}
  │    │
  │    ├─ _validate_request_result(snapshot)
  │    └─ _send_data_to_ai_run(request_id, snapshot)
  │       POST /ai-run/request-response/req_1 {data: snapshot}
  │
  ├─ RequestManager.resolve_request("req_1", snapshot)
  └─ Future 唤醒 → 继续执行
```

---

## 重点讨论问题

### 🔴 高优先级

#### 1. Local Engine COM 能力评估

**当前状态未知**：
- [ ] Local Engine 是否已安装 `pywin32`？
- [ ] 是否有 Excel/AutoCAD/Word 的 COM 访问权限？
- [ ] 是否在用户会话中运行（COM 需要）？

**影响**：如果 Local Engine 不支持 COM，需要：
- 方案 A：安装 `pywin32` 并配置权限
- 方案 B：使用其他库（如 `openpyxl` 处理 Excel）
- 方案 C：在客户机上运行独立的 COM 服务

**建议**：先实现 Excel 快照原型测试

---

#### 2. 数据大小限制

**问题**：Excel 文件可能很大（100MB+），会导致：
- 传输慢（Backend ↔ Local Engine）
- 内存占用高
- 超时风险

**v3 提供的方案**：

| 方案 | 适用场景 | 实现复杂度 |
|------|---------|-----------|
| 限制行数 | 只分析前 N 行 | ⭐ 简单 |
| Gzip 压缩 | 减少传输大小 | ⭐⭐ 中等 |
| 分块传输 | 超大文件 | ⭐⭐⭐ 复杂 |

**建议**：
- 阶段 1：限制行数（`max_rows: 1000`）
- 阶段 2：添加 Gzip 压缩
- 阶段 3：如需要，实现分块

**讨论点**：
- 默认行数限制设置为多少？1000？5000？
- 是否允许 Node 覆盖默认限制？

---

#### 3. 超时时间配置

**v3 建议的默认值**：

| 请求类型 | 默认超时 | 理由 |
|---------|---------|------|
| `excel_snapshot` | 60s | 文件可能很大 |
| `autocad_layers` | 45s | 图纸加载慢 |
| `word_context` | 30s | 通常较快 |
| `screenshot_region` | 10s | 应该很快 |

**讨论点**：
- 是否合理？
- 是否允许 Node 自定义超时？
- 超时后是否自动重试？

```python
# Node 可以覆盖默认超时
yield {
    "type": "cua_request",
    "requestType": "excel_snapshot",
    "timeout": 120  # 覆盖默认 60s
}
```

---

### 🟡 中优先级

#### 4. 缓存策略

**问题**：同一个文件可能被多次请求（浪费资源）

**v3 提供的方案**：Backend 端缓存

```python
cache_key = f"{request_type}:{json.dumps(params, sort_keys=True)}"
cached_data = request_cache.get(cache_key)

if cached_data:
    # 直接返回缓存（跳过 Local Engine）
    await self._send_data_to_ai_run(request_id, cached_data)
else:
    # 请求 Local Engine
    result_data = await interaction_manager.wait_for_result(...)
    request_cache.set(cache_key, result_data)  # 缓存 5 分钟
```

**讨论点**：
- 是否需要缓存？（文件内容可能会变）
- 缓存过期时间（5分钟？10分钟？）
- 如何失效缓存？（文件修改时间？）

**建议**：
- 阶段 1：不实现缓存（简单）
- 阶段 2：如发现性能问题，添加缓存

---

#### 5. 并发请求处理

**场景**：一个 Node 需要同时请求多个数据源

```python
# Excel + Word + CAD 并发请求
results = await asyncio.gather(
    request_manager.wait_for_response("req_excel"),
    request_manager.wait_for_response("req_word"),
    request_manager.wait_for_response("req_cad"),
    return_exceptions=True  # 部分失败不影响其他
)
```

**讨论点**：
- 是否需要请求优先级？
- 是否限制并发数量？（避免 Local Engine 过载）

---

### 🟢 低优先级

#### 6. 安全性

**v3 提供的方案**：

1. **路径白名单**：
```python
ALLOWED_DIRECTORIES = ["C:\\Documents", "C:\\Projects"]

def validate_file_path(file_path):
    return any(file_path.startswith(d) for d in ALLOWED_DIRECTORIES)
```

2. **只读访问**：
```python
workbook = excel.Workbooks.Open(file_path, ReadOnly=True)
```

3. **文件大小限制**：
```python
if os.path.getsize(file_path) > 100 * 1024 * 1024:  # 100MB
    raise ValueError("File too large")
```

**讨论点**：
- 是否需要路径白名单？（AI 可能生成恶意路径）
- 文件大小限制设置为多少？

---

## 实施优先级

### 阶段 1：最小可行原型（MVP）

**目标**：验证核心机制是否可行

**范围**：
- [ ] 实现 `RequestManager`
- [ ] 实现 AI Run 回调端点
- [ ] 修改 Backend Executor（只处理 `cua_request`）
- [ ] 实现 Local Engine `get_excel_snapshot`（简化版）
  - 只获取第一个 sheet
  - 只获取值（不获取公式、图表）
  - 限制 1000 行
- [ ] 编写一个 Excel 分析 Node 示例
- [ ] 端到端测试

**成功标准**：
- AI Run Node 能发出 `cua_request`
- Backend 能转发给 Local Engine
- Local Engine 能返回 Excel 数据
- AI Run Node 能接收数据并继续执行

**预估时间**：2-3 天

---

### 阶段 2：完善 Excel 支持

**目标**：完整的 Excel 快照功能

**范围**：
- [ ] 支持多个 sheet
- [ ] 支持公式、图表、数据透视表
- [ ] 添加数据验证
- [ ] 添加错误处理
- [ ] 添加 Gzip 压缩

**预估时间**：1-2 天

---

### 阶段 3：扩展其他类型

**目标**：支持 AutoCAD、Word 等

**范围**：
- [ ] `get_autocad_layers`
- [ ] `get_word_context`
- [ ] `get_screenshot_region`（如需要）

**预估时间**：3-5 天（取决于需求）

---

### 阶段 4：优化和完善

**目标**：性能、稳定性、易用性

**范围**：
- [ ] 缓存策略
- [ ] 并发优化
- [ ] 安全性加固
- [ ] 文档和示例

**预估时间**：2-3 天

---

## 需要确认的技术细节

### 1. Local Engine 部署位置

**问题**：Local Engine 运行在哪里？

- **选项 A**：客户机（用户电脑）
  - ✅ 可以访问 Excel/AutoCAD COM
  - ❌ 需要用户机器一直在线

- **选项 B**：服务器（与 Backend 同机）
  - ❌ 无法访问用户电脑上的 Excel
  - ✅ 高可用

**猜测**：应该是选项 A（客户机），因为需要 COM 访问

**影响设计**：
- 如果客户机离线，所有 `cua_request` 都会失败
- 需要处理 Local Engine 离线的情况

---

### 2. Backend 与 Local Engine 通信方式

**当前**：通过 `interaction_manager` + HTTP/WebSocket

**问题**：
- Local Engine 如何接收 `client_action_request`？
- Local Engine 如何发送结果到 `/callback`？

**需要确认**：
- [ ] Local Engine 的 API 端点格式
- [ ] 认证机制（如果有）

---

### 3. 前端事件监听

**问题**：前端如何显示 `cua_request`？

**当前理解**：
- 前端通过 EventSource 监听 SSE
- `cua_request` 事件会被转发给前端
- 前端显示 "AI 正在请求 Excel 数据..."

**需要确认**：
- [ ] 前端是否已有 `cua_request` 的 UI 组件？
- [ ] 是否需要显示进度（加载中...）？

---

## 下一步行动

### 立即需要做的

1. **确认 Local Engine 能力**
   - 运行环境（Python 版本、操作系统）
   - 是否已安装 `pywin32`
   - 是否有 COM 访问权限
   - 测试简单的 Excel COM 调用

2. **讨论数据大小限制**
   - 默认行数限制
   - 是否需要压缩
   - 是否需要分块传输

3. **确认超时配置**
   - 各请求类型的默认超时
   - 是否允许自定义

4. **选择实施阶段**
   - 从 MVP 开始？
   - 还是直接实现完整功能？

### 可以稍后讨论的

- 缓存策略
- 并发处理
- 安全性措施
- 其他请求类型（AutoCAD、Word）

---

## 附录：v2 vs v3 对比

| 方面 | v2 | v3 |
|------|----|----|
| 代码集成位置 | ❌ 不明确 | ✅ 精确标注行号 |
| Local Engine 实现 | ⚠️ 框架代码 | ✅ 完整实现（含 COM） |
| 数据格式 | ⚠️ Pydantic 定义 | ✅ TypeScript + 示例 |
| 错误处理 | ⚠️ 概念性 | ✅ 具体异常捕获 |
| 扩展性设计 | ❌ 无 | ✅ 详细方案（压缩、分块、缓存） |
| 实施计划 | ❌ 无 | ✅ 4 阶段计划 |
| 性能考虑 | ❌ 无 | ✅ 性能预估表 |
| 安全性 | ❌ 无 | ✅ 路径白名单、只读访问 |

---

## 总结

### v3 设计的核心优势

1. ✅ **可直接实施**：代码位置明确，复制即可用
2. ✅ **完整的实现**：包括 COM 调用、错误处理、资源清理
3. ✅ **充分考虑扩展性**：数据大小、并发、缓存、安全
4. ✅ **分阶段实施**：从 MVP 开始，逐步完善

### 最重要的讨论点

1. 🔴 **Local Engine COM 能力**（决定是否可行）
2. 🔴 **数据大小限制**（影响用户体验）
3. 🔴 **超时配置**（影响稳定性）

### 建议的下一步

1. **验证 Local Engine 能力**（30 分钟）
2. **讨论数据限制和超时**（15 分钟）
3. **实施 MVP**（2-3 天）
4. **根据测试结果调整设计**

---

**准备好开始实施了吗？还是需要进一步讨论某些点？**
