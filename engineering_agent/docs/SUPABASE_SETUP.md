# Supabase 设置指南

本文档指导你完成 Supabase 的完整设置，包括数据库迁移和 Storage 配置。

## 📋 目录

1. [数据库迁移](#1-数据库迁移)
2. [Storage 设置](#2-storage-设置)
3. [验证设置](#3-验证设置)
4. [常见问题](#4-常见问题)

---

## 1. 数据库迁移

### 步骤 1.1: 打开 SQL Editor

1. 登录 [Supabase Dashboard](https://supabase.com/dashboard)
2. 选择你的项目
3. 左侧菜单点击 **SQL Editor**

### 步骤 1.2: 执行迁移脚本

1. 点击 **New query**
2. 复制 `docs/migrations/001_v2_schema.sql` 的全部内容
3. 粘贴到编辑器中
4. 点击 **Run** 执行

### 步骤 1.3: 验证表创建成功

执行以下 SQL：

```sql
-- 检查新表
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name IN ('run_nodes', 'node_actions');
```

应该返回 2 行：`run_nodes` 和 `node_actions`。

---

## 2. Storage 设置

### 步骤 2.1: 创建 Bucket

1. 左侧菜单点击 **Storage**
2. 点击 **New bucket**
3. 填写：
   - **Name**: `useit-chat`
   - **Public bucket**: ❌ **不勾选**（私有 bucket）
4. 点击 **Create bucket**

### 步骤 2.2: 配置 Storage RLS 策略

1. 点击刚创建的 `useit-chat` bucket
2. 点击 **Policies** 标签
3. 点击 **New policy**

#### 策略 1: 允许用户上传自己的文件

```
Policy name: Users can upload own files
Allowed operation: INSERT
Target roles: authenticated
Policy definition (USING expression):
```

```sql
(bucket_id = 'useit-chat' AND (storage.foldername(name))[1] = auth.uid()::text)
```

#### 策略 2: 允许用户查看自己的文件

```
Policy name: Users can view own files
Allowed operation: SELECT
Target roles: authenticated
Policy definition (USING expression):
```

```sql
(bucket_id = 'useit-chat' AND (storage.foldername(name))[1] = auth.uid()::text)
```

#### 策略 3: 允许用户删除自己的文件

```
Policy name: Users can delete own files
Allowed operation: DELETE
Target roles: authenticated
Policy definition (USING expression):
```

```sql
(bucket_id = 'useit-chat' AND (storage.foldername(name))[1] = auth.uid()::text)
```

### 步骤 2.3: 使用 SQL 创建策略（可选）

如果你更喜欢用 SQL，可以在 SQL Editor 中执行：

```sql
-- 删除已存在的策略
DROP POLICY IF EXISTS "Users can upload own files" ON storage.objects;
DROP POLICY IF EXISTS "Users can view own files" ON storage.objects;
DROP POLICY IF EXISTS "Users can delete own files" ON storage.objects;

-- 创建新策略
CREATE POLICY "Users can upload own files" ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'useit-chat' 
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "Users can view own files" ON storage.objects
  FOR SELECT TO authenticated
  USING (
    bucket_id = 'useit-chat' 
    AND (storage.foldername(name))[1] = auth.uid()::text
  );

CREATE POLICY "Users can delete own files" ON storage.objects
  FOR DELETE TO authenticated
  USING (
    bucket_id = 'useit-chat' 
    AND (storage.foldername(name))[1] = auth.uid()::text
  );
```

---

## 3. 验证设置

### 3.1 验证数据库表

在 SQL Editor 中执行：

```sql
-- 检查 run_nodes 表结构
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'run_nodes'
ORDER BY ordinal_position;

-- 检查 node_actions 表结构
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'node_actions'
ORDER BY ordinal_position;
```

### 3.2 验证 RLS 策略

```sql
-- 检查 run_nodes 策略
SELECT policyname, cmd, qual
FROM pg_policies
WHERE tablename = 'run_nodes';

-- 检查 node_actions 策略
SELECT policyname, cmd, qual
FROM pg_policies
WHERE tablename = 'node_actions';
```

应该各有 4 条策略（SELECT, INSERT, UPDATE, DELETE）。

### 3.3 验证 Storage 策略

1. 进入 **Storage** → `useit-chat` bucket
2. 点击 **Policies** 标签
3. 确认有 3 条策略

---

## 4. 常见问题

### Q1: 执行 SQL 报错 "relation already exists"

**原因**: 表已存在。

**解决**: 这是正常的，SQL 使用了 `IF NOT EXISTS`，会自动跳过。

### Q2: RLS 策略不生效

**检查**:
1. 确认表已启用 RLS：
   ```sql
   SELECT relname, relrowsecurity 
   FROM pg_class 
   WHERE relname IN ('run_nodes', 'node_actions');
   ```
   `relrowsecurity` 应该为 `true`。

2. 确认用户已登录（有 `auth.uid()`）。

### Q3: Storage 上传失败 "new row violates row-level security policy"

**原因**: 文件路径不符合策略要求。

**解决**: 确保上传路径以 `{userId}/` 开头，例如：
```
{userId}/{runNodeId}/{stepIndex}.jpg
```

### Q4: 截图 URL 过期

**原因**: Signed URL 有效期为 24 小时。

**解决**: 前端加载历史消息时会自动刷新过期的 URL（参见 `messageLoader.ts`）。

### Q5: 如何查看数据

```sql
-- 查看最近的 workflow runs
SELECT id, status, created_at 
FROM workflow_runs 
ORDER BY created_at DESC 
LIMIT 10;

-- 查看某个 run 的 nodes
SELECT id, node_id, node_type, status, step_index
FROM run_nodes
WHERE run_id = 'YOUR_RUN_ID'
ORDER BY step_index;

-- 查看某个 node 的 actions
SELECT id, action_type, step_index, status, tool_name
FROM node_actions
WHERE node_id = 'YOUR_NODE_UUID'
ORDER BY step_index;
```

---

## 5. 环境变量

确保 `frontend/.env` 中配置了：

```bash
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key

# Storage 配置
VITE_SUPABASE_SCREENSHOTS_BUCKET=useit-chat
VITE_SCREENSHOT_QUALITY=0.8
VITE_SCREENSHOT_MAX_WIDTH=1920
VITE_SCREENSHOT_MAX_HEIGHT=1080
```

---

## 6. 数据结构概览

```
workflow_runs
    │
    └── run_nodes (1:N)
            │   - node_id: "cua_node_1"
            │   - node_type: "computer-use"
            │   - reasoning: "分析任务后决定..."
            │   - output: "成功完成 5 个操作"
            │
            └── node_actions (1:N)
                    - action_type: "cua_step" | "tool_call"
                    - screenshot_url: "https://..."
                    - tool_name: "modify_design"
                    - input: { ... }
                    - output: { ... }
```

---

## 7. 下一步

设置完成后，你可以：

1. **测试前端**: 运行 workflow，检查数据是否正确写入
2. **查看数据**: 使用 Supabase Table Editor 查看 `run_nodes` 和 `node_actions`
3. **测试历史加载**: 刷新页面，检查历史消息是否正确恢复

