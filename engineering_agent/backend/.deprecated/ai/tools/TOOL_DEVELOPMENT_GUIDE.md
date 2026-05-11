# Tool 开发指南

本文档介绍如何在项目中添加新的 Tool（工具），供 Agent 调用执行特定任务。

## 目录结构

```
backend/app/services/tools/
├── __init__.py                 # 包初始化文件（可为空）
├── autocad/                    # AutoCAD 相关工具
│   ├── __init__.py
│   └── design_tools.py         # 设计工具实现
├── excel/                      # Excel 相关工具
│   ├── __init__.py
│   └── preliminary_engineering_calculations.py
└── <your_new_tool>/            # 你的新工具目录
    ├── __init__.py
    └── <your_tool>.py
```

## 快速开始

### 1. 创建工具目录

在 `backend/app/services/tools/` 下创建新的工具目录：

```bash
mkdir backend/app/services/tools/my_new_tool
touch backend/app/services/tools/my_new_tool/__init__.py
touch backend/app/services/tools/my_new_tool/my_tool.py
```

### 2. 实现工具函数

使用 `@tool` 装饰器定义工具函数。以下是两种常见模式：

#### 模式一：简单工具（同步）

```python
from langchain_core.tools import tool

@tool
def my_simple_tool(param1: str, param2: int = 10) -> str:
    """
    工具的简短描述，用于 Agent 理解何时使用此工具。
    
    Args:
        param1: 参数1的描述，例如 "用户输入的文本"
        param2: 参数2的描述，默认值为10
    
    Returns:
        返回结果的描述
    """
    # 工具逻辑
    result = f"处理了 {param1}，参数值为 {param2}"
    return result
```

#### 模式二：异步工具（支持流式输出）

```python
from langchain_core.tools import tool
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI

@tool
async def my_async_tool(user_input: str, config: RunnableConfig) -> str:
    """
    异步工具描述，适用于需要调用 LLM 或其他异步操作的场景。
    
    Args:
        user_input: 用户输入的需求描述
        config: 运行时配置，包含 callbacks 用于流式输出
    
    Returns:
        处理结果
    """
    # 使用 config 中的 callbacks 实现流式输出
    llm = ChatOpenAI(
        model="gpt-4",
        streaming=True,
        callbacks=config.get("callbacks")  # 关键：传递 callbacks
    )
    
    response = await llm.ainvoke([("human", user_input)])
    return response.content
```

#### 模式三：触发前端命令的工具

当工具需要触发前端执行特定操作时，返回包含 `command` 的字典：

```python
from langchain_core.tools import tool

@tool
def trigger_frontend_action(requirements: str) -> dict:
    """
    触发前端执行特定操作的工具。
    
    Args:
        requirements: 需求描述
    
    Returns:
        包含 command 和 data 的字典，前端会根据 command 执行相应操作
    """
    return {
        "command": "your_command",  # 支持的命令: "draw", "calculate_excel", "computer_use"
        "data": {
            "requirements": requirements,
            # 其他必要数据
        },
        "message": "操作已触发"
    }
```

### 3. 注册工具到 Agent

在 `backend/app/services/agent/general_agent.py` 中注册工具：

```python
# 1. 导入你的工具
from app.services.tools.my_new_tool.my_tool import my_simple_tool, my_async_tool

class GeneralAgent:
    def __init__(self, model: str = "gpt-5.1"):
        self.model_name = model
        self.tools = [
            # 现有工具
            modify_design,
            replicate_drawing,
            preliminary_calculation,
            # 2. 添加你的新工具
            my_simple_tool,
            my_async_tool,
        ]
        # ...
```

## Docstring 规范（重要！）

**Docstring 是 Agent 理解工具用途的关键**，请遵循以下规范：

1. **第一行**：简洁描述工具功能，说明**何时**应该使用这个工具
2. **Args 部分**：详细说明每个参数的含义和格式，提供示例
3. **Returns 部分**：说明返回值的类型和含义

