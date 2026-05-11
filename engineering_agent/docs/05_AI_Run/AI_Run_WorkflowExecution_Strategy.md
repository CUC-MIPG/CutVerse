# AI_Run 工作流执行策略与自动化循环设计

## 概述

AI_Run 作为一个完整的工作流处理服务，具备处理工作流状态、输出图像当前状态、返回具体操作的功能。本文档详细说明不同节点类型的处理策略以及自动化循环机制。

## 设计原则

### 核心原则
- **单次调用，单次返回**: AI_Run 每次调用处理一个节点，返回对应结果
- **节点类型分发**: 根据节点类型采用不同的处理策略和后续流程
- **状态持久化**: AI_Run 内部维护完整的工作流状态和进度
- **自动化循环**: 根据节点处理结果决定是否需要自动继续或等待前端操作

## 节点类型处理策略

### 1. GUI Milestone 节点

**特征**: 需要与用户界面交互的操作节点

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant BE as Backend 
    participant AI as AI_Run
    participant LC as LocalEngine

    FE->>BE: 发起工作流请求
    BE->>AI: 调用 AI_Run (GUI节点)
    
    Note over AI: 内部处理流程
    AI->>AI: Planner 分析截图
    AI->>AI: Actor 生成具体操作
    
    AI->>BE: 返回具体 Action
    BE->>FE: 传递 Action (click/type/scroll)
    FE->>LC: 执行物理操作
    LC->>FE: 操作完成，新截图
    FE->>BE: 回传操作结果 + 新截图
    BE->>AI: 继续下一次调用
```

**处理逻辑**:
- ✅ **AI_Run 返回**: 具体的 Action 操作 (`click`, `type`, `scroll` 等)
- ✅ **前端职责**: 执行物理操作，控制真实设备
- ✅ **循环条件**: 等待前端操作完成后，自动触发下一次 AI_Run 调用
- ✅ **状态更新**: AI_Run 内部更新节点进度，直到 `is_node_completed = true`

**事件流示例**:
```python
# AI_Run 输出
{
    "type": "cua_end",
    "cuaId": "cua_123",
    "status": "completed", 
    "title": "第 1 步: 点击搜索框",
    "action": {
        "type": "click",
        "x": 500,
        "y": 100,
        "element_description": "搜索输入框"
    }
}

{
    "type": "node_complete",
    "content": {
        "node_id": "search_node",
        "node_type": "computer-use", 
        "action": {...},
        "is_node_completed": False,  # 节点未完成，需要继续
        "next_node_id": "search_node"  # 继续当前节点
    }
}
```

### 2. Flow Control 节点

**特征**: 逻辑判断、条件分支、循环控制等

```mermaid
sequenceDiagram
    participant BE as Backend
    participant AI as AI_Run

    BE->>AI: 调用 AI_Run (Flow Control节点)
    
    Note over AI: 内部处理流程
    AI->>AI: 分析当前状态
    AI->>AI: 执行逻辑判断
    AI->>AI: 确定下一步流程
    
    AI->>BE: 返回逻辑结果
    Note over BE: 无需前端操作
    BE->>AI: 自动继续下一次调用
```

**处理逻辑**:
- ✅ **AI_Run 返回**: 逻辑处理结果，流程控制信息
- ✅ **前端职责**: 仅显示处理进度，无需操作
- ✅ **循环条件**: 立即自动触发下一次 AI_Run 调用
- ✅ **状态更新**: 通常一次完成，`is_node_completed = true`

**事件流示例**:
```python
# AI_Run 输出
{
    "type": "flow_control_complete",
    "content": {
        "vlm_plan": {
            "condition_result": True,
            "next_branch": "success_path",
            "reasoning": "条件满足，进入成功分支"
        }
    }
}

{
    "type": "node_complete", 
    "content": {
        "node_id": "condition_check",
        "node_type": "flow-control",
        "is_node_completed": True,  # 立即完成
        "next_node_id": "next_target_node",  # 跳转到下一节点
        "is_workflow_completed": False
    }
}
```

### 3. Functional 节点

**特征**: 数据处理、API调用、文件操作等

```mermaid
sequenceDiagram
    participant BE as Backend
    participant AI as AI_Run
    participant EXT as External Service

    BE->>AI: 调用 AI_Run (Functional节点)
    AI->>EXT: 执行功能操作
    EXT->>AI: 返回操作结果
    AI->>BE: 返回功能执行结果
    BE->>AI: 自动继续下一次调用
