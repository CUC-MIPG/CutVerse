# 消息类型体系 V3 - 简化方案

> 本文档定义了前后端消息交互的统一数据结构，采用扁平化设计，简化类型系统。

## 目录

1. [设计理念](#1-设计理念)
2. [核心类型定义](#2-核心类型定义)
3. [事件类型](#3-事件类型)
4. [完整场景示例](#4-完整场景示例)
5. [前端处理逻辑](#5-前端处理逻辑)
6. [UI 渲染建议](#6-ui-渲染建议)

---

## 1. 设计理念

### 1.1 核心原则

1. **扁平化** - 所有卡片平铺在同一层级，不使用嵌套结构
2. **统一类型** - 只有 3 种卡片类型：`tool`、`cua`、`node`
3. **事件自描述** - 每个事件自带 id，不依赖"当前上下文"推断目标
   - `text` → TextBlock
   - `tool_start/delta/end` → 自带 `toolId`
   - `cua_start/delta/end` → 自带 `cuaId`
   - `node_start/update/end` → 自带 `nodeId`
4. **Node 作为分隔** - Node 卡片作为"章节标题"，标记工作流的不同阶段

### 1.2 两种模式对比

**Agent 模式**（无 Node）：

```
Message
  └── blocks: [TextBlock, CardBlock(tool), CardBlock(tool), CardBlock(cua), ...]   ← 平铺的卡片（保持顺序）
```

**Workflow 模式**（有 Node）：

```
Message
  └── blocks: [
        TextBlock,
        CardBlock(node:RAG),      ← Node 作为分隔标题
        CardBlock(tool),          ← 属于 RAG Node（通过 nodeId 关联）
        CardBlock(tool),
        CardBlock(node:Export),   ← 下一个 Node
        CardBlock(tool)
      ]
```

### 1.3 为什么不用嵌套？

| 方案                  | 优点                        | 缺点                        |
| --------------------- | --------------------------- | --------------------------- |
| **嵌套** (`children`) | 结构清晰                    | UI 复杂、样式难控制、层级深 |
| **平铺** (`nodeId`)   | UI 简洁、渲染简单、易于维护 | 需要通过 nodeId 关联        |

我们选择**平铺方案**，通过 `nodeId` 字段关联卡片到所属 Node，UI 更简洁优雅。

### 1.4 blocks 数组：保持顺序

**核心设计：** 使用 `blocks` 数组保持 TextBlock 和 CardBlock 的交替顺序。

```
blocks: [
  TextBlock,    ← 开头的文本
  CardBlock,    ← 卡片 1
  CardBlock,    ← 卡片 2
  TextBlock,    ← 中间的文本
  CardBlock,    ← 卡片 3
  TextBlock,    ← 结尾的文本
]
```

**为什么需要这样设计？**

1. **保持顺序** - 文本和卡片的出现顺序是有意义的，需要保留
2. **灵活穿插** - 文本可以出现在任何卡片之间，不仅仅是开头和结尾
3. **简化渲染** - 按顺序遍历 blocks 即可，不需要复杂的位置计算

**示例：**

```
用户问："分析图纸并给出建议"

blocks 顺序:
┌─────────────────────────────────────────┐
│ [Text] "好的，让我来分析..."             │
├─────────────────────────────────────────┤
│ [Card] 🔧 分析图纸结构                   │
├─────────────────────────────────────────┤
│ [Text] "结构分析完成，发现问题..."        │  ← 文本穿插在卡片之间
├─────────────────────────────────────────┤
│ [Card] 🔧 检查设计规范                   │
├─────────────────────────────────────────┤
│ [Card] 🔧 生成优化建议                   │
├─────────────────────────────────────────┤
│ [Text] "## 优化建议\n\n1. ..."          │  ← 最终的报告内容
└─────────────────────────────────────────┘
```

---

## 2. 核心类型定义

### 2.1 Message（消息）

```typescript
interface Message {
  id: string;                    // 消息唯一 ID
  kind: 'user' | 'assistant';    // 消息角色
  timestamp: number;             // 时间戳
  
  // ===== 核心：内容块数组（保持顺序）=====
  blocks: ContentBlock[];        // 文本和卡片交替出现，保持顺序
  
  // ===== 辅助数据 =====
  screenshots?: string[];        // CUA 截图（base64 数组，通常由客户端采集并本地维护；不推荐在 SSE 中重复传输）
}

/**
 * 内容块：文本或卡片
 * 
 * 示例顺序：
 * [
 *   { type: 'text', content: '让我帮你分析...' },
 *   { type: 'card', card: { id: 'tool_1', ... } },
 *   { type: 'text', content: '分析完成，接下来...' },
 *   { type: 'card', card: { id: 'tool_2', ... } },
 *   { type: 'text', content: '全部完成！' }
 * ]
 */
type ContentBlock = TextBlock | CardBlock;

interface TextBlock {
  type: 'text';
  content: string;               // Markdown 文本
}

interface CardBlock {
  type: 'card';
  card: Card;                    // 卡片数据
}
```

### 2.2 Card（统一卡片类型）

```typescript
interface Card {
  id: string;                    // 卡片唯一 ID
  type: 'tool' | 'cua' | 'node'; // 卡片类型
  status: 'pending' | 'running' | 'completed' | 'failed';
  title: string;                 // 显示标题
  
  // ===== 通用字段 =====
  content?: string;              // 描述或结果摘要
  startedAt?: number;            // 开始时间戳
  completedAt?: number;          // 完成时间戳
  
  // ===== Tool 特有字段 =====
  toolName?: string;             // 工具名称（如 'modify_design'）
  input?: Record<string, any>;   // 输入参数
  output?: string;               // 执行结果
  reasoning?: string;            // LLM 思考过程（Markdown）
  duration?: number;             // 执行耗时（秒）
  
  // ===== CUA 特有字段 =====
  step?: number;                 // CUA 步骤序号
  reasoning?: string;            // Planner 思考过程（Markdown）
  action?: CUAAction;            // 执行的动作
  screenshotIndex?: number;      // 对应 screenshots 数组的索引
  
  // ===== Node 特有字段（Workflow 模式）=====
  nodeType?: 'rag' | 'export' | 'cua' | 'general';
  progress?: NodeProgress;       // 进度信息
  
  // ===== 关联字段 =====
  nodeId?: string;               // 所属 Node ID（Tool/CUA 卡片用）
}

interface CUAAction {
  type: 'click' | 'type' | 'key' | 'scroll' | 'screenshot' | 'wait';
  x?: number;
  y?: number;
  text?: string;
  key?: string;
}

interface NodeProgress {
  current: number;               // 当前步骤（从 1 开始）
  total?: number;                // 总步骤数（可选）
  message?: string;              // 进度描述
}
```

---

## 3. 事件类型

### 3.1 设计原则

**极简规则：每个事件自描述，不依赖"当前上下文"推断目标。**

- `text` 事件：追加到 TextBlock（没有 id）
- `tool_*/cua_*/node_*` 事件：自带 `toolId/cuaId/nodeId`，明确指向哪个实体
- **没有"路由规则"**——前端不需要维护"当前 running 是谁"来猜测该写到哪里
- **没有 patch/target 概念**——`_delta` 就是追加拼接文本，`_update`是追加原子操作, `_end` 就是设置最终状态

### 3.2 事件总览

| 事件类型         | 是否带 ID     | 说明                                      |
| ---------------- | ------------- | ----------------------------------------- |
| `text`           | ❌             | 追加到 TextBlock                          |
| `tool_start`     | ✅ `toolId`    | 创建 Tool                                 |
| `tool_delta`     | ✅ `toolId`    | 追加 Tool 的 reasoning                    |
| `tool_end`       | ✅ `toolId`    | 结束 Tool，设置 status/output/duration    |
| `cua_start`      | ✅ `cuaId`     | 创建 CUA 步骤                             |
| `cua_request`    | ✅ `cuaId`     | 请求客户端信息（Office文件/网页/软件状态）|
| `cua_delta`      | ✅ `cuaId`     | 追加 CUA 的 reasoning（Planner 思考过程） |
| `cua_update`     | ✅ `cuaId`     | 更新 CUA 的 content（Actor 动作信息）     |
| `cua_end`        | ✅ `cuaId`     | 结束 CUA，设置 status/action              |
| `node_start`     | ✅ `nodeId`    | 创建 Node（章节标题）                     |
| `node_update`    | ✅ `nodeId`    | 更新 Node 的 progress                     |
| `node_end`       | ✅ `nodeId`    | 结束 Node                                 |
| `error`          | ❌             | 显示错误                                  |
| `client_request` | ✅ `requestId` | 请求客户端执行动作（截图/点击等）         |

### 3.3 事件结构定义

```typescript
// ==================== 通用事件 ====================

/** 文本增量 - 追加到 TextBlock */
interface TextEvent {
  type: 'text';
  delta: string;
}

/** 错误 */
interface ErrorEvent {
  type: 'error';
  message: string;
  code?: string;
}

/** 请求客户端执行动作（CUA 场景） */
interface ClientRequestEvent {
  type: 'client_request';
  requestId: string;
  action: 'screenshot' | 'execute' | 'screen_info';
  params?: any;
}

// ==================== Tool 事件 ====================

/** 开始 Tool */
interface ToolStartEvent {
  type: 'tool_start';
  toolId: string;
  title: string;
  toolName: string;
  input?: Record<string, any>;
  nodeId?: string;  // 所属 Node（Workflow 模式）
}

/** Tool reasoning 增量 */
interface ToolDeltaEvent {
  type: 'tool_delta';
  toolId: string;
  reasoning: string;  // 追加到 tool.reasoning
}

/** 结束 Tool */
interface ToolEndEvent {
  type: 'tool_end';
  toolId: string;
  status: 'completed' | 'failed';
  output?: string;
  duration?: number;
}

// ==================== CUA 事件 ====================

/** 开始 CUA 步骤 */
interface CuaStartEvent {
  type: 'cua_start';
  cuaId: string;
  step: number;
  title: string;
  screenshotIndex?: number;  // 引用 message.screenshots[index]
  nodeId?: string;
}

/** CUA 请求客户端信息 */
interface CuaRequestEvent {
  type: 'cua_request';
  cuaId: string;
  requestId: string;             // 请求唯一ID，用于回调匹配
  requestType: string;           // 请求类型标识，供Local Engine识别处理方式
  params: Record<string, any>;   // 通用参数字典，由Local Engine根据requestType解析
  timeout?: number;              // 请求超时（秒），默认30秒
}

/**
 * 设计说明：
 * 
 * 1. **统一接口设计**：params 采用通用字典结构，避免复杂的嵌套类型定义
 * 2. **Local Engine 自主解析**：requestType 只作为标识，具体参数解析由 Local Engine 根据自身能力处理
 * 3. **易于扩展**：新增 requestType 不需要修改前端接口定义
 * 4. **降低耦合**：前端只负责透传 params，不需要了解各种参数结构
 * 
 * 示例 requestType：
 * - 'excel_snapshot': Excel文件数据快照
 * - 'web_snapshot': Web页面内容抓取
 * - 'software_state': 软件窗口状态获取
 * - 'file_content': 文件内容读取
 * - 'system_info': 系统信息收集
 * - 'cad_analysis': CAD图纸分析（自定义扩展）
 */

/** CUA 思考过程增量 */
interface CuaDeltaEvent {
  type: 'cua_delta';
  cuaId: string;
  reasoning: string;  // 追加到 cua.reasoning（Planner 思考过程）
  kind: 'planner';    // 角色标识：规划者
}

/** CUA 动作信息更新 */
interface CuaUpdateEvent {
  type: 'cua_update';
  cuaId: string;
  content: any;       // 更新 cua.content（Actor 动作信息）
  kind: 'actor';      // 角色标识：执行者
}

/** 结束 CUA 步骤 */
interface CuaEndEvent {
  type: 'cua_end';
  cuaId: string;
  status: 'completed' | 'failed';
  title?: string;   // 可更新标题（如 "点击搜索框"）
  action?: CUAAction;
}

// ==================== Node 事件 ====================

/** 开始 Node（Workflow 章节） */
interface NodeStartEvent {
  type: 'node_start';
  nodeId: string;
  title: string;
  nodeType: 'rag' | 'export' | 'cua' | 'general';
  progress?: NodeProgress;
}

/** 更新 Node 进度 */
interface NodeUpdateEvent {
  type: 'node_update';
  nodeId: string;
  progress: NodeProgress;
}

/** 结束 Node */
interface NodeEndEvent {
  type: 'node_end';
  nodeId: string;
  status: 'completed' | 'failed';
  progress?: NodeProgress;
}

// ==================== 联合类型 ====================

type StreamEvent =
  | TextEvent
  | ErrorEvent
  | ClientRequestEvent
  | ToolStartEvent
  | ToolDeltaEvent
  | ToolEndEvent
  | CuaStartEvent
  | CuaRequestEvent
  | CuaDeltaEvent
  | CuaUpdateEvent
  | CuaEndEvent
  | NodeStartEvent
  | NodeUpdateEvent
  | NodeEndEvent;
```

### 3.4 截图流程（CUA 场景）

截图由**客户端采集并本地存储**，后端不通过 SSE 重传 base64。

```
后端                              前端                           本地引擎
  │                                │                                │
  │ ── client_request ──────────▶ │                                │
  │    (action='screenshot',      │ ── 调用截图 ─────────────────▶ │
  │     requestId='r1')           │                                │
  │                               │ ◀─ 返回 base64 ─────────────── │
  │                               │                                │
  │                               │ 1. 存入 message.screenshots[n] │
  │ ◀─ POST /callback/r1 ──────── │ 2. 回调后端                    │
  │    (result: base64)           │                                │
  │                               │                                │
  │ ── cua_start ───────────────▶ │                                │
  │    (screenshotIndex=n)        │ 3. 渲染 CUA 卡片，引用本地截图  │
```

---

## 4. 完整场景示例

### 4.1 场景一：Agent 模式 - 简单 Tool 调用

用户问："帮我修改设计参数，将宽度改为 5 米"

```python
# ========== 后端事件流 ==========

# 1. LLM 开始思考（流式输出到 TextBlock）
yield {"type": "text", "delta": "好的，"}
yield {"type": "text", "delta": "我来帮您修改设计参数。"}
yield {"type": "text", "delta": "首先需要调用修改工具..."}

# 2. 开始 Tool
yield {
    "type": "tool_start",
    "toolId": "tool_1",
    "title": "修改设计参数",
    "toolName": "modify_design",
    "input": {"width": 5, "unit": "m"}
}

# 3. Tool 执行中... （前端显示 loading 状态）

# 4. Tool 完成
yield {
    "type": "tool_end",
    "toolId": "tool_1",
    "status": "completed",
    "output": "设计参数已更新：宽度 = 5m",
    "duration": 0.8
}

# 5. LLM 继续输出总结（自动追加到新的 TextBlock）
yield {"type": "text", "delta": "\n\n修改完成！"}
yield {"type": "text", "delta": "宽度已成功更新为 5 米。"}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_1",
  kind: "assistant",
  blocks: [
    // 1. 开头的文本
    { 
      type: "text", 
      content: "好的，我来帮您修改设计参数。首先需要调用修改工具..." 
    },
    // 2. Tool 卡片
    { 
      type: "card", 
      card: {
        id: "tool_1",
        type: "tool",
        status: "completed",
        title: "修改设计参数",
        toolName: "modify_design",
        input: { width: 5, unit: "m" },
        output: "设计参数已更新：宽度 = 5m",
        duration: 0.8
      }
    },
    // 3. 结尾的文本
    { 
      type: "text", 
      content: "\n\n修改完成！宽度已成功更新为 5 米。" 
    }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [TextBlock] 好的，我来帮您修改设计参数...            │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🔧 修改设计参数                    ✅   │
├─────────────────────────────────────────────────────┤
│ [TextBlock] 修改完成！宽度已成功更新为 5 米。        │
└─────────────────────────────────────────────────────┘
```

---

### 4.2 场景二：Agent 模式 - Tool 调用带 Reasoning

用户问："分析当前图纸并给出优化建议"

```python
# ========== 后端事件流 ==========

# 1. 开始 Tool
yield {
    "type": "tool_start",
    "toolId": "tool_analyze",
    "title": "分析图纸",
    "toolName": "analyze_drawing"
}

# 2. LLM 思考过程（流式输出到该 Tool 的 reasoning）
yield {"type": "tool_delta", "toolId": "tool_analyze", "reasoning": "让我分析一下当前图纸的结构...\n\n"}
yield {"type": "tool_delta", "toolId": "tool_analyze", "reasoning": "我注意到以下几点：\n"}
yield {"type": "tool_delta", "toolId": "tool_analyze", "reasoning": "1. 渠道断面设计合理\n"}
yield {"type": "tool_delta", "toolId": "tool_analyze", "reasoning": "2. 但坡度可能需要调整\n"}
yield {"type": "tool_delta", "toolId": "tool_analyze", "reasoning": "3. 建议增加防渗措施\n"}

# 3. Tool 完成
yield {
    "type": "tool_end",
    "toolId": "tool_analyze",
    "status": "completed",
    "output": "分析完成，发现 3 个优化点",
    "duration": 2.1
}

# 4. LLM 输出最终建议（追加到 TextBlock）
yield {"type": "text", "delta": "\n\n## 优化建议\n\n"}
yield {"type": "text", "delta": "根据分析结果，建议您：\n"}
yield {"type": "text", "delta": "1. 将坡度从 1:2 调整为 1:2.5\n"}
yield {"type": "text", "delta": "2. 增加复合土工膜防渗层\n"}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_2",
  kind: "assistant",
  blocks: [
    // 1. Tool 卡片（reasoning 在卡片内部）
    { 
      type: "card", 
      card: {
        id: "tool_analyze",
        type: "tool",
        status: "completed",
        title: "分析图纸",
        toolName: "analyze_drawing",
        // reasoning 是 tool_delta 流式追加的
        reasoning: "让我分析一下当前图纸的结构...\n\n我注意到以下几点：\n1. 渠道断面设计合理\n2. 但坡度可能需要调整\n3. 建议增加防渗措施\n",
        output: "分析完成，发现 3 个优化点",
        duration: 2.1
      }
    },
    // 2. Tool 完成后的文本（text 事件追加到新的 TextBlock）
    { 
      type: "text", 
      content: "\n\n## 优化建议\n\n根据分析结果，建议您：\n1. 将坡度从 1:2 调整为 1:2.5\n2. 增加复合土工膜防渗层\n" 
    }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [CardBlock] 🔧 分析图纸                        ✅   │
│   └─ reasoning: "让我分析一下..."（可展开查看）     │
├─────────────────────────────────────────────────────┤
│ [TextBlock]                                         │
│   ## 优化建议                                       │
│   根据分析结果，建议您：                             │
│   1. 将坡度从 1:2 调整为 1:2.5                      │
│   2. 增加复合土工膜防渗层                           │
└─────────────────────────────────────────────────────┘
```

**说明：** 

- `tool_delta` 事件自带 `toolId`，明确追加到哪个 Tool 的 `reasoning`
- `text` 事件追加到 TextBlock（Tool 结束后会自动创建新 TextBlock）

---

### 4.3 场景三：Agent 模式 - CUA 多步操作

用户问："帮我在 91 卫图助手中搜索'成都市'的地图"

```python
# ========== 后端事件流 ==========

# 1. 初始说明
yield {"type": "text", "delta": "好的，我来帮您操作 91 卫图助手。\n\n"}

# ===== 第 1 步 =====

# 2. 请求客户端截图
yield {"type": "client_request", "requestId": "req_1", "action": "screenshot"}

# 3. 开始 CUA 步骤
yield {"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "第 1 步", "screenshotIndex": 0}

# 4. CUA 思考过程（流式追加到该 CUA 的 reasoning）
yield {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "我看到了 91 卫图助手的主界面。", "kind": "planner"}
yield {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "需要点击搜索框来输入地址...", "kind": "planner"}

# 5. Actor 动作更新
yield {"type": "cua_update", "cuaId": "cua_1", "content": {"type": "click", "x": 500, "y": 100}, "kind": "actor"}

# ===== Excel 数据分析示例（展示 cua_request 用法）=====

yield {"type": "cua_start", "cuaId": "cua_2", "step": 2, "title": "Excel 数据分析"}

# 1. 思考需要获取数据
yield {"type": "cua_delta", "cuaId": "cua_2", "reasoning": "需要获取Excel文件的完整数据快照进行分析...", "kind": "planner"}

# 2. 请求客户端获取Excel数据
yield {
    "type": "cua_request",
    "cuaId": "cua_2",
    "requestId": "req_excel_snapshot",
    "requestType": "excel_snapshot",
    "params": {
        "file_path": "C:\\Reports\\sales_data.xlsx",  # 或 "ACTIVE_WORKBOOK" 表示当前活动工作簿
        "snapshot_type": "full",                      # "full" | "partial"
        "specific_sheet": "Sheet1",                   # Sheet 名称，默认 "Sheet1"
        "include_formulas": True,                     # 是否包含公式，默认 True
        "include_formats": False,                     # 是否包含格式，默认 False
        "include_charts": False,                      # 是否包含图表（暂不支持）
        "include_pivot_tables": False,                # 是否包含数据透视表（暂不支持）
        "max_rows": 800,                              # 最大行数限制
        "table_range": "A1:F360"                      # 表格范围（可选，覆盖 max_rows）
    },
    "timeout": 60,
    "description": "获取 Excel 文件 Sheet1 的数据快照"
}

# 3. 继续思考（等待数据返回）
yield {"type": "cua_delta", "cuaId": "cua_2", "reasoning": "正在获取Excel数据，包含公式和图表...", "kind": "planner"}

# 4. 基于返回数据生成执行代码
yield {
    "type": "cua_update",
    "cuaId": "cua_2", 
    "content": {
        "type": "code_generation",
        "metadata": {
            "tool_type": "excel",
            "tool_name": "excel_analyzer",
            "config": {
                "language": "powershell",
                "execution_mode": "local"
            },
            "execution": {
                "code": """$excel = New-Object -ComObject Excel.Application
$workbook = $excel.Workbooks.Open('C:\\Reports\\sales_data.xlsx')
$worksheet = $workbook.Worksheets.Item('Sheet1')

# 创建数据透视表和图表
$range = $worksheet.Range('A1:E100')  
$chart = $worksheet.Shapes.AddChart().Chart
$chart.SetSourceData($range)

$workbook.SaveAs('C:\\Reports\\analysis_result.xlsx')
$excel.Quit()""",
                "timeout": 120
            },
            "result": {
                "status": "success",
                "output": "Excel分析完成，已生成报告",
                "generated_files": ["C:\\Reports\\analysis_result.xlsx"],
                "execution_time": 45.2
            }
        }
    },
    "kind": "actor"
}

# 5. CUA 步骤完成
yield {"type": "cua_end", "cuaId": "cua_1", "status": "completed", "title": "点击搜索框", "action": {"type": "click", "x": 500, "y": 100}}

# 14. 最终总结
yield {"type": "workflow_completed", "content": "The workflow finshed."}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_3",
  kind: "assistant",
  screenshots: ["base64_1...", "base64_2...", "base64_3..."],
  blocks: [
    // 1. 开头文本
    { type: "text", content: "好的，我来帮您操作 91 卫图助手。\n\n" },
    
    // 2. CUA 步骤 1
    { 
      type: "card", 
      card: {
        id: "cua_1", type: "cua", status: "completed",
        step: 1, title: "点击搜索框", screenshotIndex: 0,
        reasoning: "我看到了 91 卫图助手的主界面。需要点击搜索框来输入地址...",
        content: {"type": "click", "x": 500, "y": 100},
        action: { type: "click", x: 500, y: 100 }
      }
    },
    
    // 3. CUA 步骤 2
    { 
      type: "card", 
      card: {
        id: "cua_2", type: "cua", status: "completed",
        step: 2, title: "输入搜索内容", screenshotIndex: 1,
        reasoning: "搜索框已激活，现在输入'成都市'...",
        content: {"type": "type", "text": "成都市"},
        action: { type: "type", text: "成都市" }
      }
    },
    
    // 4. CUA 步骤 3
    { 
      type: "card", 
      card: {
        id: "cua_3", type: "cua", status: "completed",
        step: 3, title: "点击搜索", screenshotIndex: 2,
        reasoning: "输入完成，点击搜索按钮...",
        content: {"type": "click", "x": 600, "y": 100},
        action: { type: "click", x: 600, y: 100 }
      }
    },
    
    // 5. 结尾文本
    { type: "text", content: "\n\n✅ 操作完成！已成功搜索'成都市'的地图。" }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [TextBlock] 好的，我来帮您操作 91 卫图助手。         │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🖱️ 第 1 步: 点击搜索框             ✅   │
│   └─ 截图 + 思考过程 + 动作                         │
├─────────────────────────────────────────────────────┤
│ [CardBlock] ⌨️ 第 2 步: 输入搜索内容            ✅   │
│   └─ 截图 + 思考过程 + 动作                         │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🖱️ 第 3 步: 点击搜索               ✅   │
│   └─ 截图 + 思考过程 + 动作                         │
├─────────────────────────────────────────────────────┤
│ [TextBlock] ✅ 操作完成！已成功搜索'成都市'的地图。  │
└─────────────────────────────────────────────────────┘
```

---

### 4.4 场景四：Workflow 模式 - RAG + 导出

用户问："生成渠道比选报告并导出为 Word"

```python
# ========== 后端事件流 ==========

# 1. 工作流开始说明
yield {"type": "text", "delta": "开始执行渠道比选报告工作流...\n\n"}

# ==================== Node 1: RAG 知识检索 ====================

# 2. 开始 Node
yield {"type": "node_start", "nodeId": "node_rag", "title": "RAG 知识检索", "nodeType": "rag", "progress": {"current": 0, "total": 3, "message": "初始化..."}}

# 3. 创建子 Tool：生成查询
yield {"type": "tool_start", "toolId": "tool_query", "title": "生成检索查询", "toolName": "generate_queries", "nodeId": "node_rag"}

# 4. Tool 思考过程
yield {"type": "tool_delta", "toolId": "tool_query", "reasoning": "分析用户需求，生成检索关键词...\n"}
yield {"type": "tool_delta", "toolId": "tool_query", "reasoning": "- 渠道断面设计\n- 比选方案\n"}

# 5. Tool 完成
yield {"type": "tool_end", "toolId": "tool_query", "status": "completed", "output": "生成 2 个查询", "duration": 0.5}

# 6. 更新 Node 进度
yield {"type": "node_update", "nodeId": "node_rag", "progress": {"current": 1, "total": 3, "message": "查询生成完成"}}

# 7. 创建子 Tool：执行检索
yield {"type": "tool_start", "toolId": "tool_retrieve", "title": "知识库检索", "toolName": "retrieve_documents", "nodeId": "node_rag"}

# 8. 检索完成
yield {"type": "tool_end", "toolId": "tool_retrieve", "status": "completed", "output": "找到 5 个相关文档片段", "duration": 1.2}

# 9. 更新 Node 进度
yield {"type": "node_update", "nodeId": "node_rag", "progress": {"current": 2, "total": 3, "message": "检索完成，开始生成报告"}}

# 10. 流式输出报告内容（追加到 TextBlock）
yield {"type": "text", "delta": "\n## 渠道比选报告\n\n"}
yield {"type": "text", "delta": "### 1. 项目概述\n\n本项目位于四川省成都市，主要进行农业灌溉渠道的设计比选...\n\n"}
yield {"type": "text", "delta": "### 2. 方案比选\n\n| 方案 | 断面类型 | 造价 | 评分 |\n|------|---------|------|------|\n| A | 梯形 | 120万 | 85 |\n| B | 矩形 | 150万 | 78 |\n\n"}
yield {"type": "text", "delta": "### 3. 结论\n\n推荐采用方案 A（梯形断面）。\n"}

# 11. Node 完成
yield {"type": "node_end", "nodeId": "node_rag", "status": "completed", "progress": {"current": 3, "total": 3, "message": "报告生成完成"}}

# ==================== Node 2: 导出 Word ====================

# 12. 创建导出 Node
yield {"type": "node_start", "nodeId": "node_export", "title": "导出 Word 文档", "nodeType": "export", "progress": {"current": 0, "total": 2, "message": "准备导出..."}}

# 13. 创建导出 Tool
yield {"type": "tool_start", "toolId": "tool_export", "title": "生成 Word 文档", "toolName": "export_to_word", "nodeId": "node_export"}

# 14. 导出进度
yield {"type": "node_update", "nodeId": "node_export", "progress": {"current": 1, "total": 2, "message": "正在生成文档..."}}

# 15. 导出完成
yield {"type": "tool_end", "toolId": "tool_export", "status": "completed", "output": "文档已生成: 渠道比选报告_20241216.docx", "duration": 1.5}

# 16. Node 完成
yield {"type": "node_end", "nodeId": "node_export", "status": "completed", "progress": {"current": 2, "total": 2, "message": "导出完成"}}

# 17. 最终总结
yield {"type": "text", "delta": "\n📄 [下载报告](https://...)"}
yield {"type": "text", "delta": "\n\n---\n\n✅ 工作流执行完成！报告已导出。"}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_4",
  kind: "assistant",
  blocks: [
    // ===== 开头文本 =====
    { type: "text", content: "开始执行渠道比选报告工作流...\n\n" },
    
    // ===== Node 1: RAG 知识检索 =====
    { 
      type: "card", 
      card: {
        id: "node_rag", type: "node", status: "completed",
        nodeType: "rag", title: "RAG 知识检索",
        progress: { current: 3, total: 3, message: "报告生成完成" }
      }
    },
    
    // Node 1 的子 Tool 1
    { 
      type: "card", 
      card: {
        id: "tool_query", type: "tool", status: "completed",
        nodeId: "node_rag", title: "生成检索查询",
        reasoning: "分析用户需求，生成检索关键词...\n- 渠道断面设计\n- 比选方案\n",
        output: "生成 2 个查询", duration: 0.5
      }
    },
    
    // Node 1 的子 Tool 2
    { 
      type: "card", 
      card: {
        id: "tool_retrieve", type: "tool", status: "completed",
        nodeId: "node_rag", title: "知识库检索",
        output: "找到 5 个相关文档片段", duration: 1.2
      }
    },
    
    // ===== RAG 生成的报告内容（TextBlock）=====
    { 
      type: "text", 
      content: "\n## 渠道比选报告\n\n### 1. 项目概述\n\n本项目位于四川省成都市，主要进行农业灌溉渠道的设计比选...\n\n### 2. 方案比选\n\n| 方案 | 断面类型 | 造价 | 评分 |\n|------|---------|------|------|\n| A | 梯形 | 120万 | 85 |\n| B | 矩形 | 150万 | 78 |\n\n### 3. 结论\n\n推荐采用方案 A（梯形断面）。\n" 
    },
    
    // ===== Node 2: 导出 Word =====
    { 
      type: "card", 
      card: {
        id: "node_export", type: "node", status: "completed",
        nodeType: "export", title: "导出 Word 文档",
        progress: { current: 2, total: 2, message: "导出完成" }
      }
    },
    
    // Node 2 的子 Tool
    { 
      type: "card", 
      card: {
        id: "tool_export", type: "tool", status: "completed",
        nodeId: "node_export", title: "生成 Word 文档",
        output: "文档已生成: 渠道比选报告_20241216.docx", duration: 1.5
      }
    },
    
    // ===== Node 2 完成后的文本 =====
    { type: "text", content: "\n📄 [下载报告](https://...)" },
    
    // ===== 最终总结 =====
    { type: "text", content: "\n\n---\n\n✅ 工作流执行完成！报告已导出。" }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [TextBlock] 开始执行渠道比选报告工作流...            │
├═════════════════════════════════════════════════════┤
│ [CardBlock] 📚 RAG 知识检索                [3/3] ✅ │  ← Node 分隔
├─────────────────────────────────────────────────────┤
│ [CardBlock]   🔧 生成检索查询                  ✅   │  ← 子卡片
├─────────────────────────────────────────────────────┤
│ [CardBlock]   🔍 知识库检索                    ✅   │  ← 子卡片
├─────────────────────────────────────────────────────┤
│ [TextBlock]                                         │
│   ## 渠道比选报告                                   │  ← 报告内容
│   ### 1. 项目概述                                   │
│   本项目位于四川省成都市...                          │
│   ### 2. 方案比选                                   │
│   | 方案 | 断面类型 | 造价 | 评分 |                │
│   ...                                               │
├═════════════════════════════════════════════════════┤
│ [CardBlock] 📄 导出 Word 文档              [2/2] ✅ │  ← Node 分隔
├─────────────────────────────────────────────────────┤
│ [CardBlock]   📝 生成 Word 文档                ✅   │  ← 子卡片
├─────────────────────────────────────────────────────┤
│ [TextBlock] 📄 下载报告                             │
├─────────────────────────────────────────────────────┤
│ [TextBlock] ✅ 工作流执行完成！报告已导出。          │
└─────────────────────────────────────────────────────┘
```

**关键点：** 报告内容作为 TextBlock 插入在 Node 1 的子卡片之后、Node 2 之前，保持了正确的顺序。

---

### 4.5 场景五：Agent 模式 - 多 Tool 调用（文本穿插）

用户问："分析图纸结构，检查规范，然后给出优化建议"

这个场景展示了**文本穿插在多个卡片之间**的情况。

```python
# ========== 后端事件流 ==========

# 1. 开头文本
yield {"type": "text", "delta": "好的，我来帮您完成这三个任务。\n\n"}

# ===== Tool 1: 分析图纸 =====
yield {"type": "tool_start", "toolId": "tool_1", "title": "分析图纸结构", "toolName": "analyze_structure"}

# Tool 1 的 reasoning（流式）
yield {"type": "tool_delta", "toolId": "tool_1", "reasoning": "正在扫描图纸中的图元...\n"}
yield {"type": "tool_delta", "toolId": "tool_1", "reasoning": "识别到 15 个渠道断面、3 条主线路...\n"}

yield {"type": "tool_end", "toolId": "tool_1", "status": "completed", "output": "识别完成：15 个断面，3 条线路", "duration": 1.2}

# 2. Tool 1 完成后的过渡文本
yield {"type": "text", "delta": "\n结构分析完成！发现了一些需要注意的地方。\n\n"}
yield {"type": "text", "delta": "接下来检查是否符合设计规范...\n\n"}

# ===== Tool 2: 检查规范 =====
yield {"type": "tool_start", "toolId": "tool_2", "title": "检查设计规范", "toolName": "check_standards"}

# Tool 2 的 reasoning
yield {"type": "tool_delta", "toolId": "tool_2", "reasoning": "对照《灌溉与排水工程设计规范》...\n"}
yield {"type": "tool_delta", "toolId": "tool_2", "reasoning": "检查断面尺寸、坡度、糙率...\n"}

yield {"type": "tool_end", "toolId": "tool_2", "status": "completed", "output": "发现 2 处不符合规范", "duration": 0.8}

# 3. Tool 2 完成后的过渡文本
yield {"type": "text", "delta": "\n规范检查完成，发现 2 处问题：\n- 断面 3 的坡度过陡\n- 断面 7 的糙率系数偏低\n\n现在生成优化建议...\n\n"}

# ===== Tool 3: 生成建议 =====
yield {"type": "tool_start", "toolId": "tool_3", "title": "生成优化建议", "toolName": "generate_suggestions"}

yield {"type": "tool_delta", "toolId": "tool_3", "reasoning": "综合分析结果，制定优化方案...\n"}

yield {"type": "tool_end", "toolId": "tool_3", "status": "completed", "output": "生成 3 条优化建议", "duration": 0.5}

# 4. 最终的报告内容
yield {"type": "text", "delta": "\n## 优化建议报告\n\n### 问题 1：断面 3 坡度过陡\n**现状：** 坡度 1:1.5\n**建议：** 调整为 1:2.0，符合规范要求\n\n### 问题 2：断面 7 糙率偏低\n**现状：** n = 0.012\n**建议：** 采用混凝土衬砌，n = 0.014\n\n---\n\n✅ 分析完成！以上建议供您参考。"}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_5",
  kind: "assistant",
  blocks: [
    // 1. 开头文本
    { type: "text", content: "好的，我来帮您完成这三个任务。\n\n" },
    
    // 2. Tool 1
    { 
      type: "card", 
      card: {
        id: "tool_1", type: "tool", status: "completed",
        title: "分析图纸结构", toolName: "analyze_structure",
        reasoning: "正在扫描图纸中的图元...\n识别到 15 个渠道断面、3 条主线路...\n",
        output: "识别完成：15 个断面，3 条线路", duration: 1.2
      }
    },
    
    // 3. 过渡文本（Tool 1 → Tool 2）
    { 
      type: "text", 
      content: "\n结构分析完成！发现了一些需要注意的地方。\n\n接下来检查是否符合设计规范...\n\n" 
    },
    
    // 4. Tool 2
    { 
      type: "card", 
      card: {
        id: "tool_2", type: "tool", status: "completed",
        title: "检查设计规范", toolName: "check_standards",
        reasoning: "对照《灌溉与排水工程设计规范》...\n检查断面尺寸、坡度、糙率...\n",
        output: "发现 2 处不符合规范", duration: 0.8
      }
    },
    
    // 5. 过渡文本（Tool 2 → Tool 3）
    { 
      type: "text", 
      content: "\n规范检查完成，发现 2 处问题：\n- 断面 3 的坡度过陡\n- 断面 7 的糙率系数偏低\n\n现在生成优化建议...\n\n" 
    },
    
    // 6. Tool 3
    { 
      type: "card", 
      card: {
        id: "tool_3", type: "tool", status: "completed",
        title: "生成优化建议", toolName: "generate_suggestions",
        reasoning: "综合分析结果，制定优化方案...\n",
        output: "生成 3 条优化建议", duration: 0.5
      }
    },
    
    // 7. 最终报告
    { 
      type: "text", 
      content: "\n## 优化建议报告\n\n### 问题 1：断面 3 坡度过陡\n**现状：** 坡度 1:1.5\n**建议：** 调整为 1:2.0，符合规范要求\n\n### 问题 2：断面 7 糙率偏低\n**现状：** n = 0.012\n**建议：** 采用混凝土衬砌，n = 0.014\n\n---\n\n✅ 分析完成！以上建议供您参考。" 
    }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [TextBlock] 好的，我来帮您完成这三个任务。           │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🔧 分析图纸结构                    ✅   │
│   └─ reasoning: "正在扫描图纸中的图元..."           │
├─────────────────────────────────────────────────────┤
│ [TextBlock] 结构分析完成！发现了一些需要注意的地方。│  ← 穿插文本
│             接下来检查是否符合设计规范...           │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🔧 检查设计规范                    ✅   │
│   └─ reasoning: "对照《灌溉与排水工程设计规范》..." │
├─────────────────────────────────────────────────────┤
│ [TextBlock] 规范检查完成，发现 2 处问题：           │  ← 穿插文本
│             - 断面 3 的坡度过陡                     │
│             - 断面 7 的糙率系数偏低                 │
│             现在生成优化建议...                     │
├─────────────────────────────────────────────────────┤
│ [CardBlock] 🔧 生成优化建议                    ✅   │
├─────────────────────────────────────────────────────┤
│ [TextBlock]                                         │
│   ## 优化建议报告                                   │  ← 最终报告
│   ### 问题 1：断面 3 坡度过陡                       │
│   **现状：** 坡度 1:1.5                             │
│   **建议：** 调整为 1:2.0                           │
│   ...                                               │
│   ✅ 分析完成！                                     │
└─────────────────────────────────────────────────────┘
```

**关键点：**

- 每个 Tool 完成后，LLM 可以输出过渡文本，解释结果或引出下一步
- 这些文本作为独立的 TextBlock 插入到 blocks 数组中
- 最终报告也是一个 TextBlock，位于所有卡片之后

---

### 4.6 场景六：Workflow 模式 - CUA 数据采集 + RAG

用户问："用 91 卫图助手获取线路信息，然后生成报告"

```python
# ========== 后端事件流 ==========

yield {"type": "text", "delta": "开始执行数据采集工作流...\n\n"}

# ==================== Node 1: CUA 数据采集 ====================

yield {"type": "node_start", "nodeId": "node_cua", "title": "CUA 数据采集", "nodeType": "cua", "progress": {"current": 0, "message": "启动 91 卫图助手..."}}

# CUA 步骤 1
yield {"type": "client_request", "requestId": "req_1", "action": "screenshot"}
yield {"type": "cua_start", "cuaId": "cua_1", "step": 1, "title": "第 1 步", "screenshotIndex": 0, "nodeId": "node_cua"}
yield {"type": "cua_delta", "cuaId": "cua_1", "reasoning": "定位到搜索框，准备输入坐标...", "kind": "planner"}
yield {"type": "cua_update", "cuaId": "cua_1", "content": {"type": "click", "x": 200, "y": 50}, "kind": "actor"}
yield {"type": "cua_end", "cuaId": "cua_1", "status": "completed", "title": "点击搜索框", "action": {"type": "click", "x": 200, "y": 50}}

# 更新 Node 进度
yield {"type": "node_update", "nodeId": "node_cua", "progress": {"current": 1, "message": "已点击搜索框"}}

# CUA 步骤 2...（省略类似流程）

# CUA 任务完成
yield {"type": "node_end", "nodeId": "node_cua", "status": "completed", "progress": {"current": 5, "total": 5, "message": "数据采集完成"}}

# Node 1 完成后的过渡文本
yield {"type": "text", "delta": "\n数据采集完成，获取到 3 条线路信息。\n\n"}

# ==================== Node 2: RAG 报告生成 ====================

yield {"type": "node_start", "nodeId": "node_rag", "title": "RAG 报告生成", "nodeType": "rag", "progress": {"current": 0, "total": 2, "message": "分析采集数据..."}}

# RAG 子 Tool
yield {"type": "tool_start", "toolId": "tool_retrieve", "title": "知识库检索", "toolName": "retrieve", "nodeId": "node_rag"}
yield {"type": "tool_delta", "toolId": "tool_retrieve", "reasoning": "检索相关规范和案例...\n"}
yield {"type": "tool_end", "toolId": "tool_retrieve", "status": "completed", "output": "找到 8 个相关片段"}

yield {"type": "node_update", "nodeId": "node_rag", "progress": {"current": 1, "total": 2, "message": "检索完成"}}

# 生成报告（流式输出到 TextBlock）
yield {"type": "text", "delta": "\n## 线路分析报告\n\n### 1. 线路概况\n\n本次采集获取了 3 条候选线路...\n\n### 2. 比选分析\n\n| 线路 | 长度 | 地形 | 评分 |\n|------|------|------|------|\n| A | 12km | 平原 | 92 |\n| B | 15km | 丘陵 | 78 |\n\n"}

yield {"type": "node_end", "nodeId": "node_rag", "status": "completed", "progress": {"current": 2, "total": 2, "message": "报告生成完成"}}

yield {"type": "text", "delta": "\n---\n\n✅ 工作流完成！"}
```

**前端 Message 最终状态：**

```typescript
{
  id: "msg_6",
  kind: "assistant",
  screenshots: ["base64_cua_1...", "base64_cua_2..."],
  blocks: [
    // 开头
    { type: "text", content: "开始执行数据采集工作流...\n\n" },
    
    // Node 1: CUA
    { type: "card", card: { id: "node_cua", type: "node", nodeType: "cua", title: "CUA 数据采集", status: "completed", progress: {...} } },
    { type: "card", card: { id: "cua_1", type: "cua", nodeId: "node_cua", step: 1, title: "点击搜索框", status: "completed", reasoning: "定位到搜索框，准备输入坐标...", content: {"type": "click", "x": 200, "y": 50}, ... } },
    // ... 更多 CUA 步骤
    
    // Node 1 完成后的过渡文本
    { type: "text", content: "\n数据采集完成，获取到 3 条线路信息。\n\n" },
    
    // Node 2: RAG
    { type: "card", card: { id: "node_rag", type: "node", nodeType: "rag", title: "RAG 报告生成", status: "completed", ... } },
    { type: "card", card: { id: "tool_retrieve", type: "tool", nodeId: "node_rag", title: "知识库检索", status: "completed", ... } },
    
    // 报告内容
    { type: "text", content: "\n## 线路分析报告\n\n### 1. 线路概况\n\n本次采集获取了 3 条候选线路...\n\n### 2. 比选分析\n\n| 线路 | 长度 | 地形 | 评分 |\n|------|------|------|------|\n| A | 12km | 平原 | 92 |\n| B | 15km | 丘陵 | 78 |\n\n" },
    
    // 结尾
    { type: "text", content: "\n---\n\n✅ 工作流完成！" }
  ]
}
```

**blocks 顺序图示：**

```
┌─────────────────────────────────────────────────────┐
│ [TextBlock] 开始执行数据采集工作流...                │
├═════════════════════════════════════════════════════┤
│ [CardBlock] 🖥️ CUA 数据采集                [5/5] ✅ │  ← Node 分隔
├─────────────────────────────────────────────────────┤
│ [CardBlock]   🖱️ 第 1 步: 点击搜索框          ✅   │
├─────────────────────────────────────────────────────┤
│ [CardBlock]   ⌨️ 第 2 步: 输入坐标            ✅   │
├─────────────────────────────────────────────────────┤
│ ... 更多 CUA 步骤                                   │
├─────────────────────────────────────────────────────┤
│ [TextBlock] 数据采集完成，获取到 3 条线路信息。      │  ← 穿插文本
├═════════════════════════════════════════════════════┤
│ [CardBlock] 📚 RAG 报告生成                [2/2] ✅ │  ← Node 分隔
├─────────────────────────────────────────────────────┤
│ [CardBlock]   🔍 知识库检索                    ✅   │
├─────────────────────────────────────────────────────┤
│ [TextBlock]                                         │
│   ## 线路分析报告                                   │  ← 报告内容
│   ### 1. 线路概况                                   │
│   本次采集获取了 3 条候选线路...                     │
│   ### 2. 比选分析                                   │
│   | 线路 | 长度 | 地形 | 评分 |                    │
│   ...                                               │
├─────────────────────────────────────────────────────┤
│ [TextBlock] ✅ 工作流完成！                          │
└─────────────────────────────────────────────────────┘
```

---

## 5. 前端处理逻辑

### 5.1 核心原则：每个事件自描述

**新方案的最大优势：前端不需要维护"当前上下文"来猜测事件该写到哪里。**

| 事件类型         | 处理方式                                   |
| ---------------- | ------------------------------------------ |
| `text`           | 追加到 TextBlock                           |
| `tool_start`     | 创建 Tool 卡片                             |
| `tool_delta`     | 按 `toolId` 追加到对应 Tool 的 `reasoning` |
| `tool_end`       | 按 `toolId` 更新对应 Tool 的最终状态       |
| `cua_start`      | 创建 CUA 卡片                              |
| `cua_request`    | 按 `cuaId` 执行客户端信息采集，回调后端     |
| `cua_delta`      | 按 `cuaId` 追加到对应 CUA 的 `reasoning`   |
| `cua_update`     | 按 `cuaId` 更新对应 CUA 的 `content`       |
| `cua_end`        | 按 `cuaId` 更新对应 CUA 的最终状态         |
| `node_start`     | 创建 Node 卡片                             |
| `node_update`    | 按 `nodeId` 更新 Node 的 `progress`        |
| `node_end`       | 按 `nodeId` 更新 Node 的最终状态           |
| `error`          | 显示错误信息                               |
| `client_request` | 执行客户端动作（截图等），回调后端         |

### 5.2 事件处理核心代码

```typescript
function handleEvent(event: StreamEvent, message: Message) {
  switch (event.type) {
    // ========== 通用事件 ==========
    case 'text':
      appendToTextBlock(message, event.delta);
      break;

    case 'error':
      appendToTextBlock(message, `\n\n❌ 错误: ${event.message}`);
      break;

    case 'client_request':
      handleClientRequest(event);
      break;

    // ========== Tool 事件 ==========
    case 'tool_start':
      handleToolStart(event, message);
      break;

    case 'tool_delta':
      // 直接按 toolId 找到卡片，追加 reasoning
      const tool = findCardById(message, event.toolId);
      if (tool) {
        tool.reasoning = (tool.reasoning || '') + event.reasoning;
      }
      break;

    case 'tool_end':
      handleToolEnd(event, message);
      break;

    // ========== CUA 事件 ==========
    case 'cua_start':
      handleCuaStart(event, message);
      break;

    case 'cua_request':
      // 执行客户端信息采集请求
      handleCuaRequest(event, message);
      break;

    case 'cua_delta':
      // 直接按 cuaId 找到卡片，追加 reasoning（Planner 思考过程）
      const cua = findCardById(message, event.cuaId);
      if (cua) {
        cua.reasoning = (cua.reasoning || '') + event.reasoning;
      }
      break;

    case 'cua_update':
      // 直接按 cuaId 找到卡片，更新 content（Actor 动作信息）
      const cuaUpdate = findCardById(message, event.cuaId);
      if (cuaUpdate) {
        cuaUpdate.content = event.content;
      }
      break;

    case 'cua_end':
      handleCuaEnd(event, message);
      break;

    // ========== Node 事件 ==========
    case 'node_start':
      handleNodeStart(event, message);
      break;

    case 'node_update':
      const node = findCardById(message, event.nodeId);
      if (node) {
        node.progress = event.progress;
      }
      break;

    case 'node_end':
      handleNodeEnd(event, message);
      break;
  }
}

// ==================== 辅助函数 ====================

function appendToTextBlock(message: Message, content: string) {
  const blocks = message.blocks;
  const lastBlock = blocks[blocks.length - 1];
  
  if (lastBlock?.type === 'text') {
    lastBlock.content += content;
  } else {
    blocks.push({ type: 'text', content });
  }
}

function handleToolStart(event: ToolStartEvent, message: Message) {
  const card: Card = {
    id: event.toolId,
    type: 'tool',
    status: 'running',
    title: event.title,
    toolName: event.toolName,
    input: event.input,
    nodeId: event.nodeId,
    startedAt: Date.now()
  };
  message.blocks.push({ type: 'card', card });
}

function handleToolEnd(event: ToolEndEvent, message: Message) {
  const card = findCardById(message, event.toolId);
  if (card) {
    card.status = event.status;
    card.output = event.output;
    card.duration = event.duration;
    card.completedAt = Date.now();
  }
}

function handleCuaStart(event: CuaStartEvent, message: Message) {
  const card: Card = {
    id: event.cuaId,
    type: 'cua',
    status: 'running',
    step: event.step,
    title: event.title,
    screenshotIndex: event.screenshotIndex,
    nodeId: event.nodeId,
    startedAt: Date.now()
  };
  message.blocks.push({ type: 'card', card });
}

function handleCuaEnd(event: CuaEndEvent, message: Message) {
  const card = findCardById(message, event.cuaId);
  if (card) {
    card.status = event.status;
    if (event.title) card.title = event.title;
    if (event.action) card.action = event.action;
    card.completedAt = Date.now();
  }
}

function handleNodeStart(event: NodeStartEvent, message: Message) {
  const card: Card = {
    id: event.nodeId,
    type: 'node',
    status: 'running',
    title: event.title,
    nodeType: event.nodeType,
    progress: event.progress,
    startedAt: Date.now()
  };
  message.blocks.push({ type: 'card', card });
}

function handleNodeEnd(event: NodeEndEvent, message: Message) {
  const card = findCardById(message, event.nodeId);
  if (card) {
    card.status = event.status;
    if (event.progress) card.progress = event.progress;
    card.completedAt = Date.now();
  }
}

function findCardById(message: Message, id: string): Card | null {
  for (const block of message.blocks) {
    if (block.type === 'card' && block.card.id === id) {
      return block.card;
    }
  }
  return null;
}

async function handleClientRequest(event: ClientRequestEvent) {
  // 执行客户端动作（如截图）
  const result = await executeClientAction(event.action, event.params);
  // 回调后端
  await fetch(`/workflow/callback/${event.requestId}`, {
    method: 'POST',
    body: JSON.stringify({ status: 'success', result })
  });
}

async function handleCuaRequest(event: CuaRequestEvent, message: Message) {
  // 根据请求类型执行相应的客户端信息采集
  try {
    let result: any;
    
    switch (event.requestType) {
      case 'excel_snapshot':
      case 'word_snapshot':
      case 'ppt_snapshot':
        result = await collectOfficeSnapshot(event.params);
        break;
        
      case 'web_snapshot': 
        result = await collectWebSnapshot(event.params);
        break;
        
      case 'software_state':
        result = await collectSoftwareState(event.params);
        break;
        
      case 'file_content':
        result = await collectFileContent(event.params);
        break;
        
      case 'system_info':
        result = await collectSystemInfo(event.params);
        break;
        
      default:
        // 通用处理：直接传递 requestType 和 params 给 Local Engine
        result = await collectGenericData(event.requestType, event.params);
        break;
    }
    
    // 回调后端，传递采集到的数据
    await fetch(`/workflow/callback/${event.requestId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ 
        status: 'success', 
        requestType: event.requestType,
        cuaId: event.cuaId,
        result 
      })
    });
    
  } catch (error) {
    // 采集失败，回调错误信息
    await fetch(`/workflow/callback/${event.requestId}`, {
      method: 'POST', 
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        status: 'error',
        requestType: event.requestType, 
        cuaId: event.cuaId,
        error: error.message
      })
    });
  }
}

