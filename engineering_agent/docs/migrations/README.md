# 数据库迁移指南

## 快速开始

### 步骤 1: 执行迁移 SQL

1. 打开 [Supabase Dashboard](https://supabase.com/dashboard)
2. 选择你的项目
3. 进入 **SQL Editor**
4. 新建一个 Query
5. 复制 `001_v2_schema.sql` 的全部内容
6. 点击 **Run** 执行

### 步骤 2: 验证表创建成功

执行以下 SQL 验证：

```sql
-- 检查新表是否存在
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name IN ('run_nodes', 'node_actions');

-- 检查 run_nodes 结构
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'run_nodes'
ORDER BY ordinal_position;

-- 检查 node_actions 结构
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'node_actions'
ORDER BY ordinal_position;
```

### 步骤 3: 验证 RLS 策略

在 Supabase Dashboard 中：
1. 进入 **Table Editor**
2. 选择 `run_nodes` 表
3. 点击右上角的 **Policies** 按钮
4. 确认有 4 条策略（SELECT, INSERT, UPDATE, DELETE）
5. 对 `node_actions` 表重复上述步骤

---

## 迁移文件说明

| 文件 | 说明 |
|------|------|
| `001_v2_schema.sql` | V2.0 三层数据模型迁移 |

---

## 新增表结构

### `run_nodes` - Node 执行记录

```
workflow_runs (1) ──► (N) run_nodes
```

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid | 主键 |
| run_id | uuid | 所属 workflow_run |
| node_id | text | Workflow 定义中的 node_id |
| node_type | text | `computer-use`, `tool`, `rag`, `export`, `llm`, `general` |
| title | text | 显示标题 |
| instruction | text | 任务说明 |
| step_index | int | 执行顺序 |
| status | text | `pending`, `running`, `completed`, `failed`, `skipped` |
| reasoning | text | LLM 思考过程 (Markdown) |
| output | text | 执行结果 (Markdown) |
| progress_current | int | 当前进度 |
| progress_total | int | 总进度 |
| progress_message | text | 进度描述 |
| error_message | text | 错误信息 |
| tokens_used | int | Token 消耗 |
| started_at | timestamptz | 开始时间 |
| completed_at | timestamptz | 完成时间 |

### `node_actions` - 原子操作记录

```
run_nodes (1) ──► (N) node_actions
```

| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid | 主键 |
| node_id | uuid | 所属 run_node（**注意是 UUID**） |
| action_type | text | `cua_step`, `tool_call`, `llm_thought` |
| step_index | int | 操作序号 |
| status | text | `pending`, `running`, `completed`, `failed` |
| title | text | 操作标题 |
| reasoning | text | LLM 思考 (Markdown) |
| content | text | 描述/结果摘要 |
| input | jsonb | 输入参数 |
| output | jsonb | 输出结果 |
| error_message | text | 错误信息 |
| duration_ms | int | 耗时 (毫秒) |
| screenshot_url | text | 截图 URL (会过期) |
| screenshot_path | text | Storage 路径 (永久) |
| screenshot_expires_at | bigint | URL 过期时间戳 |
| action_detail | jsonb | CUA 动作 `{ type, x, y, text, key }` |
| tool_name | text | 工具名称 |
| started_at | timestamptz | 开始时间 |
| completed_at | timestamptz | 完成时间 |

---

## 数据关系图

```
chats
  │
  └── messages
        │
        └── workflow_runs (via workflow_run_id)
              │
              └── run_nodes
                    │
                    └── node_actions
```

---

## 常见问题

### Q: 执行 SQL 报错 "relation already exists"

这是正常的，SQL 使用了 `IF NOT EXISTS`，会跳过已存在的表。

### Q: RLS 策略报错 "policy already exists"

SQL 中已经包含了 `DROP POLICY IF EXISTS`，正常不会出现这个问题。如果出现，手动删除策略后重新执行。

### Q: 旧的 `run_steps` 表怎么办？

可以保留用于历史数据查询，新数据会写入 `run_nodes` 和 `node_actions`。如果确定不需要，可以：

```sql
-- 备份（可选）
CREATE TABLE run_steps_backup AS SELECT * FROM run_steps;

-- 删除
DROP TABLE run_steps;
```

### Q: 如何回滚？

```sql
-- 删除新表（会级联删除数据）
DROP TABLE IF EXISTS node_actions;
DROP TABLE IF EXISTS run_nodes;

-- 删除新增字段
ALTER TABLE workflow_runs DROP COLUMN IF EXISTS error_message;
```