```

**处理逻辑**:
- ✅ **AI_Run 返回**: 功能执行结果，数据处理结果
- ✅ **前端职责**: 显示执行进度和结果
- ✅ **循环条件**: 立即自动触发下一次 AI_Run 调用
- ✅ **状态更新**: 通常一次完成，`is_node_completed = true`

### 4. MCP 节点

**特征**: MCP协议调用、工具执行等

**处理逻辑**: 类似 Functional 节点，一次完成，自动继续

### 5. Tool 节点

**特征**: 工具调用、外部命令执行等

**处理逻辑**: 类似 Functional 节点，一次完成，自动继续

## 自动化循环机制

### 循环判断逻辑

```python
def should_continue_automatically(node_result):
    """判断是否需要自动继续下一次AI_Run调用"""
    node_type = node_result.get("node_type")
    is_node_completed = node_result.get("is_node_completed", False)
    next_node_id = node_result.get("next_node_id")
    
    # GUI节点：等待前端操作完成
    if node_type == "computer-use":
        if is_node_completed and next_node_id:
            return True  # 节点完成，进入下一节点
        else:
            return False  # 等待前端操作完成
    
    # 其他节点：立即继续
    elif node_type in ["flow-control", "functional", "mcp", "tool"]:
        return True  # 立即继续下一次调用
    
    return False
```

### 循环流程图

```mermaid
flowchart TD
    A[收到工作流请求] --> B[调用 AI_Run]
    B --> C{解析节点类型}
    
    C -->|GUI节点| D[返回 Action 给前端]
    C -->|其他节点| E[返回处理结果]
    
    D --> F[等待前端操作完成]
    F --> G[收到操作完成回调]
    G --> H{检查节点状态}
    
    E --> I[立即继续]
    I --> H
    
    H -->|节点未完成| B
    H -->|节点完成| J{是否还有下一节点}
    
    J -->|有下一节点| B
    J -->|工作流完成| K[返回最终结果]
```

## 实现架构

### 1. Backend Executor 设计

```python
class AIRunWorkflowExecutor:
    async def execute_workflow(self, user_input: str):
        """工作流执行主循环"""
        while not workflow_completed:
            # 1. 调用 AI_Run 处理当前节点
            ai_run_result = await self.ai_run_client.call_ai_run(
                query=user_input,
                screenshot=current_screenshot,
                # ... other params
            )
            
            # 2. 处理返回结果
            for event in ai_run_result:
                yield event  # 实时传递给前端
                
                if event["type"] == "node_complete":
                    node_result = event["content"]
                    
                    # 3. 判断是否需要自动继续
                    if self.should_continue_automatically(node_result):
                        # 立即继续下一次调用
                        continue
                    else:
                        # 等待前端操作完成
                        await self.wait_for_frontend_action()
```

### 2. AI_Run 状态管理

```python
# AI_Run 内部状态持久化
class FlowProcessor:
    def __init__(self):
        self.current_node_id = None
        self.node_states = {}
        self.workflow_progress = {}
    
    def process_single_step(self):
        """处理单个步骤，维护内部状态"""
        # 1. 获取当前活跃节点
        active_node = self.get_active_node()
        
        # 2. 根据节点类型分发处理
        if active_node.type == "computer-use":
            result = self.process_gui_node(active_node)
        elif active_node.type == "flow-control":
            result = self.process_flow_control_node(active_node)
        # ... 其他节点类型
        
        # 3. 更新内部状态
        self.update_node_state(active_node.id, result)
        
        return result