```python
@tool
def calculate_area(width: float, height: float) -> float:
    """
    计算矩形面积。当用户需要计算面积、尺寸相关计算时使用此工具。
    
    Args:
        width: 矩形宽度（单位：米），例如 10.5
        height: 矩形高度（单位：米），例如 20.0
    
    Returns:
        矩形面积（单位：平方米）
    """
    return width * height
```

## 完整示例

以下是一个完整的工具实现示例：

```python
# backend/app/services/tools/geometry/area_calculator.py

import os
from typing import Dict, Any
from langchain_core.tools import tool

@tool
def calculate_channel_area(
    bottom_width: float,
    top_width: float,
    depth: float
) -> Dict[str, Any]:
    """
    计算梯形渠道的横截面积和湿周。
    当用户需要进行水力学计算、渠道设计或断面分析时使用此工具。
    
    Args:
        bottom_width: 渠道底宽（单位：米），例如 2.0
        top_width: 渠道顶宽（单位：米），例如 4.0
        depth: 渠道深度（单位：米），例如 1.5
    
    Returns:
        包含面积(area)、湿周(wetted_perimeter)和水力半径(hydraulic_radius)的字典
    """
    import math
    
    # 计算梯形面积
    area = (bottom_width + top_width) * depth / 2
    
    # 计算边坡长度
    side_slope = (top_width - bottom_width) / 2
    slope_length = math.sqrt(side_slope**2 + depth**2)
    
    # 计算湿周
    wetted_perimeter = bottom_width + 2 * slope_length
    
    # 计算水力半径
    hydraulic_radius = area / wetted_perimeter
    
    return {
        "area": round(area, 4),
        "wetted_perimeter": round(wetted_perimeter, 4),
        "hydraulic_radius": round(hydraulic_radius, 4),
        "unit": "meters"
    }
```

## 测试工具

在开发完成后，可以通过以下方式测试工具：

```python
# 在 Python 环境中测试
if __name__ == "__main__":
    # 同步工具直接调用
    result = calculate_channel_area.invoke({
        "bottom_width": 2.0,
        "top_width": 4.0,
        "depth": 1.5
    })
    print(result)
    
    # 异步工具使用 asyncio
    import asyncio
    async def test_async():
        result = await my_async_tool.ainvoke({
            "user_input": "测试输入",
            "config": {"callbacks": []}
        })
        print(result)
    
    asyncio.run(test_async())
```

## 注意事项

1. **工具命名**：使用 snake_case，名称应清晰表达工具功能
2. **参数类型**：始终使用类型注解，支持的类型包括 `str`, `int`, `float`, `bool`, `List`, `Dict` 等
3. **错误处理**：在工具内部处理可能的异常，返回友好的错误信息
4. **日志输出**：使用 `print(f"--- Tool: {tool_name} ---")` 格式输出日志，便于调试
5. **异步操作**：涉及 I/O 操作（文件、网络、数据库）时，优先使用异步方法

## 常见问题

### Q: 工具没有被 Agent 调用？
A: 检查以下几点：
- Docstring 是否清晰描述了工具用途
- 工具是否已正确注册到 `self.tools` 列表
- 参数类型是否正确

### Q: 如何在工具中访问项目文件？
A: 使用相对路径构建：
```python
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
file_path = os.path.join(base_dir, "data", "your_file.json")
```

### Q: 如何让工具支持流式输出？
A: 在工具参数中添加 `config: RunnableConfig`，并将 `config.get("callbacks")` 传递给 LLM。

---

## 前端 Command Handler 开发指南

当你的工具需要触发前端执行特定操作（返回包含 `command` 的字典）时，需要同步修改前端代码。

### 前端 Handler 目录结构

```
frontend/src/features/chat/handlers/
├── index.ts                    # 统一导出
├── types.ts                    # 公共类型定义
├── drawHandler.ts              # 绘图命令处理器
├── excelHandler.ts             # Excel 计算命令处理器
├── computerUseHandler.ts       # 计算机操作命令处理器
├── workflowHandler.ts          # 工作流事件处理器
└── <yourNewHandler>.ts         # 你的新处理器
```