// ========== 客户端信息采集函数 ==========

async function collectOfficeSnapshot(params: Record<string, any>) {
  // 调用本地引擎获取Office文件快照
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: 'office', params })
  });
  return response.json();
}

async function collectWebSnapshot(params: Record<string, any>) {
  // 调用本地引擎获取Web页面快照
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: 'web', params })
  });
  return response.json();
}

async function collectSoftwareState(params: Record<string, any>) {
  // 调用本地引擎获取软件状态
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: 'software', params })
  });
  return response.json();
}

async function collectFileContent(params: Record<string, any>) {
  // 调用本地引擎读取文件内容
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: 'file', params })
  });
  return response.json();
}

async function collectSystemInfo(params: Record<string, any>) {
  // 调用本地引擎获取系统信息
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: 'system', params })
  });
  return response.json();
}

async function collectGenericData(requestType: string, params: Record<string, any>) {
  // 通用数据采集函数 - 支持任意扩展类型
  const response = await fetch('/local-engine/data/collect', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ type: requestType, params })
  });
  return response.json();
}
```

### 5.3 处理流程图示

```
事件流（新格式）:
  text("让我分析...")
  text("首先...")
  tool_start(toolId="t1", ...)
  tool_delta(toolId="t1", reasoning="正在思考...")   ← 按 toolId 直接追加
  tool_delta(toolId="t1", reasoning="分析结果...")   ← 按 toolId 直接追加
  tool_end(toolId="t1", status="completed", ...)
  text("分析完成！")       ← 创建新 TextBlock
  text("接下来...")        ← 追加到同一个 TextBlock
  tool_start(toolId="t2", ...)
  ...

