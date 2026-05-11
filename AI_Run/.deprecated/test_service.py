#!/usr/bin/env python3
"""
测试 app_async_langchain.py 服务
"""
import requests
import json
import base64
from pathlib import Path

# 服务地址
SERVICE_URL = "http://localhost:8001"

def test_health():
    """测试健康检查"""
    print("\n=== 测试健康检查 ===")
    try:
        response = requests.get(f"{SERVICE_URL}/health", timeout=5)
        print(f"状态码: {response.status_code}")
        print(f"响应: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ 健康检查失败: {e}")
        return False

def test_config():
    """测试配置端点"""
    print("\n=== 测试配置端点 ===")
    try:
        response = requests.get(f"{SERVICE_URL}/config", timeout=5)
        print(f"状态码: {response.status_code}")
        print(f"配置: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
        return response.status_code == 200
    except Exception as e:
        print(f"❌ 配置获取失败: {e}")
        return False

def create_dummy_screenshot():
    """创建一个简单的测试截图（1x1像素PNG）"""
    # 最小的有效PNG图片（1x1像素，透明）
    png_bytes = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    )
    return base64.b64encode(png_bytes).decode('utf-8')

def test_generate_action():
    """测试生成action端点（非流式）"""
    print("\n=== 测试生成action（非流式）===")
    
    payload = {
        "user_id": "test_user",
        "task_id": "test_task_001",
        "workflow_id": "test_workflow",
        "query": "测试查询",
        "screenshot": create_dummy_screenshot(),
        "uia_data": {},
        "actor_model": "oai-operator",
        "planner_model": "gpt-4o-mini"
    }
    
    try:
        print(f"发送请求到: {SERVICE_URL}/generate_action_langchain")
        print(f"Payload keys: {list(payload.keys())}")
        
        response = requests.post(
            f"{SERVICE_URL}/generate_action_langchain",
            json=payload,
            timeout=30
        )
        
        print(f"状态码: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ 请求成功!")
            print(f"响应摘要:")
            print(f"  - status: {result.get('status')}")
            print(f"  - action_summary: {result.get('action_summary', 'N/A')}")
            print(f"  - events_count: {result.get('events_count', 0)}")
            return True
        else:
            print(f"❌ 请求失败: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print(f"❌ 请求超时（可能是正常的，因为需要调用LLM）")
        return False
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_generate_action_stream():
    """测试流式端点（只发送请求，不等待完整响应）"""
    print("\n=== 测试生成action（流式）===")
    
    payload = {
        "user_id": "test_user",
        "task_id": "test_task_stream_001",
        "workflow_id": "test_workflow",
        "query": "测试流式查询",
        "screenshot": create_dummy_screenshot(),
        "uia_data": {},
        "actor_model": "oai-operator",
        "planner_model": "gpt-4o-mini"
    }
    
    try:
        print(f"发送流式请求到: {SERVICE_URL}/generate_action_stream_langchain")
        
        response = requests.post(
            f"{SERVICE_URL}/generate_action_stream_langchain",
            json=payload,
            stream=True,
            timeout=30
        )
        
        print(f"状态码: {response.status_code}")
        
        if response.status_code == 200:
            print(f"✅ 流式连接建立成功!")
            print(f"接收前3个事件:")
            
            count = 0
            for line in response.iter_lines():
                if line:
                    decoded = line.decode('utf-8')
                    if decoded.startswith('data: '):
                        event_data = decoded[6:]  # 去掉 'data: ' 前缀
                        try:
                            event = json.loads(event_data)
                            print(f"  事件 {count+1}: type={event.get('type')}")
                            count += 1
                            if count >= 3:
                                break
                        except:
                            pass
            
            print(f"流式测试完成（只读取了前3个事件）")
            return True
        else:
            print(f"❌ 流式请求失败: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ 流式请求失败: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("AI_Run LangChain 服务测试")
    print("=" * 60)
    
    results = []
    
    # 1. 健康检查
    results.append(("健康检查", test_health()))
    
    # 2. 配置检查
    results.append(("配置端点", test_config()))
    
    # 3. 非流式请求（注意：这会调用真实的LLM，可能需要较长时间）
    print("\n⚠️  注意：以下测试会调用真实的LLM API，可能需要30秒以上")
    user_input = input("是否继续测试生成action端点？(y/n): ")
    
    if user_input.lower() == 'y':
        results.append(("非流式生成", test_generate_action()))
        results.append(("流式生成", test_generate_action_stream()))
    
    # 总结
    print("\n" + "=" * 60)
    print("测试结果总结:")
    print("=" * 60)
    for name, success in results:
        status = "✅ 通过" if success else "❌ 失败"
        print(f"{name}: {status}")
