"""
统一LLM调用示例

演示如何使用新的统一LLM调用接口
"""

import asyncio
import os
from typing import List

# 导入统一LLM工具包
from . import (
    UnifiedClient, call_llm, stream_llm,
    MessageBuilder, InterleaveListBuilder,
    get_client, list_models
)


async def example_basic_usage():
    """基础使用示例"""
    print("=== 基础使用示例 ===")
    
    # 1. 简单文本调用
    print("1. 简单文本调用")
    response = await call_llm("What is artificial intelligence?", model="gpt-4o-mini")
    print(f"响应: {response.content[:100]}...")
    print(f"Token使用: {response.token_usage.total_tokens}")
    
    # 2. 带系统提示的调用
    print("\n2. 带系统提示的调用")
    response = await call_llm(
        messages="Explain quantum computing",
        system_prompt="You are a physics professor. Explain concepts clearly and simply.",
        model="gpt-4o-mini"
    )
    print(f"响应: {response.content[:100]}...")


async def example_interleave_list():
    """Interleave list格式示例"""
    print("\n=== Interleave List格式示例 ===")
    
    # 创建测试图片（如果不存在）
    test_image = "test_screenshot.png"
    if not os.path.exists(test_image):
        print(f"注意: {test_image} 不存在，跳过图片相关示例")
        return
    
    # 1. 文本和图片混合
    print("1. 文本和图片混合调用")
    messages = [
        "Please analyze this image:",
        test_image,
        "What do you see in the image? Describe it in detail."
    ]
    
    response = await call_llm(messages, model="gpt-4o")
    print(f"响应: {response.content[:200]}...")
    
    # 2. 使用InterleaveListBuilder
    print("\n2. 使用InterleaveListBuilder构建消息")
    builder = InterleaveListBuilder()
    builder.add_text("Look at this screenshot:") \
           .add_image(test_image) \
           .add_text("What elements do you see on the screen?")
    
    messages = builder.build()
    response = await call_llm(messages, model="gpt-4o")
    print(f"响应: {response.content[:200]}...")


async def example_streaming():
    """流式调用示例"""
    print("\n=== 流式调用示例 ===")
    
    print("开始流式调用...")
    full_content = ""
    
    async for chunk in stream_llm(
        messages="Write a short story about a robot discovering emotions",
        model="gpt-4o-mini",
        system_prompt="You are a creative writer."
    ):
        if chunk.chunk_type == "text":
            print(chunk.content, end="", flush=True)
            full_content += chunk.content
        elif chunk.chunk_type == "complete":
            token_usage = chunk.metadata.get("token_usage")
            print(f"\n\n完成! 总Token: {token_usage.total_tokens if token_usage else '未知'}")


async def example_different_models():
    """不同模型示例"""
    print("\n=== 不同模型调用示例 ===")
    
    models = ["gpt-4o-mini", "claude-3-5-haiku", "gemini-1.5-flash"]
    question = "What is the capital of France?"
    
    for model in models:
        try:
            print(f"\n使用 {model}:")
            response = await call_llm(question, model=model)
            print(f"响应: {response.content[:100]}...")
            print(f"Token使用: {response.token_usage.total_tokens}")
            print(f"成本: ${response.token_usage.cost:.6f}")
        except Exception as e:
            print(f"错误: {e}")


async def example_unified_client():
    """统一客户端示例"""
    print("\n=== 统一客户端示例 ===")
    
    # 1. 创建客户端
    client = UnifiedClient(
        model="gpt-4o-mini",
        session_id="example_session"
    )
    
    # 2. 进行多次调用
    questions = [
        "What is Python?",
        "Explain machine learning", 
        "How does the internet work?"
    ]
    
    for i, question in enumerate(questions, 1):
        print(f"\n问题 {i}: {question}")
        response = await client.call(question)
        print(f"响应: {response.content[:100]}...")
    
    # 3. 查看统计信息
    stats = client.get_stats()
    print(f"\n会话统计:")
    print(f"- 总请求数: {stats['session'].get('request_count', 0)}")
    print(f"- 总Token: {stats['session'].get('total_tokens', 0)}")
    print(f"- 总成本: ${stats['session'].get('total_cost', 0):.6f}")


async def example_message_formats():
    """不同消息格式示例"""
    print("\n=== 不同消息格式示例 ===")
    
    # 1. 字符串格式
    print("1. 字符串格式")
    response = await call_llm("Hello, how are you?", model="gpt-4o-mini")
    print(f"响应: {response.content[:50]}...")
    
    # 2. Chat格式
    print("\n2. Chat格式")
    chat_messages = [
        {"role": "user", "content": "What's the weather like?"},
    ]
    response = await call_llm(chat_messages, model="gpt-4o-mini")
    print(f"响应: {response.content[:50]}...")
    
    # 3. 字典格式（interleave list的字典形式）
    print("\n3. 字典格式（interleave list）")
    dict_messages = [
        {"type": "text", "content": "Please analyze:"},
        {"type": "text", "content": "The quick brown fox jumps over the lazy dog"},
        {"type": "text", "content": "What can you tell me about this sentence?"}
    ]
    response = await call_llm(dict_messages, model="gpt-4o-mini")
    print(f"响应: {response.content[:50]}...")


async def example_configuration():
    """配置管理示例"""
    print("\n=== 配置管理示例 ===")
    
    # 1. 列出支持的模型
    print("1. 支持的模型:")
    models = list_models()
    for provider, model_list in models.items():
        print(f"  {provider}: {', '.join(model_list[:3])}...")
    
    # 2. 使用配置文件
    try:
        print("\n2. 使用配置文件")
        client = get_client(config_name="default")
        response = await client.call("Test configuration")
        print(f"响应: {response.content[:50]}...")
    except Exception as e:
        print(f"配置文件示例失败: {e}")


async def example_error_handling():
    """错误处理示例"""
    print("\n=== 错误处理示例 ===")
    
    # 1. 无效模型
    print("1. 测试无效模型")
    try:
        response = await call_llm("Test", model="invalid-model-name")
        print(f"响应: {response.content}")
    except Exception as e:
        print(f"预期错误: {e}")
    
    # 2. 无效API key
    print("\n2. 测试无效API key") 
    try:
        client = UnifiedClient(model="gpt-4o", api_key="invalid-key")
        response = await client.call("Test")
        print(f"响应: {response.content}")
    except Exception as e:
        print(f"预期错误: {e}")


async def main():
    """运行所有示例"""
    print("🚀 统一LLM调用接口示例")
    print("=" * 50)
    
    examples = [
        example_basic_usage,
        example_streaming,
        example_unified_client,
        example_message_formats,
        example_configuration,
        example_different_models,
        example_interleave_list,
        example_error_handling,
    ]
    
    for example in examples:
        try:
            await example()
        except Exception as e:
            print(f"示例 {example.__name__} 失败: {e}")
        
        print("\n" + "-" * 50)


if __name__ == "__main__":
    # 运行示例
    asyncio.run(main())