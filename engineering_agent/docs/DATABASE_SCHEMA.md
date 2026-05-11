# AutoCAD Agent 数据库设计文档 (V2.0)

本文档详细描述了 AutoCAD Agent 系统的数据库架构设计。系统基于 PostgreSQL (Supabase) 构建，采用 **三层执行数据模型** 实现完整的任务追踪和断点恢复。

## 1. 核心设计理念

*   **Project Context (工程上下文)**: 所有资源归属于特定 Project，实现业务隔离。
*   **三层执行模型**: `workflow_runs` → `run_nodes` → `node_actions`，支持细粒度追踪和断点恢复。
*   **Everything is a Message**: Chat 界面通过 `Message` 驱动渲染，assistant 消息关联 `workflow_run_id` 获取执行详情。
*   **增量持久化**: 每个 Action 完成后立即存储，任务中断不丢失进度。
*   **Access Control**: 严格的 RLS 策略，用户只能访问自己的资源。

---

## 2. 实体关系图 (ERD)

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                  数据层级关系                                         │
├─────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                     │
│  profiles ◄─────┐                                                                   │
│     │           │                                                                   │
│     │ owner_id  │ owner_id                                                          │
│     ▼           │                                                                   │
│  projects ──────┼──────────────────────────────────────────────────────────────┐    │
│     │           │                                                              │    │
│     │           │                                                              │    │
│     ▼           │                                                              ▼    │
│  chats          │                                                         workflows │
│     │           │                                                              │    │
│     │           │                                                              │    │
│     ▼           │                                                              │    │
│  messages ◄─────┼──────────────────────────────────────────────────────────────┘    │
│     │           │                                    workflow_id                    │
│     │           │                                                                   │
│     │  workflow_run_id                                                              │
│     │           │                                                                   │
│     ▼           ▼                                                                   │
│  workflow_runs ◄───────────────────────────────────────────────────────────────────┤
│     │                                                                               │
│     │ run_id                                                                        │
│     ▼                                                                               │
│  run_nodes (Node 执行记录)                                                           │
│     │                                                                               │
│     │ node_id                                                                       │
│     ▼                                                                               │
│  node_actions (CUA Step / Tool Call 等原子操作)                                      │
│                                                                                     │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. 表结构详解

### 3.1 用户与权限系统 (User & Access)

#### `profiles`
扩展 Supabase Auth 的用户资料表。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | 关联 `auth.users.id` |
| username | text | 用户显示名 |
| email | text | 用户邮箱 (Nullable) |
| avatar_url | text | 头像 URL |
| status | text | `pending_activation`, `active`, `banned` |
| subscription_tier | text | `free`, `pro`, `enterprise` |
| credits_balance | numeric | 积分余额 (默认 0) |

#### `activation_codes`
内测激活码管理。

| 字段 | 类型 | 说明 |
|------|------|------|
| code | text, PK | 激活码字符串 |
| is_used | boolean | 是否已使用 |
| used_by | uuid, FK | 使用者 ID |
| grant_credits | numeric | 激活赠送积分 |

#### `credit_transactions`
积分变动流水（审计日志）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| user_id | uuid, FK | |
| amount | numeric | 变动值 (+/-) |
| type | text | `recharge`, `usage`, `bonus` |
| description | text | 变动描述 |
| reference_id | uuid | 关联业务 ID |

---

### 3.2 全局资源 (Global Resources)

#### `workflows`
静态的工作流模版（蓝图）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| owner_id | uuid, FK | |
| name | text | 工作流名称 |
| version | text | 版本号 (e.g., "1.0.0") |
| definition | jsonb | 节点图、参数定义的完整 JSON |
| is_public | boolean | 是否为公共模版 |

#### `datasets`
独立的数据集定义。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| owner_id | uuid, FK | |
| source_type | text | `file`, `api`, `database` |
| connection_config | jsonb | 连接配置 |
| schema_info | jsonb | 数据结构元信息 |

---

### 3.3 工程上下文 (Project Context)

#### `projects`
用户工作的核心容器。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| owner_id | uuid, FK | |
| name | text | |
| workspace_path | text | 物理文件存储根路径 |

#### `instances`
项目绑定的计算资源。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| project_id | uuid, FK | |
| type | text | `local_vm`, `cloud_pc` |
| status | text | `stopped`, `running` |
| connection_info | jsonb | 连接信息 |