blocks 变化:
  1. [TextBlock: "让我分析...首先..."]
  2. [TextBlock], [CardBlock: t1 (reasoning: "")]
  3. [TextBlock], [CardBlock: t1 (reasoning: "正在思考...分析结果...")]
  4. [TextBlock], [CardBlock: t1 ✅], [TextBlock: "分析完成！接下来..."]
  5. [TextBlock], [CardBlock: t1 ✅], [TextBlock], [CardBlock: t2]
```

### 5.4 新旧方案对比

| 方面       | 旧方案（token + context）              | 新方案（自带 id）                                 |
| ---------- | -------------------------------------- | ------------------------------------------------- |
| token 路由 | 前端维护 `currentRunningToolId` 等状态 | 没有 token，改用 `tool_delta`/`cua_delta` 自带 id |
| 并行支持   | 不支持（单一上下文）                   | 天然支持（每个事件自描述）                        |
| 前端复杂度 | 高（需要路由逻辑）                     | 低（直接按 id 查找）                              |
| 后端复杂度 | 低（只发 token）                       | 稍高（需要带 id）                                 |
| 调试难度   | 高（需要理解上下文状态）               | 低（每个事件独立可读）                            |

---

## 6. UI 渲染建议

### 6.1 Workflow 模式 UI 示例

```
═══════════════════════════════════════════════════════════════
📚 RAG 知识检索                                    [3/3] ✅
═══════════════════════════════════════════════════════════════

  ┌─────────────────────────────────────────────────────────┐
  │ 🔧 生成检索查询                                    ✅  │
  │    输出: 生成 2 个查询                                  │
  └─────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────┐
  │ 🔍 知识库检索                                      ✅  │
  │    输出: 找到 5 个相关文档片段                          │
  └─────────────────────────────────────────────────────────┘

