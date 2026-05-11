# 简化的 AI_Run 工作流执行器

## 概述

原来的 `WorkflowExecutor` 包含了复杂的 Agent/Node 管理、工厂模式、本地循环控制等逻辑。现在已经简化为直接调用 AI_Run 服务，因为 AI_Run 已经包含了完整的工作流管理功能。

## 主要变化

### 1. 删除的功能
- 本地 Agent/Node 工厂注册
- 复杂的步骤循环执行逻辑  
- 本地 CUA Agent 创建和管理
- 多层嵌套的组件执行逻辑
- 本地截图协调（改为依赖AI_Run内置功能）

### 2. 保留的功能
- WorkflowConfig 解析（用于上下文信息）
- ProjectManager 集成
- 事件流式输出
- 错误处理和日志记录
- **完整的截图功能**（与原始executor保持一致）

### 3. 新增的功能
- 直接调用 AI_Run 服务的 `/generate_action_stream_langchain` 端点
- 自动事件格式转换（AI_Run → Engineering Agent）
- 工作流步骤信息作为上下文传递给 AI_Run

## 截图功能详细说明

简化执行器保留了完整的截图功能，支持两种截图方式：

### 1. 前端截图（推荐）
- 通过 `WorkflowInteractionManager` 协调前端截图
- 发送 `client_action_request` 事件请求截图
- 等待前端通过回调API返回截图结果
- 优点：获取真实的前端显示内容

### 2. 本地引擎截图（备选）
- 通过 `LOCAL_ENGINE_URL` 调用本地引擎截图
- 当前端截图失败时自动使用
- 配置地址：`http://localhost:8324/execute_computer_use`
- 优点：无需前端配合，后端自主截图

### 截图流程

```python
# 1. 请求前端截图
yield {
    "type": "client_action_request",
    "content": {
        "action": "screenshot", 
        "request_id": req_id
    }
}

# 2. 等待前端返回截图
result = await interaction_manager.wait_for_result(req_id, timeout=60.0)

# 3. 前端截图失败时，使用本地引擎备选
if not screenshot:
    screenshot = await self._capture_local_screenshot()

# 4. 传递给AI_Run服务
async for event in ai_run_client.stream_computer_use_action(
    instruction=user_input,
    screenshot_base64=screenshot,  # 传递截图
    additional_context=context
):
```

## 执行流程

```
用户请求 → workflow.py → 简化的 executor.py
    ↓
构造工作流上下文信息
    ↓  
调用 AIRunClient.stream_computer_use_action()
    ↓
HTTP POST http://localhost:8001/generate_action_stream_langchain
    ↓
AI_Run 内部处理（LangChain + LangGraph + Planner + Actor）
    ↓
CUAEventConverter 转换事件格式
    ↓
流式返回给前端
```

## 代码对比

### 原来 (executor_original.py)
- 800+ 行代码
- 复杂的工厂模式和注册机制
- 本地 Agent 创建和管理
- 手动的步骤循环控制
- 复杂的错误处理和重试逻辑

### 现在 (executor.py)  
- 250 行代码
- 直接调用 AI_Run 服务
- 完整的截图功能（前端 + 本地引擎双重保障）
- 简单的事件转换和透传
- AI_Run 内部处理所有复杂逻辑

## 配置示例

### 前端调用
```typescript
const body = {
  message: "使用91卫图助手获取渠道数据并生成比选报告",
  template_id: 'channel_comparison',
  plan_first: false,
  use_ai_run_cua: true,  // 启用 AI_Run（现在是默认的）
  ai_run_url: 'http://localhost:8001'
};
```

### 后端处理
```python
# workflow.py
async for event in executor.execute(
    current_workflow,
    request.message,
    project=project,
    use_ai_run_cua=True,  # 总是为 True
    ai_run_url=request.ai_run_url,
    session_id=session_id,
    user_id=user_id,
    interaction_manager=interaction_manager,
):
```

## 优势

1. **代码简化**: 从 800+ 行减少到 200 行
2. **维护性更好**: 逻辑更清晰，依赖更少
3. **性能更好**: 由 AI_Run 的优化逻辑处理
4. **功能更强**: AI_Run 内置了更先进的 planner/actor 架构
5. **统一事件格式**: 使用 AI_Run 的新 CUA 事件格式

## 向后兼容

- 保持了 `WorkflowExecutor` 类名和主要接口
- 保持了相同的事件输出格式（通过 CUAEventConverter）
- 保持了 ProjectManager 和其他现有集成

## 文件结构

```
executor_original.py  # 备份的原始复杂执行器
executor_airun.py     # 新的简化执行器源文件
executor.py           # 当前使用的简化执行器
```

## 测试

确保 AI_Run 服务运行在 `http://localhost:8001`：

```bash
cd /home/ubuntu/workspace/gxw/useit-new/AI_Run
python app_async_langchain.py
```

然后使用前端的"渠道比选助手"功能测试整个流程。