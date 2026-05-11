# AI Run 事件管理方案总结

## 问题理解

### 真实架构

```
┌─────────┐         SSE          ┌────────────────────┐         SSE          ┌────────────────┐
│  前端   │ ←─────────────────── │ Engineering Agent  │ ←─────────────────── │  AI Run 服务   │
│         │   只接收schema事件    │   后端             │   接收所有事件        │  (FastAPI)     │
└─────────┘                       │ - executor.py      │                       │ - app_async_   │
                                  │ - ai_run_client.py │                       │   langchain.py │
                                  └────────────────────┘                       └────────────────┘
```

### 核心问题

1. **功能已实现**：CUA事件流式输出都已经工作（除了 `cua_request` 未实现）
2. **管理混乱**：
   - 事件定义散落在各层（loop, planner, actor）
   - 没有统一的事件格式验证
   - 前端/内部事件没有明确区分
   - 难以维护和扩展

3. **用户需求**：
   - **只有 schema 中定义的事件才发送给前端**
   - **其他都是内部事件**（用于日志、调试）
   - 统一管理事件格式

## 解决方案

### 设计原则

1. **两层过滤**：
   - **AI Run 服务**：生成标准格式的所有事件（前端+内部）
   - **Engineering Agent**：过滤并只转发前端可见事件

2. **向后兼容**：
   - 通过 EventAdapter 兼容现有代码
   - 不破坏现有功能

3. **清晰分类**：
   - 前端可见事件：`text`, `cua_*`, `client_request`, `error`
   - 内部事件：`internal.*`, `node_complete`, `config_info`, 等

### 架构设计

```
[AI Run 服务内部]
useit_loop_async_langchain()
  ↓ yield 原始事件
EventAdapter.convert()
  ↓ 转换为标准事件
StreamEventManager
  ↓ 添加 trace_id, 统计
app_async_langchain.py
  ↓ SSE 发送所有标准事件

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Engineering Agent 后端]
AIRunClient.stream_computer_use_action()
  ↓ 接收 SSE 事件
_should_forward_to_frontend()
  ↓ 过滤事件
  ├─ 前端可见 → yield 给 executor
  └─ 内部事件 → 仅记录日志
executor.py
  ↓ yield 给前端

━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[前端]
EventSource 接收
  ↓
只收到 schema 定义的事件
```

## 实施步骤

### ✅ Step 1: 创建事件系统基础设施（已完成）

创建了以下文件：
- `AI_Run/useit_ai_run/events/schemas.py` - 事件Schema定义
- `AI_Run/useit_ai_run/events/adapter.py` - 事件转换
- `AI_Run/useit_ai_run/events/manager.py` - 事件流管理
- `AI_Run/useit_ai_run/events/filter.py` - 事件过滤

### 📝 Step 2: 修改 AI Run 服务

**文件**: `d:\develop\Useit-New\AI_Run\app_async_langchain.py`

**修改点**：在 `event_stream()` 函数中集成 `StreamEventManager`

**改动量**：约10行代码

**效果**：输出标准格式的事件，带 trace_id 和时间戳

### 📝 Step 3: 修改 Engineering Agent 后端

**文件**: `d:\develop\Useit-New\engineering_agent\backend\app\services\workflow\ai_run_client.py`

**修改点**：
1. 添加 `_should_forward_to_frontend()` 方法
2. 在 `stream_computer_use_action()` 中调用过滤

**改动量**：约30行代码

**效果**：只转发 schema 定义的前端可见事件

## 事件分类

### 前端可见事件（根据 message-schema-v4.md）

| 事件类型 | 说明 | 示例 |
|---------|------|------|
| `text` | 文本说明 | `{"type": "text", "delta": "开始处理..."}` |
| `client_request` | 请求客户端操作 | `{"type": "client_request", "requestId": "req_1", "action": "screenshot"}` |
| `cua_start` | CUA步骤开始 | `{"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "..."}` |
| `cua_delta` | 思考过程增量 | `{"type": "cua_delta", "cuaId": "cua_1", "reasoning": "...", "kind": "planner"}` |
| `cua_update` | 动作更新 | `{"type": "cua_update", "cuaId": "cua_1", "content": {...}, "kind": "actor"}` |
| `cua_request` | 请求数据（未实现） | `{"type": "cua_request", "cuaId": "cua_2", "requestType": "excel_snapshot"}` |
| `cua_end` | CUA步骤结束 | `{"type": "cua_end", "cuaId": "cua_1", "status": "completed"}` |
| `error` | 错误 | `{"type": "error", "content": "错误信息"}` |