#### `project_datasets`
多对多关联表。

| 字段 | 类型 | 说明 |
|------|------|------|
| project_id | uuid, FK | |
| dataset_id | uuid, FK | |
| mounted_as | text | 项目中的别名 |

---

### 3.4 交互与运行数据 (Runtime & Interaction) ⭐ 核心

#### `chats`
对话会话。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| project_id | uuid, FK | |
| title | text | |
| created_at | timestamptz | |
| updated_at | timestamptz | |

#### `messages`
Chat 界面的一等公民。**简化设计：只存文本，执行详情通过 `workflow_run_id` 关联获取。**

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| chat_id | uuid, FK | |
| workflow_run_id | uuid, FK, Nullable | 关联的 workflow 执行（assistant 消息用） |
| role | text | `user`, `assistant`, `system` |
| type | text | `text`, `workflow_result`, `error` |
| content | text | 纯文本内容（用户输入 / AI 总结） |
| metadata | jsonb | 扩展数据（mode, project_id 等轻量信息） |
| created_at | timestamptz | |

**设计说明**：
- `user` 消息：存用户输入的文本
- `assistant` 消息：存 AI 总结文本 + `workflow_run_id` 指向执行详情
- 前端加载历史时，通过 `workflow_run_id` JOIN 获取 nodes 和 actions

---

#### `workflow_runs` ⭐ 第一层：Workflow 执行
一次完整的 Workflow 执行记录。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| project_id | uuid, FK | |
| chat_id | uuid, FK | 所属对话 |
| workflow_id | uuid, FK, Nullable | 使用的 workflow 模版（可为空，表示自由对话） |
| trigger_message_id | uuid, FK | 触发该运行的用户消息 ID |
| status | text | `pending`, `running`, `completed`, `failed`, `interrupted` |
| result_summary | text | 执行结果摘要（Markdown 文本） |
| error_message | text | 错误信息（失败时） |
| total_tokens | int | Token 消耗统计 |
| total_cost | numeric | 费用统计 |
| started_at | timestamptz | |
| completed_at | timestamptz | |
| created_at | timestamptz | |

---

#### `run_nodes` ⭐ 第二层：Node 执行
Workflow 中每个 Node 的执行记录。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| run_id | uuid, FK | 所属 workflow_run |
| node_id | text | Workflow 定义中的 node_id |
| node_type | text | `computer-use`, `tool`, `rag`, `export`, `llm`, `general` |
| title | text | 显示标题 |
| instruction | text | Node 的任务说明 |
| step_index | int | 执行顺序（从 1 开始） |
| status | text | `pending`, `running`, `completed`, `failed`, `skipped` |
| reasoning | text | Node 级别的 LLM 思考过程（Markdown） |
| output | text | Node 执行结果/输出（Markdown） |
| progress_current | int | 当前进度 |
| progress_total | int | 总进度（可选） |
| progress_message | text | 进度描述 |
| error_message | text | 错误信息 |
| tokens_used | int | 该 Node 消耗的 tokens |
| started_at | timestamptz | |
| completed_at | timestamptz | |
| created_at | timestamptz | |

**Node Types 说明**：
- `computer-use`: CUA 类型，包含多个屏幕操作步骤
- `tool`: 工具调用类型，包含多个 tool calls
- `rag`: 检索增强生成
- `export`: 导出操作
- `llm`: 纯 LLM 推理
- `general`: 通用处理

---

#### `node_actions` ⭐ 第三层：原子操作
Node 内部的每个原子操作（CUA Step / Tool Call）。

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid, PK | |
| node_id | uuid, FK | 所属 run_node（注意：这是 run_nodes.id，不是 node_id 字符串） |
| action_type | text | `cua_step`, `tool_call`, `llm_thought` |
| step_index | int | 操作序号（从 1 开始） |
| status | text | `pending`, `running`, `completed`, `failed` |
| title | text | 操作标题 |
| **通用字段** | | |
| reasoning | text | LLM 思考过程（Markdown） |
| content | text | 操作描述/结果摘要 |
| input | jsonb | 输入参数 |
| output | jsonb | 输出结果 |
| error_message | text | 错误信息 |
| duration_ms | int | 执行耗时（毫秒） |
| **CUA 特有字段** | | |
| screenshot_url | text | 截图 Signed URL（会过期） |
| screenshot_path | text | Storage 路径（永久，用于刷新 URL） |
| screenshot_expires_at | bigint | URL 过期时间戳 |
| action_detail | jsonb | CUA 动作详情 `{ type, x, y, text, key }` |
| **Tool 特有字段** | | |
| tool_name | text | 工具名称（如 `modify_design`, `search_web`） |
| **时间戳** | | |
| started_at | timestamptz | |
| completed_at | timestamptz | |
| created_at | timestamptz | |

