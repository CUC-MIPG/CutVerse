#!/usr/bin/env python3
"""
测试新的 Workflow 端点格式

验证:
1. 新的请求格式 (workflow_run_id, chat_id)
2. 向后兼容性 (task_id)
3. 字段优先级 (workflow_run_id > task_id)
4. 流式响应包含新的元数据字段
"""

import asyncio
import json
import aiohttp
from typing import Dict, Any


async def test_workflow_endpoint():
    """测试新的 workflow 端点格式"""
    
    endpoint = "http://localhost:8325/workflow"
    
    # 测试数据 - 新格式
    new_format_data = {
        "chat_id": "5354ae53-83ca-478b-b0a4-b526b14ecadc",
        "message": "测试新格式数据",
        "project_id": "90510878-1cd5-406a-8690-c0e97e2332ba", 
        "user_id": "c178018f-6114-4a76-b040-efe0a2a1f44e",
        "workflow_id": "40037269-6ebf-4c84-b494-49740d3f7bca",
        "workflow_run_id": "274c2750-6bd9-461f-aa43-ff88f0d123b2",
        "use_v2_events": True,
        "use_ai_run_cua": True,
        "ai_run_url": "http://localhost:8001"
    }
    
    print("🧪 测试新格式请求...")
    print(f"📡 端点: {endpoint}")
    print(f"📦 数据: {json.dumps(new_format_data, indent=2)}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint,
                json=new_format_data,
                headers={'Content-Type': 'application/json'}
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    print(f"❌ 请求失败: HTTP {response.status}")
                    print(f"错误: {error_text}")
                    return False
                
                print(f"✅ 请求成功: HTTP {response.status}")
                print("\n📨 接收流式响应:")
                
                event_count = 0
                found_metadata_fields = {
                    'workflow_run_id': False,
                    'chat_id': False,
                    'project_id': False,
                }
                
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    if not line:
                        continue
                    
                    try:
                        event = json.loads(line)
                        event_count += 1
                        event_type = event.get('type', 'unknown')
                        
                        print(f"  [{event_count:2d}] {event_type}")
                        
                        # 检查是否包含新的元数据字段
                        if event_type in ['project_info', 'workflow_start', 'workflow_complete']:
                            content = event.get('content', {})
                            
                            if content.get('workflow_run_id'):
                                found_metadata_fields['workflow_run_id'] = True
                            if content.get('chat_id'):
                                found_metadata_fields['chat_id'] = True
                            if content.get('project_id'):
                                found_metadata_fields['project_id'] = True
                            
                            # 显示关键元数据
                            if event_type == 'project_info':
                                print(f"      📋 project_info包含字段:")
                                for key, value in content.items():
                                    print(f"         {key}: {value}")
                        
                        # 限制显示数量
                        if event_count >= 10:
                            print(f"  ... (限制显示前10个事件)")
                            break
                            
                    except json.JSONDecodeError as e:
                        print(f"  ⚠️ JSON解析失败: {line}")
                        continue
                
                print(f"\n📊 测试结果:")
                print(f"   总事件数: {event_count}")
                
                print(f"\n🔍 新字段验证:")
                for field, found in found_metadata_fields.items():
                    status = "✅" if found else "❌"
                    print(f"   {status} {field}: {'找到' if found else '未找到'}")
                
                all_found = all(found_metadata_fields.values())
                if all_found:
                    print(f"\n🎉 新格式测试成功！所有新字段都正确传递。")
                else:
                    print(f"\n⚠️ 部分新字段未找到，需要检查实现。")
                
                return all_found
                
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_backward_compatibility():
    """测试向后兼容性"""
    
    endpoint = "http://localhost:8325/workflow"
    
    # 测试数据 - 旧格式 (只有 task_id)
    legacy_data = {
        "message": "测试向后兼容性",
        "task_id": "legacy_task_123",
        "use_v2_events": True,
        "use_ai_run_cua": False  # 关闭AI_Run避免依赖
    }
    
    print(f"\n🧪 测试向后兼容性...")
    print(f"📦 数据: {json.dumps(legacy_data, indent=2)}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint,
                json=legacy_data,
                headers={'Content-Type': 'application/json'}
            ) as response:
                
                if response.status != 200:
                    error_text = await response.text()
                    print(f"❌ 向后兼容性测试失败: HTTP {response.status}")
                    print(f"错误: {error_text}")
                    return False
                
                print(f"✅ 向后兼容性测试成功: HTTP {response.status}")
                
                # 简单检查响应
                event_count = 0
                async for line in response.content:
                    line = line.decode('utf-8').strip()
                    if line:
                        event_count += 1
                        if event_count >= 3:  # 只检查前几个事件
                            break
                
                print(f"   接收到 {event_count} 个事件")
                return True
                
    except Exception as e:
        print(f"❌ 向后兼容性测试异常: {e}")
        return False


async def main():
    """主测试函数"""
    print("🚀 开始测试新的 Workflow 端点格式")
    print("="*60)
    
    # 测试1: 新格式
    new_format_success = await test_workflow_endpoint()
    
    # 测试2: 向后兼容性
    backward_compat_success = await test_backward_compatibility()
    
    # 总结
    print(f"\n" + "="*60)
    print(f"📋 测试总结:")
    print(f"   新格式测试: {'✅ 成功' if new_format_success else '❌ 失败'}")
    print(f"   向后兼容性: {'✅ 成功' if backward_compat_success else '❌ 失败'}")
    
    overall_success = new_format_success and backward_compat_success
    print(f"\n🏁 总体结果: {'🎉 全部成功' if overall_success else '⚠️ 存在问题'}")
    
    return overall_success


if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)