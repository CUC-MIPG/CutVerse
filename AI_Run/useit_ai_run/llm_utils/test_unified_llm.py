"""
统一LLM接口测试

快速测试新的统一LLM调用功能
"""

import asyncio
import os
from typing import List

try:
    from . import UnifiedClient, call_llm, MessageBuilder
except ImportError:
    # 如果作为脚本直接运行
    import sys
    sys.path.append(os.path.dirname(__file__))
    from unified_client import UnifiedClient, call_llm
    from message_builder import MessageBuilder


async def test_basic_functionality():
    """测试基本功能"""
    print("🧪 测试基本功能")
    
    # 检查是否有OpenAI API Key
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  未设置 OPENAI_API_KEY，跳过OpenAI测试")
        return False
    
    try:
        # 简单文本调用
        response = await call_llm(
            messages="Say 'Hello, World!' in 3 different languages",
            model="gpt-4o-mini"
        )
        
        print(f"✅ 响应成功:")
        print(f"   内容: {response.content[:100]}...")
        print(f"   Token: {response.token_usage.total_tokens}")
        print(f"   成本: ${response.token_usage.cost:.6f}")
        print(f"   模型: {response.model}")
        
        return True
        
    except Exception as e:
        print(f"❌ 基本功能测试失败: {e}")
        return False


async def test_interleave_list():
    """测试Interleave List格式"""
    print("\n🧪 测试Interleave List格式")
    
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  未设置 OPENAI_API_KEY，跳过测试")
        return False
    
    try:
        # 创建混合消息
        messages = [
            "Please analyze this text:",
            "The quick brown fox jumps over the lazy dog",
            "What can you tell me about this sentence?"
        ]
        
        response = await call_llm(
            messages=messages,
            system_prompt="You are a language expert.",
            model="gpt-4o-mini"
        )
        
        print(f"✅ Interleave List成功:")
        print(f"   内容: {response.content[:150]}...")
        print(f"   Token: {response.token_usage.total_tokens}")
        
        return True
        
    except Exception as e:
        print(f"❌ Interleave List测试失败: {e}")
        return False


async def test_message_builder():
    """测试MessageBuilder"""
    print("\n🧪 测试MessageBuilder")
    
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  未设置 OPENAI_API_KEY，跳过测试")
        return False
    
    try:
        # 使用MessageBuilder构建消息
        messages = MessageBuilder.from_simple_format(
            text="Explain the concept of recursion in programming",
            system_prompt="You are a computer science teacher."
        )
        
        client = UnifiedClient(model="gpt-4o-mini")
        response = await client.call(messages)
        
        print(f"✅ MessageBuilder成功:")
        print(f"   内容: {response.content[:150]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ MessageBuilder测试失败: {e}")
        return False


async def test_error_handling():
    """测试错误处理"""
    print("\n🧪 测试错误处理")
    
    try:
        # 测试无效API key
        client = UnifiedClient(model="gpt-4o-mini", api_key="invalid-key-12345")
        response = await client.call("Test message")
        
        # 应该返回错误响应而不是抛出异常
        if "Error" in response.content:
            print("✅ 错误处理成功: 正确处理了无效API key")
            return True
        else:
            print("❌ 错误处理失败: 未检测到无效API key")
            return False
            
    except Exception as e:
        print(f"❌ 错误处理测试失败: {e}")
        return False


async def test_different_formats():
    """测试不同的输入格式"""
    print("\n🧪 测试不同输入格式")
    
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  未设置 OPENAI_API_KEY，跳过测试")
        return False
    
    try:
        client = UnifiedClient(model="gpt-4o-mini")
        
        # 1. 字符串格式
        response1 = await client.call("What is 2+2?")
        print(f"✅ 字符串格式: {response1.content[:50]}...")
        
        # 2. Chat格式
        chat_msgs = [{"role": "user", "content": "What is the capital of France?"}]
        response2 = await client.call(chat_msgs)
        print(f"✅ Chat格式: {response2.content[:50]}...")
        
        # 3. 列表格式
        list_msgs = ["Tell me about", "artificial intelligence", "in simple terms"]
        response3 = await client.call(list_msgs)
        print(f"✅ 列表格式: {response3.content[:50]}...")
        
        return True
        
    except Exception as e:
        print(f"❌ 不同格式测试失败: {e}")
        return False


def test_imports():
    """测试导入功能"""
    print("🧪 测试导入功能")
    
    try:
        # 测试所有主要导入
        from . import (
            UnifiedClient, call_llm, stream_llm,
            MessageBuilder, InterleaveListBuilder,
            TokenCounter, global_token_tracker,
            get_client, list_models
        )
        
        print("✅ 所有导入成功")
        
        # 测试list_models
        models = list_models()
        print(f"✅ 支持的模型数量: {sum(len(v) for v in models.values())}")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False


async def main():
    """运行所有测试"""
    print("🚀 统一LLM接口测试")
    print("=" * 50)
    
    tests = [
        ("导入测试", test_imports),
        ("基本功能", test_basic_functionality),
        ("Interleave List", test_interleave_list), 
        ("MessageBuilder", test_message_builder),
        ("不同格式", test_different_formats),
        ("错误处理", test_error_handling),
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n🔍 运行测试: {test_name}")
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            
            if result:
                passed += 1
        except Exception as e:
            print(f"❌ 测试 {test_name} 异常: {e}")
    
    print("\n" + "=" * 50)
    print(f"🎯 测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！")
    else:
        print("⚠️  部分测试失败，请检查配置")


if __name__ == "__main__":
    asyncio.run(main())