**Action Types 说明**：
- `cua_step`: 屏幕操作步骤（截图 + 动作）
- `tool_call`: 工具调用（输入 + 输出）
- `llm_thought`: 纯 LLM 思考（推理过程）

---

## 4. SQL 建表语句

```sql
-- ============================================================
-- 3.4 交互与运行数据（新增/修改部分）
-- ============================================================

-- workflow_runs: 添加新字段
ALTER TABLE workflow_runs 
  ADD COLUMN IF NOT EXISTS chat_id UUID REFERENCES chats(id),
  ADD COLUMN IF NOT EXISTS result_summary TEXT,
  ADD COLUMN IF NOT EXISTS error_message TEXT;

-- messages: 添加 workflow_run_id
ALTER TABLE messages 
  ADD COLUMN IF NOT EXISTS workflow_run_id UUID REFERENCES workflow_runs(id);

-- run_nodes: Node 执行记录（替代原 run_steps）
CREATE TABLE IF NOT EXISTS run_nodes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id UUID NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
  node_id TEXT NOT NULL,
  node_type TEXT NOT NULL,
  title TEXT,
  instruction TEXT,
  step_index INT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  reasoning TEXT,
  output TEXT,
  progress_current INT,
  progress_total INT,
  progress_message TEXT,
  error_message TEXT,
  tokens_used INT,
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_run_nodes_run_id ON run_nodes(run_id);
CREATE INDEX IF NOT EXISTS idx_run_nodes_status ON run_nodes(status);

-- node_actions: 原子操作记录
CREATE TABLE IF NOT EXISTS node_actions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  node_id UUID NOT NULL REFERENCES run_nodes(id) ON DELETE CASCADE,
  action_type TEXT NOT NULL,
  step_index INT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  title TEXT,
  
  -- 通用字段
  reasoning TEXT,
  content TEXT,
  input JSONB,
  output JSONB,
  error_message TEXT,
  duration_ms INT,
  
  -- CUA 特有
  screenshot_url TEXT,
  screenshot_path TEXT,
  screenshot_expires_at BIGINT,
  action_detail JSONB,
  
  -- Tool 特有
  tool_name TEXT,
  
  -- 时间戳
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_node_actions_node_id ON node_actions(node_id);
CREATE INDEX IF NOT EXISTS idx_node_actions_action_type ON node_actions(action_type);
CREATE INDEX IF NOT EXISTS idx_node_actions_status ON node_actions(status);

-- ============================================================
-- RLS 策略
-- ============================================================

-- run_nodes RLS
ALTER TABLE run_nodes ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own run_nodes" ON run_nodes
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM workflow_runs wr
      JOIN projects p ON wr.project_id = p.id
      WHERE wr.id = run_nodes.run_id AND p.owner_id = auth.uid()
    )
  );

CREATE POLICY "Users can insert own run_nodes" ON run_nodes
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM workflow_runs wr
      JOIN projects p ON wr.project_id = p.id
      WHERE wr.id = run_nodes.run_id AND p.owner_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own run_nodes" ON run_nodes
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM workflow_runs wr
      JOIN projects p ON wr.project_id = p.id
      WHERE wr.id = run_nodes.run_id AND p.owner_id = auth.uid()
    )
  );

-- node_actions RLS
ALTER TABLE node_actions ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users can view own node_actions" ON node_actions
  FOR SELECT USING (
    EXISTS (
      SELECT 1 FROM run_nodes rn
      JOIN workflow_runs wr ON rn.run_id = wr.id
      JOIN projects p ON wr.project_id = p.id
      WHERE rn.id = node_actions.node_id AND p.owner_id = auth.uid()
    )
  );

CREATE POLICY "Users can insert own node_actions" ON node_actions
  FOR INSERT WITH CHECK (
    EXISTS (
      SELECT 1 FROM run_nodes rn
      JOIN workflow_runs wr ON rn.run_id = wr.id
      JOIN projects p ON wr.project_id = p.id
      WHERE rn.id = node_actions.node_id AND p.owner_id = auth.uid()
    )
  );

CREATE POLICY "Users can update own node_actions" ON node_actions
  FOR UPDATE USING (
    EXISTS (
      SELECT 1 FROM run_nodes rn
      JOIN workflow_runs wr ON rn.run_id = wr.id
      JOIN projects p ON wr.project_id = p.id
      WHERE rn.id = node_actions.node_id AND p.owner_id = auth.uid()
    )
  );
```