```

### 3. 前端集成策略

```typescript
// 前端处理不同节点类型的事件
class WorkflowEventHandler {
    handleAIRunEvent(event: any) {
        switch (event.type) {
            case "cua_start":
            case "cua_delta": 
            case "cua_update":
            case "cua_end":
                // GUI节点：显示CUA卡片，准备执行操作
                this.handleGUINodeEvent(event);
                break;
                
            case "flow_control_complete":
            case "functional_complete":  
            case "mcp_complete":
            case "tool_complete":
                // 其他节点：仅显示进度，无需操作
                this.handleStatusEvent(event);
                break;
                
            case "node_complete":
                // 检查是否需要执行物理操作
                if (this.needsPhysicalAction(event)) {
                    this.executeAction(event.content.action);
                }
                break;
        }
    }
}
```

## 配置与控制

### 1. 节点类型配置

```json
{
    "workflow_config": {
        "auto_continue_nodes": [
            "flow-control", 
            "functional", 
            "mcp", 
            "tool"
        ],
        "interactive_nodes": [
            "computer-use"
        ],
        "max_auto_steps": 50,
        "step_timeout": 60
    }
}
```

### 2. 循环控制参数

```python
# 循环控制配置
WORKFLOW_CONFIG = {
    "max_iterations": 100,
    "auto_continue_timeout": 30.0,
    "frontend_action_timeout": 120.0,
    "error_retry_count": 3
}
```

## 优势与特点

### 1. 智能化自动循环
- ✅ 根据节点类型自动判断是否需要人机交互
- ✅ 最大化自动化执行效率
- ✅ 精确控制交互时机

### 2. 状态一致性
- ✅ AI_Run 内部完整维护工作流状态
- ✅ 支持中断恢复和错误重试
- ✅ 清晰的状态追踪和调试

### 3. 灵活的交互模式
- ✅ GUI节点：完整的前端交互体验
- ✅ 逻辑节点：高效的自动化处理
- ✅ 混合工作流：智能切换交互模式

### 4. 可扩展性
- ✅ 易于添加新的节点类型
- ✅ 灵活的循环控制策略
- ✅ 支持复杂的工作流场景

## 错误处理与异常场景

### 1. 截图获取失败问题

**问题描述**：
当前机制存在一个关键问题：当前端截图获取失败时，会导致无限循环请求 AI_Run 端点。由于 AI_Run 端点必须需要有效的截图才能正常工作，这会导致100次重复失败的请求，造成资源浪费和系统不稳定。

**问题流程**：
```mermaid
flowchart TD
    A[开始工作流执行] --> B[获取初始截图]
    B --> C{截图获取成功?}
    C -->|失败| D[调用AI_Run端点]
    D --> E[AI_Run处理失败 - 缺少截图]
    E --> F[返回错误事件]
    F --> G{检查是否自动继续}
    G -->|是| H[iteration++]
    H --> I{达到最大迭代?}
    I -->|否| B
    I -->|是| J[退出循环]
    C -->|成功| K[正常处理]
```

### 2. 截图获取失败解决方案

#### 2.1 快速失败策略

**实现原则**：
- 截图获取失败时立即中止工作流
- 避免无效的AI_Run调用
- 提供明确的错误信息

**代码实现**：
```python
async def _get_initial_screenshot(
    self, 
    interaction_manager: Optional[WorkflowInteractionManager]
) -> Optional[str]:
    """获取初始截图 - 增强错误处理"""
    max_screenshot_attempts = 3  # 最大重试次数
    
    for attempt in range(max_screenshot_attempts):
        try:
            if interaction_manager:
                # 尝试前端截图
                screenshot_base64 = await self._request_frontend_screenshot(interaction_manager)
                if screenshot_base64:
                    return screenshot_base64
            
            # 回退到本地引擎截图
            screenshot_base64 = await self._capture_local_screenshot()
            if screenshot_base64:
                return screenshot_base64
                
            logger.warning(f"[AI_Run Executor] 截图获取失败，尝试 {attempt + 1}/{max_screenshot_attempts}")
            
        except Exception as e:
            logger.error(f"[AI_Run Executor] 截图获取异常: {e}")
        
        # 等待后重试
        await asyncio.sleep(1.0)
    
    # 所有尝试都失败
    raise ScreenshotAcquisitionError("无法获取有效截图，工作流终止")
```

#### 2.2 截图验证机制

**验证策略**：
```python
def _validate_screenshot(self, screenshot_base64: Optional[str]) -> bool:
    """验证截图有效性"""
    if not screenshot_base64:
        return False
    
    try:
        # 验证base64格式
        import base64
        screenshot_data = base64.b64decode(screenshot_base64)
        
        # 验证图片大小（最小尺寸检查）
        if len(screenshot_data) < 1024:  # 小于1KB的图片可能无效
            return False
        
        # 可选：验证图片格式
        from PIL import Image
        import io
        Image.open(io.BytesIO(screenshot_data))
        
        return True
    except Exception:
        return False
```

#### 2.3 工作流执行器增强错误处理

**主执行逻辑修改**：
```python
async def execute(self, ...):
    try:
        # 获取初始截图 - 带验证
        screenshot_base64 = await self._get_initial_screenshot_with_validation(interaction_manager)
        
        # 主循环
        while not self.workflow_completed and self.current_iteration < self.max_iterations:
            self.current_iteration += 1
            
            # 验证当前截图仍然有效
            if not self._validate_screenshot(self.current_screenshot_base64):
                # 尝试重新获取截图
                new_screenshot = await self._get_initial_screenshot_with_validation(interaction_manager)
                self.current_screenshot_base64 = new_screenshot
            
            # 调用AI_Run（现在确保有有效截图）
            # ... AI_Run 调用逻辑
            
    except ScreenshotAcquisitionError as e:
        # 截图获取失败，优雅退出
        yield {
            "type": "error",
            "content": f"截图获取失败: {str(e)}",
            "error_code": "SCREENSHOT_FAILED",
            "recoverable": False
        }
        return