### 添加新 Command 的步骤

#### Step 1: 创建 Handler 文件

在 `frontend/src/features/chat/handlers/` 下创建新的处理器文件：

```typescript
// frontend/src/features/chat/handlers/myNewHandler.ts

/**
 * 处理 my_new_command 命令 - 简要描述
 */

import { CommandHandlerContext, CommandEvent } from './types';

export function handleMyNewCommand(
  event: CommandEvent,
  ctx: CommandHandlerContext
): void {
  const { botMessageId, setMessages, localEngineUrl } = ctx;
  
  // 1. 更新 UI 状态，提示用户操作已开始
  setMessages((prev) => prev.map(msg => 
    msg.id === botMessageId 
      ? { ...msg, content: msg.content + '\n\n🚀 正在执行操作...' }
      : msg
  ));
  
  // 2. 执行实际操作（例如：调用本地引擎 API）
  const requestData = event.data;
  
  fetch(`${localEngineUrl}/your_endpoint`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(requestData)
  })
  .then(res => {
    if (!res.ok) throw new Error('Request failed');
    return res.json();
  })
  .then(data => {
    // 3. 成功：更新消息显示结果
    console.log("Operation completed:", data);
    setMessages(current => current.map(m => 
      m.id === botMessageId 
        ? { ...m, content: m.content + '\n\n✅ 操作完成！' }
        : m
    ));
  })
  .catch(err => {
    // 4. 失败：显示错误信息
    console.error("Operation failed:", err);
    setMessages(current => current.map(m => 
      m.id === botMessageId 
        ? { ...m, content: m.content + '\n\n⚠️ 操作失败，请重试。' }
        : m
    ));
  });
}
```

#### Step 2: 在 index.ts 中导出

```typescript
// frontend/src/features/chat/handlers/index.ts

export * from './types';
export { handleDrawCommand } from './drawHandler';
export { handleComputerUseCommand } from './computerUseHandler';
export { handleExcelCommand } from './excelHandler';
export { handleWorkflowEvent, handleClientActionRequest } from './workflowHandler';
// 添加你的新 handler
export { handleMyNewCommand } from './myNewHandler';
```

#### Step 3: 在 useChat.ts 中注册命令

修改 `frontend/src/features/chat/hooks/useChat.ts`：

```typescript
// 1. 导入新的 handler
import { 
  handleDrawCommand, 
  handleComputerUseCommand, 
  handleExcelCommand, 
  handleWorkflowEvent,
  handleClientActionRequest,
  handleMyNewCommand,  // 新增
  CommandHandlerContext, 
  CommandEvent, 
  Message 
} from '../handlers';

// 2. 在事件处理循环中添加命令分支（约在第 187 行附近）
// ... 在 sendMessage 函数的 for 循环中 ...

} else if (event.type === 'command' && event.command === 'draw') {
    handleDrawCommand(event as CommandEvent, ctx);
} else if (event.type === 'command' && event.command === 'computer_use') {
    handleComputerUseCommand(event as CommandEvent, ctx, processedActionsRef);
} else if (event.type === 'command' && event.command === 'calculate_excel') {
    handleExcelCommand(event as CommandEvent, ctx);
// 添加你的新命令处理
} else if (event.type === 'command' && event.command === 'my_new_command') {
    handleMyNewCommand(event as CommandEvent, ctx);
}
```

### Handler 类型定义

```typescript
// frontend/src/features/chat/handlers/types.ts

export interface CommandHandlerContext {
  botMessageId: string;                                    // 当前机器人消息的 ID
  setMessages: React.Dispatch<React.SetStateAction<Message[]>>; // 更新消息的函数
  localEngineUrl: string;                                  // 本地引擎 URL
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  details?: any;                                           // 可选的详细数据
}

export interface CommandEvent {
  type: string;          // 事件类型，通常为 'command'
  command?: string;      // 命令名称，如 'draw', 'calculate_excel', 'my_new_command'
  data?: any;            // 命令携带的数据
  content?: string;      // 可选的文本内容
}
```