---

## 5. 数据流示例

### 5.1 完整执行流程

```
用户发送: "帮我修改 CAD 图纸中的标注"
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 1. INSERT messages (user)                                       │
│    { role: 'user', content: '帮我修改...', chat_id: xxx }       │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. INSERT workflow_runs                                         │
│    { status: 'running', trigger_message_id: user_msg_id }       │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. INSERT messages (assistant)                                  │
│    { role: 'assistant', workflow_run_id: run_id, content: '' }  │
│    （先创建空消息，后续更新 content）                              │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4. 每个 Node 开始:                                               │
│    INSERT run_nodes                                             │
│    { run_id, node_type: 'computer-use', status: 'running' }     │
│                                                                 │
│    每个 CUA Step:                                               │
│      a) 上传截图到 Supabase Storage                              │
│      b) INSERT node_actions                                     │
│         { node_id, action_type: 'cua_step', screenshot_url }    │
│      c) UPDATE node_actions (action_detail, reasoning)          │
│                                                                 │
│    Node 结束:                                                   │
│    UPDATE run_nodes { status: 'completed', output: '...' }      │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. Workflow 结束:                                               │
│    UPDATE workflow_runs { status: 'completed', result_summary } │
│    UPDATE messages { content: '任务完成，已修改...' }            │
└─────────────────────────────────────────────────────────────────┘
```

### 5.2 Tool Use 执行示例

```
Node Type: tool
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ INSERT run_nodes                                                │
│ {                                                               │
│   node_type: 'tool',                                            │
│   title: '搜索相关文档',                                         │
│   instruction: '使用 RAG 检索相关设计规范'                        │
│ }                                                               │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ INSERT node_actions (Tool Call 1)                               │
│ {                                                               │
│   action_type: 'tool_call',                                     │
│   tool_name: 'search_documents',                                │
│   input: { query: 'CAD 标注规范', limit: 5 },                   │
│   reasoning: '用户需要修改标注，先检索相关规范...',               │
│   output: { results: [...] },                                   │
│   status: 'completed'                                           │
│ }                                                               │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ INSERT node_actions (Tool Call 2)                               │
│ {                                                               │
│   action_type: 'tool_call',                                     │
│   tool_name: 'modify_design',                                   │
│   input: { file: 'drawing.dwg', changes: [...] },               │
│   reasoning: '根据规范，需要将字体改为...',                       │
│   output: { modified: true, path: '...' },                      │
│   status: 'completed'                                           │
│ }                                                               │
└─────────────────────────────────────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────────────────────────────────────┐
│ UPDATE run_nodes                                                │
│ {                                                               │
│   status: 'completed',                                          │
│   output: '成功检索到 5 条规范，已应用到图纸修改中',               │
│   reasoning: '分析用户需求后，决定先检索规范再执行修改...'         │
│ }                                                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## 6. 前端数据加载

### 6.1 加载历史消息

```typescript
async function loadChatHistory(chatId: string): Promise<Message[]> {
  // 1. 加载 messages，同时 JOIN workflow_runs
  const { data: messages } = await supabase
    .from('messages')
    .select(`
      *,
      workflow_run:workflow_runs(
        id, status, result_summary, error_message,
        run_nodes(
          id, node_id, node_type, title, instruction, step_index,
          status, reasoning, output, progress_current, progress_total,
          node_actions(
            id, action_type, step_index, status, title,
            reasoning, content, input, output, tool_name,
            screenshot_url, screenshot_path, screenshot_expires_at, action_detail
          )
        )
      )
    `)
    .eq('chat_id', chatId)
    .order('created_at', { ascending: true });

  // 2. 转换为前端 Message 格式
  return messages.map(dbMsg => convertToFrontendMessage(dbMsg));
}

