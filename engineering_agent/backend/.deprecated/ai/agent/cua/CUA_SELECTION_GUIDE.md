# CUA 提供商选择指南

本指南说明如何在 OpenAI CUA 和 Gemini CUA 之间进行选择。

## 快速开始

### 方式 1: 使用 CUAAgent（推荐）

`CUAAgent` 是统一的接口，可以通过 `provider` 参数选择使用哪个 CUA：

```python
from app.services.agent.cua_agent import CUAAgent

# 使用 OpenAI
agent = CUAAgent(provider="openai")

# 使用 Gemini
agent = CUAAgent(provider="gemini")

# 使用 Gemini 并自定义配置
agent = CUAAgent(
    provider="gemini",
    model="gemini-2.5-computer-use-preview-10-2025",
    excluded_predefined_functions=["drag_and_drop"]
)
```

### 方式 2: 使用工厂函数

```python
from app.services.agent.cua import create_cua

# 使用 OpenAI
cua = create_cua(provider="openai")

# 使用 Gemini
cua = create_cua(provider="gemini")
```

### 方式 3: 直接使用具体类

```python
from app.services.agent.cua import OpenAICUA, GeminiCUA

# 使用 OpenAI
openai_cua = OpenAICUA(model="computer-use-preview")

# 使用 Gemini
gemini_cua = GeminiCUA(model="gemini-2.5-computer-use-preview-10-2025")
```

## 完整示例

### 示例 1: 使用 CUAAgent（统一接口）

```python
import asyncio
from app.services.agent.cua_agent import CUAAgent

async def main():
    # 选择使用 OpenAI
    agent = CUAAgent(
        provider="openai",
        model="computer-use-preview"
    )
    
    # 或者选择使用 Gemini
    # agent = CUAAgent(
    #     provider="gemini",
    #     model="gemini-2.5-computer-use-preview-10-2025"
    # )
    
    messages = [
        {
            "role": "user",
            "content": "请打开记事本并输入 Hello World"
        }
    ]
    
    async for event in agent.a_run(
        input_text="请打开记事本并输入 Hello World",
        messages=messages
    ):
        if event["type"] == "tool_call":
            print(f"执行操作: {event['action']}")
        elif event["type"] == "final":
            print(f"完成: {event['output']}")

asyncio.run(main())
```

### 示例 2: 使用工厂函数

```python
import asyncio
from app.services.agent.cua import create_cua

async def main():
    # 创建 OpenAI CUA
    cua = create_cua(provider="openai")
    
    # 或者创建 Gemini CUA
    # cua = create_cua(provider="gemini")
    
    messages = [{"role": "user", "content": "打开记事本"}]
    
    async for event in cua.generate_action(
        messages=messages,
        system="你是一个计算机使用助手",
        display_width=1920,
        display_height=1080,
        environment="windows"
    ):
        print(event)

asyncio.run(main())
```

## 配置选项

### OpenAI CUA 配置

```python
CUAAgent(
    provider="openai",
    model="computer-use-preview",  # 或 "gpt-4" 等
    api_key="sk-...",              # 可选，默认从 OPENAI_API_KEY 读取
    api_base="https://..."         # 可选，自定义 API 地址
)
```

### Gemini CUA 配置

```python
CUAAgent(
    provider="gemini",
    model="gemini-2.5-computer-use-preview-10-2025",  # 默认模型
    api_key="AIzaSy...",                               # 可选，默认从 GEMINI_API_KEY 读取
    excluded_predefined_functions=["go_back", "search"] # 可选，排除的函数列表
)
```

## 环境变量配置

### OpenAI

在 `.env` 文件中设置：

```env
OPENAI_API_KEY=sk-your-api-key-here
```

### Gemini

在 `.env` 文件中设置：

```env
GEMINI_API_KEY=AIzaSy-your-api-key-here
# 或者
GOOGLE_API_KEY=AIzaSy-your-api-key-here
```

## 功能对比

| 功能 | OpenAI CUA | Gemini CUA |
|------|-----------|-----------|
| 流式响应 | ✅ | ✅ |
| 事件格式 | ✅ | ✅（自动转换） |
| 日志记录 | ✅ | ✅ |
| 图片支持 | ✅ | ✅ |
| 自定义函数排除 | ❌ | ✅ |
| 环境配置 | ✅ | ✅ |

## 选择建议

### 使用 OpenAI CUA 如果：
- ✅ 您已经有 OpenAI API 密钥
- ✅ 需要更稳定的服务
- ✅ 需要更成熟的 API

### 使用 Gemini CUA 如果：
- ✅ 您已经有 Google Gemini API 密钥
- ✅ 需要排除某些预定义函数
- ✅ 想尝试 Google 的 Computer Use 功能
- ✅ 成本考虑（Gemini 可能更便宜）

## 从环境变量自动选择

您也可以通过环境变量来配置默认提供商：

```python
import os
from app.services.agent.cua_agent import CUAAgent

# 从环境变量读取提供商（如果设置了）
provider = os.getenv("CUA_PROVIDER", "openai")  # 默认使用 OpenAI

agent = CUAAgent(provider=provider)
```

在 `.env` 文件中：

```env
CUA_PROVIDER=gemini  # 或 openai
```

## 注意事项

1. **API Key 配置**：确保正确配置了对应提供商的 API Key
2. **模型可用性**：某些模型可能需要特殊权限或不可用
3. **函数转换**：Gemini CUA 会自动将函数调用转换为 OpenAI 格式，确保兼容性
4. **排除函数**：Gemini 支持排除预定义函数，OpenAI 不支持此功能

## 故障排查

### OpenAI 连接失败
- 检查 `OPENAI_API_KEY` 是否正确设置
- 检查网络连接
- 确认模型名称正确

### Gemini 连接失败
- 检查 `GEMINI_API_KEY` 或 `GOOGLE_API_KEY` 是否正确设置
- 如果在中国大陆，可能需要配置代理
- 确认模型名称正确（`gemini-2.5-computer-use-preview-10-2025`）

### 函数调用失败
- 检查函数是否在排除列表中（Gemini）
- 检查 action 格式是否正确
- 查看日志文件了解详细信息

## 更多信息

- OpenAI CUA 文档：参考 `openai_cua.py`
- Gemini CUA 文档：参考 `GEMINI_CUA_USAGE.md`
- 统一接口：参考 `cua_agent.py`