## 渠道比选报告

### 1. 项目概述
本项目位于四川省成都市...

═══════════════════════════════════════════════════════════════
📄 导出 Word 文档                                  [2/2] ✅
═══════════════════════════════════════════════════════════════

  ┌─────────────────────────────────────────────────────────┐
  │ 📝 生成 Word 文档                                  ✅  │
  │    输出: 渠道比选报告_20241216.docx                     │
  └─────────────────────────────────────────────────────────┘

📄 [下载报告](https://...)

---

✅ 工作流执行完成！
```

### 6.2 渲染组件结构

```tsx
/**
 * 消息渲染器
 * 按 blocks 顺序渲染，保持 TextBlock 和 CardBlock 的交替顺序
 */
function MessageRenderer({ message }: { message: Message }) {
  const screenshots = message.screenshots || [];
  
  return (
    <div className="message">
      {message.blocks.map((block, index) => {
        if (block.type === 'text') {
          return <TextBlockRenderer key={index} content={block.content} />;
        } else {
          return (
            <CardBlockRenderer 
              key={block.card.id} 
              card={block.card} 
              screenshots={screenshots}
            />
          );
        }
      })}
    </div>
  );
}

/**
 * 文本块渲染
 */
function TextBlockRenderer({ content }: { content: string }) {
  if (!content.trim()) return null;
  
  return (
    <div className="text-block">
      <Markdown>{content}</Markdown>
    </div>
  );
}

/**
 * 卡片块渲染
 */
function CardBlockRenderer({ card, screenshots }: { card: Card, screenshots: string[] }) {
  // Node 卡片：渲染为分隔标题
  if (card.type === 'node') {
    return <NodeHeader card={card} />;
  }
  
  // Tool/CUA 卡片：渲染为普通卡片
  // 如果有 nodeId，可以稍微缩进表示层级
  const isInNode = card.nodeId != null;
  
  return (
    <div className={isInNode ? 'ml-4' : ''}>
      {card.type === 'tool' && <ToolCard card={card} />}
      {card.type === 'cua' && (
        <CUACard 
          card={card} 
          screenshot={screenshots[card.screenshotIndex!]} 
        />
      )}
    </div>
  );
}

/**
 * Node 标题栏
 */
function NodeHeader({ card }: { card: Card }) {
  return (
    <div className="node-header border-t border-b py-2 my-4 bg-gray-50">
      <div className="flex items-center gap-2">
        <NodeIcon type={card.nodeType} />
        <span className="font-bold">{card.title}</span>
        {card.progress && (
          <span className="text-sm text-gray-500">
            [{card.progress.current}/{card.progress.total}]
          </span>
        )}
        <StatusIcon status={card.status} />
      </div>
      {card.progress?.message && (
        <div className="text-sm text-gray-600 mt-1">{card.progress.message}</div>
      )}
    </div>
  );
}

/**
 * Tool 卡片
 */
function ToolCard({ card }: { card: Card }) {
  const [expanded, setExpanded] = useState(false);
  
  return (
    <div className="tool-card border rounded-lg p-3 my-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ToolIcon name={card.toolName} />
          <span className="font-medium">{card.title}</span>
        </div>
        <div className="flex items-center gap-2">
          {card.duration && <span className="text-xs text-gray-400">{card.duration}s</span>}
          <StatusIcon status={card.status} />
          {(card.reasoning || card.output) && (
            <button onClick={() => setExpanded(!expanded)}>
              {expanded ? '收起' : '展开'}
            </button>
          )}
        </div>
      </div>
      
      {expanded && (
        <div className="mt-2 pt-2 border-t">
          {card.reasoning && (
            <div className="text-sm text-gray-600 mb-2">
              <div className="text-xs text-gray-400 mb-1">思考过程:</div>
              <Markdown>{card.reasoning}</Markdown>
            </div>
          )}
          {card.output && (
            <div className="text-sm">
              <div className="text-xs text-gray-400 mb-1">输出:</div>
              <code>{card.output}</code>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * CUA 卡片
 */
function CUACard({ card, screenshot }: { card: Card, screenshot?: string }) {
  const [expanded, setExpanded] = useState(false);
  
  return (
    <div className="cua-card border rounded-lg p-3 my-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500">步骤 {card.step}</span>
          <span className="font-medium">{card.title}</span>
        </div>
        <div className="flex items-center gap-2">
          <StatusIcon status={card.status} />
          <button onClick={() => setExpanded(!expanded)}>
            {expanded ? '收起' : '展开'}
          </button>
        </div>
      </div>
      
      {expanded && (
        <div className="mt-2 pt-2 border-t">
          {screenshot && (
            <img src={`data:image/png;base64,${screenshot}`} className="w-full rounded" />
          )}
          {card.reasoning && (
            <div className="text-sm text-gray-600 mt-2">
              <div className="text-xs text-gray-400 mb-1">Planner 思考过程:</div>
              <Markdown>{card.reasoning}</Markdown>
            </div>
          )}
          {card.content && (
            <div className="text-sm text-gray-600 mt-2">
              <div className="text-xs text-gray-400 mb-1">Actor 动作信息:</div>
              <code>{JSON.stringify(card.content, null, 2)}</code>
            </div>
          )}
          {card.action && (
            <div className="text-xs text-gray-400 mt-1">
              最终动作: {card.action.type} 
              {card.action.x && ` @ (${card.action.x}, ${card.action.y})`}
              {card.action.text && ` "${card.action.text}"`}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
```

---

## 附录：新旧事件类型映射

| 旧事件类型                 | 新事件类型                     | 说明                                              |
| -------------------------- | ------------------------------ | ------------------------------------------------- |
| `token`                    | `text`                         | 追加到 TextBlock                                  |
| `token`（Tool running 时） | `tool_delta`                   | 追加到 Tool 的 reasoning（自带 toolId）           |
| `token`（CUA running 时）  | `cua_delta`                    | 追加到 CUA 的 content（自带 cuaId）               |
| `tool_call_start`          | `tool_start`                   | 创建 Tool（自带完整信息）                         |
| `tool_update`              | `tool_delta`                   | 流式追加 reasoning                                |
| `tool_call_complete`       | `tool_end`                     | 结束 Tool（自带 toolId + status/output/duration） |
| `cua_step_start`           | `client_request` + `cua_start` | 截图由客户端采集并回调                            |
| `cua_update`               | `cua_delta`                    | 流式追加 content                                  |
| `cua_step_action`          | `cua_end`                      | 结束 CUA（自带 cuaId + action）                   |
| `workflow_start`           | `node_start`                   | 工作流章节                                        |
| `step_start`               | `node_start`                   | Node 开始                                         |
| `step_complete`            | `node_end`                     | Node 结束                                         |
| `status`                   | `node_update`                  | 更新 progress                                     |
| `error`                    | `error`                        | 不变                                              |

---

## 附录：后端 yield 示例（Python）

```python
# ========== 通用事件 ==========

# 文本
yield {"type": "text", "delta": "让我来分析..."}

# 错误
yield {"type": "error", "message": "连接超时", "code": "TIMEOUT"}

# 请求客户端动作
yield {"type": "client_request", "requestId": "req_1", "action": "screenshot"}

# ========== Tool 事件 ==========

# 开始
yield {"type": "tool_start", "toolId": "t1", "title": "分析图纸", "toolName": "analyze"}

# 流式 reasoning
yield {"type": "tool_delta", "toolId": "t1", "reasoning": "正在分析..."}

# 结束
yield {"type": "tool_end", "toolId": "t1", "status": "completed", "output": "分析完成", "duration": 1.2}

# ========== CUA 事件 ==========

# 开始
yield {"type": "cua_start", "cuaId": "c1", "step": 1, "title": "第 1 步", "screenshotIndex": 0}

# 流式 reasoning（Planner 思考过程）
yield {"type": "cua_delta", "cuaId": "c1", "reasoning": "我看到了搜索框...", "kind": "planner"}

# ========== CUA 请求客户端信息（新增） ==========

# Excel 数据快照请求
yield {
    "type": "cua_request",
    "cuaId": "c1",
    "requestId": "req_excel_data",
    "requestType": "excel_snapshot",
    "params": {
        "file_path": "C:\\Reports\\data.xlsx",  # 支持绝对路径或 "ACTIVE_WORKBOOK"
        "snapshot_type": "full",                # "full" 表示完整快照
        "specific_sheet": "Sheet1",             # 目标工作表名称
        "include_formulas": True,               # 包含公式
        "include_formats": False,               # 包含格式信息
        "max_rows": 1000,                       # 最大读取行数
        "table_range": None                     # 可选：指定范围如 "A1:F360"
    },
    "timeout": 60
}

# Web 页面快照请求  
yield {
    "type": "cua_request",
    "cuaId": "c2",
    "requestId": "req_web_page", 
    "requestType": "web_snapshot",
    "params": {
        "url": "https://example.com/dashboard",
        "capture_type": "full",
        "viewport_width": 1920,
        "viewport_height": 1080,
        "wait_for": "#data-table",
        "include_resources": True
    },
    "timeout": 30
}

# 软件状态请求
yield {
    "type": "cua_request", 
    "cuaId": "c3",
    "requestId": "req_software_state",
    "requestType": "software_state",
    "params": {
        "process_name": "AutoCAD",
        "state_type": "window_info", 
        "window_title": "*AutoCAD*",
        "include_child_windows": True
    },
    "timeout": 15
}

# 文件内容请求
yield {
    "type": "cua_request",
    "cuaId": "c4", 
    "requestId": "req_config_files",
    "requestType": "file_content",
    "params": {
        "file_paths": [
            "C:\\Config\\app.ini",
            "C:\\Config\\database.xml" 
        ],
        "encoding": "utf-8",
        "max_size": 10,
        "include_metadata": True
    }
}

# 系统信息请求
yield {
    "type": "cua_request",
    "cuaId": "c5",
    "requestId": "req_system_info", 
    "requestType": "system_info",
    "params": {
        "info_type": "software",
        "detailed": True,
        "include_installed_software": True,
        "include_running_processes": True
    }
}

# 自定义扩展请求
yield {
    "type": "cua_request",
    "cuaId": "c6",
    "requestId": "req_custom_data",
    "requestType": "cad_analysis",
    "params": {
        "handler_name": "cad_drawing_analyzer", 
        "drawing_path": "C:\\Drawings\\project.dwg",
        "analysis_type": "layer_structure",
        "export_format": "json"
    },
    "timeout": 120
}

# 更新 content（Actor 动作信息）
yield {"type": "cua_update", "cuaId": "c1", "content": {"type": "click", "x": 100, "y": 200}, "kind": "actor"}

# 结束
yield {"type": "cua_end", "cuaId": "c1", "status": "completed", "title": "点击搜索框", "action": {"type": "click", "x": 100, "y": 200}}

# ========== Node 事件 ==========

# 开始
yield {"type": "node_start", "nodeId": "n1", "title": "RAG 检索", "nodeType": "rag", "progress": {"current": 0, "total": 3}}

# 更新进度
yield {"type": "node_update", "nodeId": "n1", "progress": {"current": 1, "total": 3, "message": "查询生成完成"}}

# 结束
yield {"type": "node_end", "nodeId": "n1", "status": "completed", "progress": {"current": 3, "total": 3}}
```

---

## CUA Request 事件设计总结

### 优化后的设计优势

1. **接口统一**：所有客户端数据请求都使用相同的 `CuaRequestEvent` 结构
2. **参数简化**：`params` 采用通用字典，避免复杂的嵌套类型定义
3. **易于扩展**：新增 `requestType` 不需要修改前端代码和接口定义
4. **职责分离**：
   - **前端**：只负责透传事件，不需要了解具体参数结构
   - **Local Engine**：根据 `requestType` 自主解析 `params`
   - **后端**：通过 `requestId` 匹配回调数据

### 使用流程

```
AI_Run 后端          前端              Local Engine
    │                 │                      │
    │── cua_request──▶│                      │
    │   (requestType, │ ── 数据采集请求 ────▶ │
    │    params)      │   (type, params)     │
    │                 │                      │
    │                 │ ◀── 返回数据 ──────── │
    │◀─ 回调数据 ─────│                      │
    │  (requestId)    │                      │
```

### 常用 requestType 示例

- **Office 文档**：`excel_snapshot`, `word_snapshot`, `ppt_snapshot`
- **Web 内容**：`web_snapshot`, `dom_capture`
- **软件状态**：`software_state`, `window_info`
- **文件操作**：`file_content`, `file_metadata`
- **系统信息**：`system_info`, `hardware_info`
- **自定义**：`cad_analysis`, `database_query` 等

### Local Engine 实现建议

```typescript
// Local Engine 统一处理入口
app.post('/data/collect', async (req, res) => {
  const { type, params } = req.body;
  
  try {
    let result;
    switch (type) {
      case 'excel_snapshot':
        result = await handleExcelSnapshot(params);
        break;
      case 'web_snapshot':
        result = await handleWebSnapshot(params);
        break;
      default:
        // 通过插件系统处理自定义类型
        result = await pluginManager.handle(type, params);
    }
    
    res.json({ status: 'success', result });
  } catch (error) {
    res.json({ status: 'error', error: error.message });
  }
});
```

这种设计确保了系统的可扩展性和维护性，同时降低了各组件之间的耦合度。