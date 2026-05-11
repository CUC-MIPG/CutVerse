"""
Excel CUA Handler 测试
简单测试 Excel CUA handler 的基本功能
"""

import asyncio
import json
from typing import Dict, Any, List

from .handler import excel_cua_node_inference_streaming


async def test_excel_cua_handler():
    """测试 Excel CUA handler 的基本功能"""
    
    print("=== Excel CUA Handler 测试开始 ===")
    
    # 模拟测试数据
    test_kwargs = {
        "flow_processor": None,
        "active_node_id": "test_excel_node_001", 
        "current_node_dict": {
            "id": "test_excel_node_001",
            "data": {
                "type": "computer-use",
                "action_type": "excel",
                "user_instruction": "分析销售数据并生成趋势图表",
                "language": "PowerShell",
                "sheet_name": "SalesData",
                "table_range": "A1:F100",
                "max_context_tokens": 4000
            }
        },
        "current_node_state": {},  # 第一次执行，没有execution_result
        "current_node_type": "computer-use",
        "task_id": "test_task_001",
        "query": "处理Excel数据",
        "action_history": [],
        "log_folder": "/tmp/test_logs",
        "history_md": "",
        "uia_data": {
            "excel_snapshot": {
                "excel_path": "/test/data/sales.xlsx",
                "sheet_name": "SalesData", 
                "dimensions": {"rows": 100, "cols": 6},
                "data": [
                    {
                        "row": 1, "col": "A", "col_idx": 1, "value": "日期",
                        "formula": None, "data_type": "s", "is_merged": False
                    },
                    {
                        "row": 1, "col": "B", "col_idx": 2, "value": "销售额", 
                        "formula": None, "data_type": "s", "is_merged": False
                    },
                    {
                        "row": 2, "col": "A", "col_idx": 1, "value": "2024-01-01",
                        "formula": None, "data_type": "d", "is_merged": False
                    },
                    {
                        "row": 2, "col": "B", "col_idx": 2, "value": 15000,
                        "formula": None, "data_type": "n", "is_merged": False
                    }
                ],
                "merged_cells": []
            }
        },
        "screenshot_path": None,
        "planner_model": "gpt-5.1",
        "planner_api_keys": {"openai_api_key": "test_key"},
        "action_type": "excel"
    }
    
    events_collected: List[Dict[str, Any]] = []
    
    try:
        # 异步收集所有事件
        async for event in excel_cua_node_inference_streaming(**test_kwargs):
            events_collected.append(event)
            event_type = event.get("type", "unknown")
            
            if event_type == "cua_start":
                print(f"[CUA_START] {event.get('title', 'Unknown')} - Step {event.get('step', 0)}")
            
            elif event_type == "cua_delta":
                reasoning = event.get("reasoning", "")[:100]
                kind = event.get("kind", "")
                print(f"[CUA_DELTA] {kind}: {reasoning}...")
            
            elif event_type == "cua_update":
                content = event.get("content", {})
                metadata = content.get("metadata", {})
                tool_name = metadata.get("tool_name", "")
                kind = event.get("kind", "")
                print(f"[CUA_UPDATE] {kind}: tool={tool_name}")
                
                if "execution" in metadata:
                    code_lines = len(metadata["execution"].get("code", "").split('\n'))
                    print(f"  Generated code: {code_lines} lines")
            
            elif event_type == "cua_end":
                status = event.get("status", "unknown")
                title = event.get("title", "")
                print(f"[CUA_END] {status}: {title}")
            
            elif event_type == "tool_call":
                action = event.get("content", {}).get("action", {})
                action_type = action.get("type", "unknown")
                print(f"[TOOL_CALL] {action_type}")
            
            elif event_type == "node_complete":
                vlm_plan = event.get("content", {}).get("vlm_plan", {})
                is_completed = vlm_plan.get("is_node_completed", False)
                print(f"[NODE_COMPLETE] completed={is_completed}")
            
            elif event_type == "status":
                content = event.get("content", "")
                print(f"[STATUS] {content}")
        
        print(f"\n=== 测试完成，共收集到 {len(events_collected)} 个事件 ===")
        
        # 验证事件流的完整性
        event_types = [event.get("type") for event in events_collected]
        
        # 检查必需的事件类型
        required_events = ["cua_start", "cua_delta", "cua_update", "cua_end", "node_complete"]
        missing_events = [e for e in required_events if e not in event_types]
        
        if missing_events:
            print(f"⚠️  缺少事件类型: {missing_events}")
        else:
            print("✅ 所有必需的事件类型都已产生")
        
        # 检查 CUA 事件的结构
        cua_events = [e for e in events_collected if e.get("type", "").startswith("cua_")]
        print(f"✅ 产生了 {len(cua_events)} 个 CUA 事件")
        
        # 检查是否有代码生成
        cua_updates = [e for e in events_collected if e.get("type") == "cua_update"]
        if cua_updates:
            for update in cua_updates:
                metadata = update.get("content", {}).get("metadata", {})
                if "execution" in metadata and "code" in metadata["execution"]:
                    print("✅ 成功生成了可执行代码")
                    break
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_execution_result_handling():
    """测试执行结果处理（第二阶段）"""
    
    print("\n=== 测试执行结果处理 ===")
    
    # 模拟执行结果回传的情况
    test_kwargs_with_result = {
        "flow_processor": None,
        "active_node_id": "test_excel_node_002",
        "current_node_dict": {
            "id": "test_excel_node_002", 
            "data": {
                "type": "computer-use",
                "action_type": "excel",
                "user_instruction": "生成销售报表",
            }
        },
        "current_node_state": {
            "execution_result": {
                "success": True,
                "output": "图表已成功生成",
                "error": "",
                "generated_files": ["/test/output/chart.png", "/test/output/report.xlsx"],
                "execution_time": 12.5,
                "side_effects": ["created_chart", "modified_worksheet"]
            }
        },
        "current_node_type": "computer-use",
        "task_id": "test_task_002",
        "query": "处理Excel数据",
        "action_history": [],
        "log_folder": "/tmp/test_logs",
        "history_md": "",
        "planner_model": "gpt-5.1",
        "planner_api_keys": {"openai_api_key": "test_key"},
        "action_type": "excel"
    }
    
    events_collected = []
    
    try:
        async for event in excel_cua_node_inference_streaming(**test_kwargs_with_result):
            events_collected.append(event)
            event_type = event.get("type", "unknown")
            
            if event_type == "cua_start":
                print(f"[CUA_START] {event.get('title', 'Unknown')}")
            elif event_type == "cua_delta": 
                reasoning = event.get("reasoning", "")[:80]
                print(f"[CUA_DELTA] {reasoning}...")
            elif event_type == "cua_update":
                metadata = event.get("content", {}).get("metadata", {})
                result = metadata.get("result", {})
                status = result.get("status", "unknown")
                print(f"[CUA_UPDATE] result_status={status}")
            elif event_type == "cua_end":
                status = event.get("status", "unknown")
                print(f"[CUA_END] {status}")
            elif event_type == "node_complete":
                vlm_plan = event.get("content", {}).get("vlm_plan", {})
                is_completed = vlm_plan.get("is_node_completed", False)
                print(f"[NODE_COMPLETE] completed={is_completed}")
        
        print(f"✅ 执行结果处理测试完成，产生 {len(events_collected)} 个事件")
        
        # 验证节点是否最终完成
        node_complete_events = [e for e in events_collected if e.get("type") == "node_complete"]
        if node_complete_events:
            final_event = node_complete_events[-1]
            is_completed = final_event.get("content", {}).get("vlm_plan", {}).get("is_node_completed", False)
            if is_completed:
                print("✅ 节点最终标记为完成")
            else:
                print("⚠️  节点未标记为完成")
        
        return True
        
    except Exception as e:
        print(f"❌ 执行结果处理测试失败: {str(e)}")
        return False


if __name__ == "__main__":
    async def main():
        # 运行基本功能测试
        success1 = await test_excel_cua_handler()
        
        # 运行执行结果处理测试  
        success2 = await test_execution_result_handling()
        
        if success1 and success2:
            print("\n🎉 所有测试通过！")
        else:
            print("\n❌ 部分测试失败")
    
    asyncio.run(main())