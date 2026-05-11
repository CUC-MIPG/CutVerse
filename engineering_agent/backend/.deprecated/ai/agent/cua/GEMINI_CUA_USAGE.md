# Gemini CUA 使用说明

## 概述

`GeminiCUA` 是一个基于 Google Gemini API 的计算机使用代理，完全模仿 `OpenAICUA` 的实现风格和接口。

## 参考文档

- [Google Gemini Computer Use API 官方文档](https://ai.google.dev/gemini-api/docs/computer-use?hl=zh-cn)

## 环境配置

### 1. 安装依赖

```bash
pip install google-generativeai python-dotenv
```

### 2. 配置 API Key

在项目根目录的 `.env` 文件中添加：

```env
GEMINI_API_KEY=your_gemini_api_key_here
# 或者
GOOGLE_API_KEY=your_google_api_key_here
```

获取 API Key：访问 [Google AI Studio](https://aistudio.google.com/)

## 支持的模型

推荐使用以下支持 Computer Use 功能的模型：

- `gemini-2.0-flash-exp`（默认，速度快）
- `gemini-2.5-computer-use`（如果可用）
- 其他支持 `computer_use` 工具的 Gemini 模型

## 基本用法

```python
import asyncio
from backend.app.services.agent.cua.gemini_cua import GeminiCUA

async def example():
    # 初始化代理
    agent = GeminiCUA(
        model="gemini-2.0-flash-exp",
        # api_key="..."  # 可选，默认从环境变量读取
    )
    
    # 准备消息
    messages = [
        {
            "role": "user",
            "content": "请打开记事本并输入 Hello World"
        }
    ]
    
    # 流式生成 action
    async for event in agent.generate_action(
        messages=messages,
        system="你是一个计算机使用助手",
        display_width=1920,
        display_height=1080,
        environment="windows",
        task_id="demo-task"
    ):
        if event["type"] == "reasoning_delta":
            # 推理过程增量
            print(event["content"], end="")
        elif event["type"] == "tool_call":
            # 工具调用（鼠标点击、键盘输入等）
            action = event["action"]
            print(f"执行: {action}")
        elif event["type"] == "final":
            # 最终输出摘要
            print(f"完成: {event['output']}")

asyncio.run(example())
```

## 事件类型

`generate_action()` 方法会流式返回以下类型的事件：

### 1. reasoning_delta
推理过程的增量文本
```python
{
    "type": "reasoning_delta",
    "content": "我需要先找到记事本..."
}
```

### 2. reasoning_summary
推理过程的完整摘要
```python
{
    "type": "reasoning_summary",
    "content": "完整的推理文本..."
}
```

### 3. tool_call
工具调用（计算机操作）
```python
{
    "type": "tool_call",
    "action": {
        "action_type": "click",  # click, type, scroll 等
        "button": "left",         # 鼠标按钮
        "x": 100,                 # X 坐标
        "y": 200,                 # Y 坐标
        "text": "Hello",          # 键盘输入文本
        "scroll_amount": 5        # 滚动量
    }
}
```

### 4. final
最终输出摘要
```python
{
    "type": "final",
    "output": {
        "summaries": ["推理摘要"],
        "tool_calls": [...]  # 所有工具调用列表
    }
}
```

### 5. status
状态更新
```python
{
    "type": "status",
    "content": "Done"
}
```

### 6. error
错误信息
```python
{
    "type": "error",
    "content": "错误描述..."
}
```

## 支持的 Action 类型

根据 Gemini Computer Use API，支持以下操作：

- **click**: 鼠标点击
  - `action_type`: "click"
  - `button`: "left" | "right" | "middle"
  - `x`, `y`: 坐标

- **type**: 键盘输入
  - `action_type`: "type"
  - `text`: 要输入的文本

- **scroll**: 滚动
  - `action_type`: "scroll"
  - `scroll_amount`: 滚动量

- **key**: 按键
  - `action_type`: "key"
  - `text`: 按键名称

## 消息格式

支持 OpenAI 风格的消息格式，会自动转换为 Gemini 格式：

```python
messages = [
    {
        "role": "user",  # 或 "assistant"
        "content": "文本内容"
    },
    {
        "role": "user",
        "content": [
            {"type": "text", "text": "描述"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}
        ]
    }
]
```

## 日志

日志会自动保存到以下位置（按优先级）：

1. `project_manager.write_cua_node_log()` - 如果提供了 ProjectManager
2. `{CUA_LOG_DIR}/{task_id}/` - 如果设置了 CUA_LOG_DIR 环境变量
3. `{系统临时目录}/cua_logs/{task_id}/` - 默认位置
4. `{当前目录}/logs/` - 备用位置

日志文件名格式：`gemini_cua_{timestamp}.json`

## 与 OpenAICUA 的区别

### 相同点
- 完全相同的接口和事件流式返回
- 相同的日志结构
- 相同的参数配置

### 不同点
- 使用 Google Generative AI SDK 而非 OpenAI SDK
- 工具声明格式不同（Gemini 使用 `{"computer_use": {}}`）
- 内部消息格式不同（自动转换）
- 响应结构不同（自动适配）

## 故障排查

### API Key 错误
确保在 `.env` 文件中正确配置了 `GEMINI_API_KEY` 或 `GOOGLE_API_KEY`

### 模型不支持 Computer Use
确保使用支持 computer use 的模型，如 `gemini-2.0-flash-exp`

### 日志保存失败
检查磁盘空间和文件权限，或设置 `CUA_LOG_DIR` 环境变量

## 完整示例

查看项目根目录的 `test_gemini_cua.py` 文件获取完整的测试示例。

## 注意事项

⚠️ **安全警告**：
- Gemini Computer Use 功能目前处于预览阶段
- 建议在受控环境中运行
- 避免处理敏感数据或执行关键任务
- 可能存在错误和安全漏洞

## 版本历史

- **2025-12-01**: 基于 Google Gemini 2.0 API 重构，完全模仿 OpenAICUA 风格
- **2025-11**: 初始版本