### 内部事件（不发送给前端）

| 事件类型 | 说明 | 处理方式 |
|---------|------|---------|
| `internal.*` | 所有内部事件 | 仅记录日志 |
| `config_info` | 配置信息 | 仅记录日志 |
| `status` | 状态更新 | 仅记录日志 |
| `metadata` | 元数据 | 仅记录日志 |
| `final_result` | 最终结果 | 仅记录日志 |
| `node_complete` | 节点完成 | 仅记录日志 |
| `planner_complete` | Planner完成 | 仅记录日志 |
| `actor_complete` | Actor完成 | 仅记录日志 |
| `done` | 流结束标记 | 在executor层处理 |

## 优势

### 1. 解决管理混乱问题

- ✅ 统一的事件Schema定义（Pydantic）
- ✅ 类型安全的事件验证
- ✅ 清晰的前端/内部事件分类
- ✅ trace_id 追踪整个请求链路

### 2. 职责分离

- **AI Run 服务**：专注于生成准确的事件
- **Engineering Agent**：专注于过滤和转发

### 3. 向后兼容

- 通过 EventAdapter 兼容现有代码
- 不需要一次性修改所有代码
- 可以逐步迁移

### 4. 易于维护

- 事件定义集中在一个文件
- 过滤规则清晰明确
- 新增事件类型只需修改两处

### 5. 可观测性

- 所有事件都有 timestamp 和 trace_id
- 内部事件记录到日志
- 统计信息监控事件流

## 与大公司方案对比

| 特性 | OpenAI | Anthropic | LangChain | 你的方案 |
|------|--------|-----------|-----------|---------|
| 统一Schema | ✅ | ✅ | ✅ | ✅ (Pydantic) |
| 类型安全 | ✅ | ✅ | ✅ | ✅ |
| 事件过滤 | ✅ | ✅ | ✅ | ✅ (两层) |
| trace_id追踪 | ✅ | ✅ | ✅ | ✅ |
| 向后兼容 | - | - | - | ✅ (Adapter) |
| 内部事件管理 | ✅ | ✅ | ✅ | ✅ |

## 文件清单

### 已创建的文件（基础设施）

```
AI_Run/
├── useit_ai_run/events/
│   ├── __init__.py          ✅ 模块导出
│   ├── schemas.py           ✅ 事件Schema定义
│   ├── adapter.py           ✅ 事件转换适配器
│   ├── manager.py           ✅ 事件流管理器
│   └── filter.py            ✅ 事件过滤器
│
├── doc/
│   ├── README.md            ✅ 文档索引
│   ├── event_system_design_v2.md     ✅ 架构设计（v2修正版）
│   ├── event_system_usage.md         ✅ 使用指南
│   ├── event_system_migration.md     ✅ 迁移指南
│   ├── implementation_plan.md        ✅ 实施计划
│   └── SOLUTION_SUMMARY.md           ✅ 方案总结（本文档）
│
└── examples/
    └── event_system_example.py        ✅ 示例代码
```

### 需要修改的文件

```
AI_Run/
└── app_async_langchain.py    📝 需要修改（第241-404行）

engineering_agent/backend/app/services/workflow/
├── ai_run_client.py          📝 需要修改（添加过滤逻辑）
└── executor.py               ℹ️ 可选修改（如需要）
```

## 下一步行动

### 立即可做

1. **测试示例代码**
   ```bash
   cd d:\develop\Useit-New\AI_Run
   python examples/event_system_example.py
   ```

2. **阅读文档**
   - 查看 `doc/README.md` 了解完整功能
   - 查看 `doc/implementation_plan.md` 了解具体实施步骤

### 需要你确认

在开始修改代码前，请确认：

1. ✅ 是否同意这个架构设计？
2. ✅ 是否同意两层过滤的策略？
3. ✅ 是否需要我帮你实际修改代码？

### 如果同意，我可以帮你：

1. 修改 `app_async_langchain.py`
2. 修改 `ai_run_client.py`
3. 创建测试脚本验证事件流转
4. 提供详细的测试和验证步骤

## 总结

这个方案：

- ✅ **解决了管理混乱问题** - 统一事件格式和管理
- ✅ **保持功能完整性** - 不破坏现有功能
- ✅ **明确事件分类** - 前端/内部事件清晰区分
- ✅ **易于维护扩展** - 新增事件类型简单
- ✅ **参考业界最佳实践** - 借鉴 OpenAI、Anthropic 等方案

最重要的是，**改动量小，风险低，可以逐步迁移**。
