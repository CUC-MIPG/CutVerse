# AI_Run 集成方案

## 概述

本文档描述如何将 AI_Run 服务集成到 engineering_agent backend 中，支持新的 workflow 端点请求格式。

## 请求格式更新

### 新的 Workflow 执行请求格式

**端点**: `POST /workflow`  
**URL**: `http://localhost:8325/workflow`

**请求体字段**:
```typescript
{
  chat_id: string;          // Supabase Chat ID
  message: string;          // 用户输入消息
  project_id: string;       // Supabase Project ID  
  user_id: string;          // 用户 ID
  workflow_id: string;      // Workflow 模板 ID
  workflow_run_id: string;  // Workflow 执行实例 ID (原 task_id)
}
```

### 字段映射关系

| 新字段名 | 原字段名 | 说明 |
|---------|---------|------|
| `workflow_run_id` | `task_id` | 工作流执行实例的唯一标识符 |
| `chat_id` | 新增 | Supabase 聊天会话 ID |
| `project_id` | 原有 | Supabase 项目 ID |
| `user_id` | 原有 | 用户标识符 |
| `workflow_id` | 原有 | 工作流模板 ID |
| `message` | 原有 | 用户输入内容 |

## 实现方案

### 1. 更新 Pydantic 模型

修改 `WorkflowExecuteRequest` 模型：
- 添加 `workflow_run_id` 字段
- 添加 `chat_id` 字段  
- 保持 `task_id` 字段向后兼容
- 在处理逻辑中优先使用 `workflow_run_id`

### 2. 字段兼容性处理

```python
# 优先使用 workflow_run_id，fallback 到 task_id
task_id = request.workflow_run_id or request.task_id or "test_task_001"
```

### 3. 新增字段传递

确保新字段正确传递给：
- AI_Run 服务
- 日志系统
- 事件流中的元数据

### 4. 响应格式保持不变

输出的流式事件格式保持现有的 V2 格式，包括：
- `text` 事件 (初始说明、步骤分隔、完成总结)
- `client_request` 事件 (截图请求)
- `cua_start/cua_delta/cua_update/cua_end` 事件 (CUA 流程)

## 代码修改清单

### 1. `/app/api/v1/endpoints/workflow.py`
- [ ] 更新 `WorkflowExecuteRequest` 模型
- [ ] 修改 `execute_workflow` 函数的字段处理
- [ ] 添加新字段的验证和传递

### 2. `/app/services/workflow/executor.py` 
- [ ] 更新构造函数接受新字段
- [ ] 在事件中包含新的元数据字段

### 3. 日志记录
- [ ] 更新日志记录包含 `chat_id` 和 `workflow_run_id`
- [ ] 确保 AI_Run 服务接收正确的标识符

## 测试验证

### 测试用例
1. **新格式请求**: 验证包含所有新字段的请求
2. **向后兼容**: 验证仍支持旧的 `task_id` 字段
3. **字段优先级**: 验证 `workflow_run_id` 优先于 `task_id`
4. **流式响应**: 验证事件流格式正确

### 测试数据
```json
{
  "chat_id": "5354ae53-83ca-478b-b0a4-b526b14ecadc",
  "message": "测试数据",
  "project_id": "90510878-1cd5-406a-8690-c0e97e2332ba", 
  "user_id": "c178018f-6114-4a76-b040-efe0a2a1f44e",
  "workflow_id": "40037269-6ebf-4c84-b494-49740d3f7bca",
  "workflow_run_id": "274c2750-6bd9-461f-aa43-ff88f0d123b2"
}
```

## 部署注意事项

1. **向后兼容**: 确保现有客户端仍能正常工作
2. **字段验证**: 添加适当的字段验证逻辑
3. **错误处理**: 处理字段缺失或格式错误的情况
4. **监控日志**: 确保新字段出现在日志中用于调试

## 未来扩展

1. **数据库集成**: 考虑将字段持久化到数据库
2. **工作流状态跟踪**: 使用 `workflow_run_id` 跟踪执行状态
3. **聊天会话关联**: 利用 `chat_id` 建立会话上下文