### Handler 开发模式

#### 模式一：简单请求响应

适用于：发送请求后等待单个响应

```typescript
export function handleSimpleCommand(event: CommandEvent, ctx: CommandHandlerContext): void {
  const { botMessageId, setMessages, localEngineUrl } = ctx;
  
  setMessages(prev => prev.map(msg => 
    msg.id === botMessageId 
      ? { ...msg, content: msg.content + '\n\n⏳ 处理中...' }
      : msg
  ));

  fetch(`${localEngineUrl}/endpoint`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(event.data)
  })
  .then(res => res.json())
  .then(data => {
    setMessages(prev => prev.map(msg => 
      msg.id === botMessageId 
        ? { ...msg, content: msg.content + `\n\n✅ 结果: ${JSON.stringify(data)}` }
        : msg
    ));
  })
  .catch(err => {
    setMessages(prev => prev.map(msg => 
      msg.id === botMessageId 
        ? { ...msg, content: msg.content + '\n\n❌ 请求失败' }
        : msg
    ));
  });
}
```

#### 模式二：流式响应处理

适用于：需要实时显示进度或流式数据

```typescript
export function handleStreamCommand(event: CommandEvent, ctx: CommandHandlerContext): void {
  const { botMessageId, setMessages, localEngineUrl } = ctx;

  setMessages(prev => prev.map(msg => 
    msg.id === botMessageId 
      ? { ...msg, content: msg.content + '\n\n📊 正在处理...' }
      : msg
  ));

  const processStream = async () => {
    try {
      const response = await fetch(`${localEngineUrl}/stream_endpoint`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(event.data)
      });

      if (!response.ok) throw new Error('Request failed');
      
      const reader = response.body?.getReader();
      if (!reader) throw new Error("No reader available");

      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const streamEvent = JSON.parse(line);
            
            // 根据事件类型更新 UI
            setMessages(prev => prev.map(msg => {
              if (msg.id !== botMessageId) return msg;

              let newContent = msg.content;
              
              if (streamEvent.type === 'progress') {
                newContent += `\n> 进度: ${streamEvent.content}`;
              } else if (streamEvent.type === 'complete') {
                newContent += '\n\n✅ 处理完成！';
              } else if (streamEvent.type === 'error') {
                newContent += `\n\n❌ 错误: ${streamEvent.content}`;
              }

              return { ...msg, content: newContent };
            }));

          } catch (e) {
            console.error("Error parsing stream", e);
          }
        }
      }
    } catch (err) {
      console.error("Stream processing failed:", err);
      setMessages(prev => prev.map(msg => 
        msg.id === botMessageId 
          ? { ...msg, content: msg.content + '\n\n⚠️ 连接失败' }
          : msg
      ));
    }
  };
  
  processStream();
}
```

### 前端修改检查清单

添加新 Command 时，确保完成以下步骤：

- [ ] 创建 `frontend/src/features/chat/handlers/<yourHandler>.ts`
- [ ] 在 `handlers/index.ts` 中添加导出
- [ ] 在 `hooks/useChat.ts` 中导入并添加命令分支
- [ ] 后端工具返回的 `command` 名称与前端匹配
- [ ] 测试命令触发和 UI 更新

### 已支持的 Command 列表

| Command | Handler | 描述 |
|---------|---------|------|
| `draw` | `handleDrawCommand` | 发送绘图指令到 AutoCAD |
| `calculate_excel` | `handleExcelCommand` | 触发 Excel 试算流程 |
| `computer_use` | `handleComputerUseCommand` | 计算机操作（截图、点击等） |

---

## 相关文件

### 后端

- 工具目录：`backend/app/services/tools/`
- Agent 入口：`backend/app/services/agent/general_agent.py`
- 系统提示词：`backend/app/prompts/agent/general.py`

### 前端

- Handler 目录：`frontend/src/features/chat/handlers/`
- Chat Hook：`frontend/src/features/chat/hooks/useChat.ts`
- 类型定义：`frontend/src/features/chat/handlers/types.ts`