function convertToFrontendMessage(dbMsg: any): Message {
  const blocks: ContentBlock[] = [];
  const screenshots: string[] = [];
  
  // 如果有关联的 workflow_run，重建 blocks
  if (dbMsg.workflow_run) {
    const run = dbMsg.workflow_run;
    
    for (const node of run.run_nodes || []) {
      // Node 卡片
      blocks.push({
        type: 'card',
        card: {
          id: node.id,
          type: 'node',
          nodeId: node.node_id,
          nodeType: node.node_type,
          title: node.title,
          instruction: node.instruction,
          status: node.status,
          reasoning: node.reasoning,
          content: node.output,
          progress: {
            current: node.progress_current,
            total: node.progress_total,
          },
        }
      });
      
      // Node 内的 Actions
      for (const action of node.node_actions || []) {
        if (action.action_type === 'cua_step') {
          // CUA Step 卡片
          blocks.push({
            type: 'card',
            card: {
              id: action.id,
              type: 'cua',
              step: action.step_index,
              status: action.status,
              title: action.title,
              reasoning: action.reasoning,
              content: action.content,
              action: action.action_detail,
              screenshotIndex: screenshots.length,
              nodeId: node.node_id,
            }
          });
          
          // 收集截图 URL
          if (action.screenshot_url) {
            // 检查是否过期，过期则刷新
            if (action.screenshot_expires_at < Date.now() / 1000) {
              action.screenshot_url = await refreshSignedUrl(action.screenshot_path);
            }
            screenshots.push(action.screenshot_url);
          }
        } else if (action.action_type === 'tool_call') {
          // Tool Call 卡片
          blocks.push({
            type: 'card',
            card: {
              id: action.id,
              type: 'tool',
              toolName: action.tool_name,
              status: action.status,
              title: action.title,
              reasoning: action.reasoning,
              input: action.input,
              output: action.output,
              duration: action.duration_ms,
              nodeId: node.node_id,
            }
          });
        }
      }
    }
  }
  
  // 添加文本块（如果有 content）
  if (dbMsg.content) {
    blocks.unshift({ type: 'text', content: dbMsg.content });
  }
  
  return {
    id: dbMsg.id,
    role: dbMsg.role,
    timestamp: new Date(dbMsg.created_at).getTime(),
    blocks,
    screenshots,
    content: dbMsg.content,
  };
}
```

### 6.2 实时更新（增量持久化）

```typescript
// 每个 CUA Step 完成时调用
async function persistCuaStep(
  runNodeId: string,
  stepIndex: number,
  screenshotBlob: Blob,
  actionDetail: any,
  reasoning: string
) {
  // 1. 上传截图
  const uploadResult = await uploadScreenshot(screenshotBlob, ...);
  
  // 2. 插入 node_action
  const { data, error } = await supabase
    .from('node_actions')
    .insert({
      node_id: runNodeId,  // 注意：这是 run_nodes.id
      action_type: 'cua_step',
      step_index: stepIndex,
      status: 'completed',
      screenshot_url: uploadResult.url,
      screenshot_path: uploadResult.path,
      screenshot_expires_at: uploadResult.expiresAt,
      action_detail: actionDetail,
      reasoning: reasoning,
      completed_at: new Date().toISOString(),
    })
    .select()
    .single();
    
  return data;
}