```

### 3. 其他异常场景处理

#### 3.1 AI_Run 服务不可用

**检测机制**：
```python
async def _check_ai_run_health(self) -> bool:
    """检查AI_Run服务健康状态"""
    try:
        health_ok = await self.ai_run_client.health_check()
        return health_ok
    except Exception:
        return False

# 在主循环前检查
if not await self._check_ai_run_health():
    yield {
        "type": "error", 
        "content": "AI_Run服务不可用",
        "error_code": "AI_RUN_UNAVAILABLE"
    }
    return
```

#### 3.2 网络连接异常

**重试机制**：
```python
async def _call_ai_run_with_retry(self, ...):
    """带重试的AI_Run调用"""
    max_retries = 3
    base_delay = 1.0
    
    for attempt in range(max_retries):
        try:
            async with self.ai_run_client:
                async for event in self.ai_run_client.stream_computer_use_action(...):
                    yield event
            return
        except (httpx.ConnectError, httpx.TimeoutException) as e:
            if attempt == max_retries - 1:
                raise NetworkError(f"AI_Run服务连接失败: {e}")
            
            delay = base_delay * (2 ** attempt)
            await asyncio.sleep(delay)
```

#### 3.3 无限循环检测

**循环检测策略**：
```python
class LoopDetector:
    def __init__(self, max_same_state_count: int = 5):
        self.state_history = []
        self.max_same_state_count = max_same_state_count
    
    def check_infinite_loop(self, current_node_id: str, action_type: str) -> bool:
        """检测是否陷入无限循环"""
        state_key = f"{current_node_id}:{action_type}"
        self.state_history.append(state_key)
        
        # 保持历史记录在合理范围内
        if len(self.state_history) > 20:
            self.state_history = self.state_history[-20:]
        
        # 检查最近的状态是否重复过多
        recent_states = self.state_history[-self.max_same_state_count:]
        if len(recent_states) == self.max_same_state_count and all(s == state_key for s in recent_states):
            return True
        
        return False

# 在主循环中使用
self.loop_detector = LoopDetector()

# 每次AI_Run调用后检查
if self.loop_detector.check_infinite_loop(active_node_id, action.get("type", "")):
    yield {
        "type": "error",
        "content": f"检测到无限循环: {active_node_id}",
        "error_code": "INFINITE_LOOP_DETECTED"
    }
    break
```

### 4. 错误恢复策略

#### 4.1 优雅降级

```python
class WorkflowRecoveryStrategy:
    @staticmethod
    async def handle_screenshot_failure():
        """截图失败恢复策略"""
        # 1. 尝试使用历史截图（如果可用）
        # 2. 尝试使用默认截图
        # 3. 切换到文本模式（如果支持）
        pass
    
    @staticmethod 
    async def handle_ai_run_failure():
        """AI_Run服务失败恢复策略"""
        # 1. 切换到备用AI_Run实例
        # 2. 使用本地模型（如果可用）
        # 3. 暂停工作流等待恢复
        pass
```

#### 4.2 状态保存与恢复

```python
async def save_workflow_state(self):
    """保存工作流状态以便恢复"""
    state = {
        "workflow_id": self.workflow_id,
        "current_iteration": self.current_iteration,
        "current_screenshot_base64": self.current_screenshot_base64,
        "last_successful_node": self.last_successful_node,
        "timestamp": time.time()
    }
    # 保存到持久化存储
    
async def restore_workflow_state(self):
    """从保存的状态恢复工作流"""
    # 从持久化存储恢复状态
    pass
```

## 总结

这种设计实现了：
1. **智能分发**: 根据节点类型采用最适合的处理策略
2. **自动化优先**: 最大化自动执行，减少不必要的等待
3. **精确交互**: 仅在需要时请求人机交互
4. **状态一致**: 完整的工作流状态管理和追踪
5. **故障恢复**: 完善的错误处理和异常恢复机制
6. **资源保护**: 避免无效请求和无限循环

通过这种策略，AI_Run 能够高效处理各种类型的工作流，既保证了自动化执行的效率，又提供了必要的人机交互体验，同时具备强大的错误处理和恢复能力。