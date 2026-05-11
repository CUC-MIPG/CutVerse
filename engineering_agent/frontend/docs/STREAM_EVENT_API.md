# 流式事件接口规范 (Stream Event API)

> 本文档定义了后端向前端推送流式事件的标准格式。前端通过 SSE (Server-Sent Events) 接收这些事件并实时渲染 UI。

---

## 目录

1. [概述](#概述)
2. [传输协议](#传输协议)
3. [层级结构](#层级结构)
4. [事件类型详解](#事件类型详解)
5. [完整示例](#完整示例)
6. [最佳实践](#最佳实践)

---

## 概述

### 设计原则

1. **流式输出**：所有事件通过 SSE 流式推送，前端实时渲染
2. **层级嵌套**：Node → Tool/CUA 的父子关系，通过 `nodeId` 关联
3. **生命周期完整**：每种卡片都有 `start` → `delta/update` → `end` 的完整生命周期
4. **幂等性**：相同 ID 的事件可以安全重复处理

### 卡片类型

| 类型 | 说明 | 层级 |
|------|------|------|
| `node` | Workflow 节点 | 父级 |
| `tool` | 工具调用 | 子级（属于某个 Node） |
| `cua` | Computer Use Agent 步骤 | 子级（属于某个 Node） |

---

## 传输协议

### 请求格式

```
POST /api/v1/workflow/run
Content-Type: application/json

{
  "message": "用户输入",
  "mode": "workflow",
  "project_id": "xxx",
  ...
}
```

### 响应格式

- **Content-Type**: `text/event-stream` 或 `application/x-ndjson`
- **编码**: UTF-8
- **格式**: 每行一个 JSON 对象，以 `\n` 分隔

```
{"type": "text", "delta": "正在分析您的需求..."}\n
{"type": "node_start", "nodeId": "node_1", ...}\n
{"type": "cua_start", "cuaId": "cua_1", "nodeId": "node_1", ...}\n
...
```

---

## 层级结构

### 嵌套关系图

```
Message (一条 assistant 消息)
│
├── TextBlock: "好的，我来帮你完成..."
│
├── Node Card (id: "node_1", type: "computer-use")     ← 父级
│   │
│   ├── CUA Card (cuaId: "cua_1", nodeId: "node_1")   ← 子级
│   ├── CUA Card (cuaId: "cua_2", nodeId: "node_1")   ← 子级
│   └── Tool Card (toolId: "tool_1", nodeId: "node_1") ← 子级
│
├── TextBlock: "第一个节点完成，继续下一步..."
│
├── Node Card (id: "node_2", type: "rag")              ← 父级
│   │
│   └── Tool Card (toolId: "tool_2", nodeId: "node_2") ← 子级
│
├── TextBlock: "任务全部完成！"
│
└── CompletionBlock
```

### 关联规则

1. **Node 是父级**：`node_start` 创建 Node 卡片，使用 `nodeId` 作为唯一标识
2. **Tool/CUA 是子级**：必须携带 `nodeId` 字段，表示属于哪个 Node
3. **折叠联动**：前端折叠 Node 时，会隐藏所有 `nodeId` 匹配的子卡片

### ⚠️ Node 内部的 Text 处理

**当前限制**：`TextBlock` 没有 `nodeId` 字段，因此 Node 内部的 text 事件**不会随 Node 折叠**。

**推荐做法**：

| 场景 | 处理方式 |
|------|----------|
| Node 内部的简短说明 | 放在 `node_start.instruction` 字段中 |
| Tool/CUA 的思考过程 | 使用 `tool_delta` 或 `cua_delta` 的 `reasoning` 字段 |
| Node 之间的过渡文字 | 在 `node_end` 之后、下一个 `node_start` 之前发送 `text` 事件 |

**示例：正确的事件顺序**

```
❌ 错误（text 在 Node 内部，折叠时不会隐藏）：
node_start → text("正在执行...") → cua_start → cua_end → node_end

✅ 正确（text 在 Node 外部）：
text("好的，开始执行任务") → node_start → cua_start → cua_end → node_end → text("任务完成！")

✅ 正确（使用 instruction 字段）：
node_start(instruction="正在执行浏览器操作") → cua_start → cua_end → node_end
```

---

## 事件类型详解

### 1. 文本事件

#### `text` - 文本增量

流式输出文本内容，前端会自动追加到当前 TextBlock。

```json
{
  "type": "text",
  "delta": "这是增量文本内容"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"text"` | ✅ | 事件类型 |
| `delta` | `string` | ✅ | 增量文本（支持 Markdown） |

#### `error` - 错误信息

```json
{
  "type": "error",
  "message": "API 调用失败",
  "code": "API_ERROR"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"error"` | ✅ | 事件类型 |
| `message` | `string` | ✅ | 错误描述 |
| `code` | `string` | ❌ | 错误码 |

---

### 2. Node 事件（Workflow 节点）

Node 是 Workflow 的执行单元，可以包含多个 Tool 或 CUA 操作。

#### `node_start` - 节点开始

```json
{
  "type": "node_start",
  "nodeId": "node_abc123",
  "title": "执行电脑操作",
  "nodeType": "computer-use",
  "instruction": "打开浏览器并访问目标网站",
  "progress": {
    "current": 1,
    "total": 3,
    "message": "正在初始化..."
  },
  "startedAt": 1704067200000
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"node_start"` | ✅ | 事件类型 |
| `nodeId` | `string` | ✅ | 节点唯一 ID（用于关联子卡片） |
| `title` | `string` | ✅ | 节点标题 |
| `nodeType` | `enum` | ✅ | 节点类型，见下表 |
| `instruction` | `string` | ❌ | 节点任务说明 |
| `progress` | `NodeProgress` | ❌ | 进度信息 |
| `startedAt` | `number` | ❌ | 开始时间戳（毫秒） |

**nodeType 枚举值：**

| 值 | 说明 |
|-----|------|
| `rag` | RAG 检索增强 |
| `export` | 导出操作 |
| `cua` | Computer Use Agent |
| `computer-use` | Computer Use（同 cua） |
| `general` | 通用节点 |

#### `node_update` - 节点更新（可选）

更新节点进度，前端当前会忽略此事件。

```json
{
  "type": "node_update",
  "nodeId": "node_abc123",
  "progress": {
    "current": 2,
    "total": 3,
    "message": "正在执行第 2 步..."
  }
}
```

#### `node_end` - 节点结束

```json
{
  "type": "node_end",
  "nodeId": "node_abc123",
  "status": "completed",
  "progress": {
    "current": 3,
    "total": 3,
    "message": "执行完成"
  },
  "completedAt": 1704067260000
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"node_end"` | ✅ | 事件类型 |
| `nodeId` | `string` | ✅ | 节点 ID（与 start 对应） |
| `status` | `"completed" \| "failed"` | ✅ | 执行结果 |
| `progress` | `NodeProgress` | ❌ | 最终进度 |
| `completedAt` | `number` | ❌ | 完成时间戳（毫秒） |

---

### 3. Tool 事件（工具调用）

Tool 是具体的工具调用，如修改设计、执行代码等。

#### `tool_start` - 工具开始

```json
{
  "type": "tool_start",
  "toolId": "tool_xyz789",
  "title": "修改设计稿",
  "toolName": "modify_design",
  "input": {
    "file_path": "/designs/main.fig",
    "changes": ["调整颜色", "修改布局"]
  },
  "nodeId": "node_abc123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"tool_start"` | ✅ | 事件类型 |
| `toolId` | `string` | ✅ | 工具调用唯一 ID |
| `title` | `string` | ✅ | 显示标题 |
| `toolName` | `string` | ✅ | 工具名称 |
| `input` | `object` | ❌ | 输入参数 |
| `nodeId` | `string` | ⚠️ | **所属 Node ID（强烈建议提供）** |

#### `tool_delta` - 工具思考过程（流式）

```json
{
  "type": "tool_delta",
  "toolId": "tool_xyz789",
  "reasoning": "正在分析设计文件结构..."
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"tool_delta"` | ✅ | 事件类型 |
| `toolId` | `string` | ✅ | 工具 ID（与 start 对应） |
| `reasoning` | `string` | ✅ | 思考过程增量（会追加） |

#### `tool_end` - 工具结束

```json
{
  "type": "tool_end",
  "toolId": "tool_xyz789",
  "status": "completed",
  "output": "设计稿修改完成，共更新 3 处",
  "duration": 2.5
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"tool_end"` | ✅ | 事件类型 |
| `toolId` | `string` | ✅ | 工具 ID |
| `status` | `"completed" \| "failed"` | ✅ | 执行结果 |
| `output` | `string` | ❌ | 执行结果描述 |
| `duration` | `number` | ❌ | 执行耗时（秒） |

---

### 4. CUA 事件（Computer Use Agent）

CUA 是电脑操作步骤，如点击、输入、截图等。

#### `cua_start` - CUA 步骤开始

```json
{
  "type": "cua_start",
  "cuaId": "cua_step_001",
  "step": 1,
  "title": "点击搜索框",
  "screenshotIndex": 0,
  "nodeId": "node_abc123"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"cua_start"` | ✅ | 事件类型 |
| `cuaId` | `string` | ✅ | CUA 步骤唯一 ID |
| `step` | `number` | ✅ | 步骤序号（从 1 开始） |
| `title` | `string` | ✅ | 步骤标题 |
| `screenshotIndex` | `number` | ❌ | 对应截图索引 |
| `nodeId` | `string` | ⚠️ | **所属 Node ID（强烈建议提供）** |

#### `cua_delta` - CUA 思考过程（流式）

```json
{
  "type": "cua_delta",
  "cuaId": "cua_step_001",
  "reasoning": "{\"Observation\": \"当前页面显示搜索框\", \"Reasoning\": \"需要点击搜索框输入关键词\", \"Action\": \"click\", \"Expectation\": \"搜索框获得焦点\"}",
  "kind": "planner"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"cua_delta"` | ✅ | 事件类型 |
| `cuaId` | `string` | ✅ | CUA ID |
| `reasoning` | `string` | ✅ | 思考过程（JSON 格式，前端会解析提取） |
| `kind` | `"planner" \| "actor"` | ✅ | 来源：planner 或 actor |

**reasoning JSON 格式（推荐）：**

```json
{
  "Observation": "观察到的屏幕状态",
  "Reasoning": "决策推理过程",
  "Action": "计划执行的动作",
  "Expectation": "预期结果"
}
```

前端会自动提取这四个字段并格式化显示。

#### `cua_update` - CUA 动作内容更新

```json
{
  "type": "cua_update",
  "cuaId": "cua_step_001",
  "content": {
    "type": "click",
    "x": 500,
    "y": 300
  },
  "kind": "actor"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"cua_update"` | ✅ | 事件类型 |
| `cuaId` | `string` | ✅ | CUA ID |
| `content` | `any` | ✅ | 动作内容（会 JSON.stringify 显示） |
| `kind` | `"actor"` | ✅ | 固定为 actor |

#### `cua_end` - CUA 步骤结束

```json
{
  "type": "cua_end",
  "cuaId": "cua_step_001",
  "status": "completed",
  "title": "点击搜索框",
  "action": {
    "type": "click",
    "x": 500,
    "y": 300
  }
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"cua_end"` | ✅ | 事件类型 |
| `cuaId` | `string` | ✅ | CUA ID |
| `status` | `"completed" \| "failed"` | ✅ | 执行结果 |
| `title` | `string` | ❌ | 更新标题（可选） |
| `action` | `CUAAction` | ❌ | 最终执行的动作 |

**CUAAction 结构：**

```typescript
interface CUAAction {
  type: 'click' | 'type' | 'key' | 'scroll' | 'screenshot' | 'wait';
  x?: number;      // 点击/滚动坐标
  y?: number;
  text?: string;   // 输入文本
  key?: string;    // 按键名称
}
```

---

### 5. 客户端请求事件

需要前端执行本地操作并回调结果。

#### `client_request` - 客户端请求

```json
{
  "type": "client_request",
  "requestId": "req_123456",
  "action": "screenshot",
  "params": {}
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `type` | `"client_request"` | ✅ | 事件类型 |
| `requestId` | `string` | ✅ | 请求 ID（用于回调） |
| `action` | `enum` | ✅ | 动作类型 |
| `params` | `any` | ❌ | 动作参数 |

**action 枚举值：**

| 值 | 说明 | params |
|----|------|--------|
| `screenshot` | 截图 | 无 |
| `execute` | 执行单个动作 | `CUAAction` |
| `execute_actions` | 执行多个动作 | `{ actions: CUAAction[] }` |
| `screen_info` | 获取屏幕信息 | 无 |

前端执行后会回调：`POST /api/v1/workflow/callback/{requestId}`

---

### 6. 工作流完成事件

#### `workflow_complete` - 工作流完成

```json
{
  "type": "workflow_complete"
}
```

前端收到后会显示完成卡片（带点赞/点踩按钮）。

---

## 完整示例

### 场景：执行一个包含多个 Node 的 Workflow

```jsonl
// ========== 开场文字（Node 外部）==========
{"type": "text", "delta": "好的，我来帮你完成这个任务。\n\n"}

// ========== 第一个 Node：电脑操作 ==========
{"type": "node_start", "nodeId": "node_1", "title": "执行电脑操作", "nodeType": "computer-use", "instruction": "打开浏览器访问目标网站"}

// CUA 步骤 1
{"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "截取屏幕", "nodeId": "node_1"}
{"type": "cua_delta", "cuaId": "cua_1", "reasoning": "{\"Observation\": \"正在获取屏幕截图\"}", "kind": "planner"}
{"type": "cua_end", "cuaId": "cua_1", "status": "completed", "action": {"type": "screenshot"}}

// CUA 步骤 2
{"type": "cua_start", "cuaId": "cua_2", "step": 2, "title": "点击浏览器图标", "nodeId": "node_1"}
{"type": "cua_delta", "cuaId": "cua_2", "reasoning": "{\"Observation\": \"桌面显示浏览器图标\", \"Reasoning\": \"需要双击打开浏览器\", \"Action\": \"click\", \"Expectation\": \"浏览器窗口打开\"}", "kind": "planner"}
{"type": "cua_update", "cuaId": "cua_2", "content": {"type": "click", "x": 100, "y": 200}, "kind": "actor"}
{"type": "cua_end", "cuaId": "cua_2", "status": "completed", "action": {"type": "click", "x": 100, "y": 200}}

// CUA 步骤 3
{"type": "cua_start", "cuaId": "cua_3", "step": 3, "title": "输入网址", "nodeId": "node_1"}
{"type": "cua_delta", "cuaId": "cua_3", "reasoning": "{\"Observation\": \"浏览器已打开，地址栏可见\", \"Reasoning\": \"输入目标网址\", \"Action\": \"type\", \"Expectation\": \"地址栏显示输入的网址\"}", "kind": "planner"}
{"type": "cua_update", "cuaId": "cua_3", "content": {"type": "type", "text": "https://example.com"}, "kind": "actor"}
{"type": "cua_end", "cuaId": "cua_3", "status": "completed", "action": {"type": "type", "text": "https://example.com"}}

{"type": "node_end", "nodeId": "node_1", "status": "completed"}

// ========== Node 之间的过渡文字（Node 外部）==========
{"type": "text", "delta": "\n\n浏览器操作完成，接下来进行数据分析。\n\n"}

// ========== 第二个 Node：RAG 检索 ==========
{"type": "node_start", "nodeId": "node_2", "title": "数据检索", "nodeType": "rag", "instruction": "从知识库检索相关信息"}

// Tool 调用
{"type": "tool_start", "toolId": "tool_1", "title": "知识库检索", "toolName": "rag_search", "input": {"query": "目标网站信息"}, "nodeId": "node_2"}
{"type": "tool_delta", "toolId": "tool_1", "reasoning": "正在检索知识库中的相关文档..."}
{"type": "tool_delta", "toolId": "tool_1", "reasoning": "\n找到 3 条相关记录，正在整理..."}
{"type": "tool_end", "toolId": "tool_1", "status": "completed", "output": "检索完成，找到 3 条相关信息", "duration": 1.2}

{"type": "node_end", "nodeId": "node_2", "status": "completed"}

// ========== 结束文字（Node 外部）==========
{"type": "text", "delta": "\n\n任务全部完成！浏览器已成功打开目标网站，并检索到相关信息。"}

{"type": "workflow_complete"}
```

### 关键点说明

| 位置 | 内容类型 | 说明 |
|------|----------|------|
| Node 外部 | `text` 事件 | 开场白、过渡语、总结语 |
| Node 内部 | `cua_delta.reasoning` | CUA 的思考过程（会随 Node 折叠） |
| Node 内部 | `tool_delta.reasoning` | Tool 的思考过程（会随 Node 折叠） |
| Node 开始 | `node_start.instruction` | Node 的任务说明（显示在 Node 卡片中） |

### 事件时序图

```
时间 →

┌─────────────────────────────────────────────────────────────────┐
│  [text] "好的，我来帮你..."           ← Node 外部，始终显示      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  [node_start] nodeId="node_1"         ← Node 卡片（可折叠）     │
│       │                                                         │
│       ├─[cua_start] cuaId="cua_1", nodeId="node_1"             │
│       │    ├─[cua_delta] reasoning...  ← 思考过程，随 Node 折叠 │
│       │    └─[cua_end]                                          │
│       │                                                         │
│       ├─[cua_start] cuaId="cua_2", nodeId="node_1"             │
│       │    ├─[cua_delta] reasoning...                           │
│       │    ├─[cua_update] content...                            │
│       │    └─[cua_end]                                          │
│       │                                                         │
│       └─[cua_start] cuaId="cua_3", nodeId="node_1"             │
│            ├─[cua_delta] reasoning...                           │
│            ├─[cua_update] content...                            │
│            └─[cua_end]                                          │
│                                                                 │
│  [node_end] nodeId="node_1"                                     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  [text] "浏览器操作完成..."           ← Node 外部，始终显示      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  [node_start] nodeId="node_2"         ← 第二个 Node             │
│       │                                                         │
│       └─[tool_start] toolId="tool_1", nodeId="node_2"          │
│            ├─[tool_delta] reasoning... ← 思考过程，随 Node 折叠 │
│            └─[tool_end]                                         │
│                                                                 │
│  [node_end] nodeId="node_2"                                     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  [text] "任务全部完成！..."           ← Node 外部，始终显示      │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  [workflow_complete]                  ← 显示完成卡片            │
└─────────────────────────────────────────────────────────────────┘
```

### 折叠行为说明

| 元素 | 折叠 Node 时 | 说明 |
|------|-------------|------|
| Node 卡片 | 显示（收起状态） | 只显示标题行 |
| 子 CUA 卡片 | **隐藏** | 通过 `nodeId` 关联 |
| 子 Tool 卡片 | **隐藏** | 通过 `nodeId` 关联 |
| `cua_delta.reasoning` | **隐藏** | 在 CUA 卡片内部 |
| `tool_delta.reasoning` | **隐藏** | 在 Tool 卡片内部 |
| Node 外部的 `text` | **始终显示** | 不受折叠影响 |

---

## 最佳实践

### 1. ID 生成规则

| 类型 | 格式建议 | 示例 |
|------|----------|------|
| nodeId | `node_{uuid}` 或 `node_{timestamp}` | `node_abc123` |
| toolId | `tool_{uuid}` 或 `tool_{name}_{timestamp}` | `tool_modify_design_001` |
| cuaId | `cua_{step}_{uuid}` 或 `cua_step_{n}` | `cua_step_001` |

### 2. 必须提供 nodeId

**强烈建议**：所有 `tool_start` 和 `cua_start` 事件都携带 `nodeId`，否则：
- 前端无法正确折叠/展开
- 子卡片会显示为独立卡片，不受 Node 控制

### 3. 事件顺序要求

```
✅ 正确顺序：
node_start → tool_start → tool_delta → tool_end → node_end

❌ 错误顺序：
tool_start → node_start  （Tool 在 Node 之前）
node_end → tool_end      （Node 在 Tool 之前结束）
```

### 4. 流式输出建议

- `text` 事件：建议每 50-100ms 发送一次，或每 10-20 字符发送一次
- `cua_delta` 事件：可以频繁发送，前端会自动累积
- `tool_delta` 事件：同上

### 5. 错误处理

发生错误时：
1. 发送 `error` 事件通知用户
2. 发送对应的 `*_end` 事件，状态设为 `failed`
3. 可选：发送 `workflow_complete` 结束整个流程

```jsonl
{"type": "error", "message": "API 调用超时", "code": "TIMEOUT"}
{"type": "tool_end", "toolId": "tool_1", "status": "failed", "output": "执行超时"}
{"type": "node_end", "nodeId": "node_1", "status": "failed"}
```

---

## 附录：TypeScript 类型定义

完整类型定义请参考：`src/features/chat/handlers/types.ts`

```typescript
// 事件联合类型
type StreamEvent =
  | TextEvent
  | ErrorEvent
  | ClientRequestEvent
  | ToolStartEvent
  | ToolDeltaEvent
  | ToolEndEvent
  | CuaStartEvent
  | CuaDeltaEvent
  | CuaUpdateEvent
  | CuaEndEvent
  | NodeStartEvent
  | NodeUpdateEvent
  | NodeEndEvent
  | WorkflowCompleteEvent;
```