// 每个 Tool Call 完成时调用
async function persistToolCall(
  runNodeId: string,
  stepIndex: number,
  toolName: string,
  input: any,
  output: any,
  reasoning: string,
  durationMs: number
) {
  const { data, error } = await supabase
    .from('node_actions')
    .insert({
      node_id: runNodeId,
      action_type: 'tool_call',
      step_index: stepIndex,
      status: 'completed',
      tool_name: toolName,
      input: input,
      output: output,
      reasoning: reasoning,
      duration_ms: durationMs,
      completed_at: new Date().toISOString(),
    })
    .select()
    .single();
    
  return data;
}
```

---

## 7. 关键枚举值参考

### Workflow Run Status
| 值 | 说明 |
|---|---|
| `pending` | 等待开始 |
| `running` | 执行中 |
| `completed` | 成功完成 |
| `failed` | 执行失败 |
| `interrupted` | 中断（用户取消/网络断开） |

### Node Status
| 值 | 说明 |
|---|---|
| `pending` | 等待执行 |
| `running` | 执行中 |
| `completed` | 成功完成 |
| `failed` | 执行失败 |
| `skipped` | 跳过（条件不满足） |

### Node Types
| 值 | 说明 |
|---|---|
| `computer-use` | CUA 屏幕操作 |
| `tool` | 工具调用 |
| `rag` | 检索增强生成 |
| `export` | 导出操作 |
| `llm` | 纯 LLM 推理 |
| `general` | 通用处理 |

### Action Types
| 值 | 说明 |
|---|---|
| `cua_step` | CUA 屏幕操作步骤 |
| `tool_call` | 工具调用 |
| `llm_thought` | LLM 思考过程 |

### Message Types
| 值 | 说明 |
|---|---|
| `text` | 普通文本 |
| `workflow_result` | Workflow 执行结果 |
| `error` | 错误消息 |

---

## 8. 断点恢复

当任务中断后重新打开：

```typescript
async function checkAndResumeWorkflow(chatId: string) {
  // 1. 查找中断的 workflow_run
  const { data: run } = await supabase
    .from('workflow_runs')
    .select('*, run_nodes(*, node_actions(*))')
    .eq('chat_id', chatId)
    .eq('status', 'running')  // 或 'interrupted'
    .order('created_at', { ascending: false })
    .limit(1)
    .single();
    
  if (!run) return null;
  
  // 2. 找到最后完成的 node
  const completedNodes = run.run_nodes
    .filter(n => n.status === 'completed')
    .sort((a, b) => b.step_index - a.step_index);
    
  const lastCompletedNode = completedNodes[0];
  
  // 3. 返回恢复信息
  return {
    runId: run.id,
    resumeFromNodeIndex: lastCompletedNode ? lastCompletedNode.step_index + 1 : 1,
    completedNodes: completedNodes.map(n => n.node_id),
  };
}
```

---

## 9. 迁移指南

### 从 V1.0 迁移到 V2.0

1. **运行建表 SQL**（Section 4）
2. **迁移旧数据**（可选）：
   ```sql
   -- 将 run_steps 数据迁移到 run_nodes
   INSERT INTO run_nodes (run_id, node_id, node_type, step_index, status, ...)
   SELECT run_id, node_id, type, step_index, 'completed', ...
   FROM run_steps;
   ```
3. **更新前端代码**：使用新的 `loadChatHistory` 函数
4. **更新后端代码**：使用新的持久化函数

---

## 10. 附录：完整 ERD 图

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   profiles   │     │   projects   │     │  workflows   │
├──────────────┤     ├──────────────┤     ├──────────────┤
│ id (PK)      │◄────┤ owner_id(FK) │     │ id (PK)      │
│ username     │     │ id (PK)      │◄────┤ owner_id(FK) │
│ email        │     │ name         │     │ name         │
│ status       │     │ workspace    │     │ definition   │
└──────────────┘     └──────┬───────┘     └──────┬───────┘
                            │                    │
                            ▼                    │
                     ┌──────────────┐            │
                     │    chats     │            │
                     ├──────────────┤            │
                     │ id (PK)      │            │
                     │ project_id   │            │
                     │ title        │            │
                     └──────┬───────┘            │
                            │                    │
                            ▼                    │
                     ┌──────────────┐            │
                     │   messages   │            │
                     ├──────────────┤            │
                     │ id (PK)      │            │
                     │ chat_id (FK) │            │
                     │ workflow_run │───┐        │
                     │ role         │   │        │
                     │ content      │   │        │
                     └──────────────┘   │        │
                                        │        │
                                        ▼        ▼
                              ┌─────────────────────┐
                              │   workflow_runs     │
                              ├─────────────────────┤
                              │ id (PK)             │
                              │ project_id (FK)     │
                              │ chat_id (FK)        │
                              │ workflow_id (FK)    │
                              │ status              │
                              │ result_summary      │
                              └──────────┬──────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │     run_nodes       │
                              ├─────────────────────┤
                              │ id (PK)             │
                              │ run_id (FK)         │
                              │ node_id             │
                              │ node_type           │
                              │ status              │
                              │ reasoning           │
                              │ output              │
                              └──────────┬──────────┘
                                         │
                                         ▼
                              ┌─────────────────────┐
                              │    node_actions     │
                              ├─────────────────────┤
                              │ id (PK)             │
                              │ node_id (FK)        │
                              │ action_type         │
                              │ step_index          │
                              │ status              │
                              │ reasoning           │
                              │ screenshot_url      │
                              │ tool_name           │
                              │ input / output      │
                              └─────────────────────┘
```
