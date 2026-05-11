import requests
import json
import os
from typing import Optional, Dict, Any, Tuple
from pathlib import Path


def check_source_files_status(mcp_server_url: str, vm_id: str, session_id: str):
    """检查客户机端的源文件状态"""
    print("🔍 检查客户机端源文件状态...")
    
    try:
        # 获取BASE_DIR路径
        tool_request = {
            "vm_id": vm_id,
            "session_id": session_id,
            "tool_name": "get_base",
            "arguments": {}
        }
        
        response = requests.post(
            f"{mcp_server_url}/tools/call",
            json=tool_request,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                base_dir = result.get("data", "未知")
                print(f"  📁 客户机BASE_DIR: {base_dir}")
            else:
                print("  ❌ 无法获取BASE_DIR信息")
        
        # 列出源目录文件
        list_request = {
            "vm_id": vm_id,
            "session_id": session_id,
            "tool_name": "list_dir",
            "arguments": {
                "path": ".",
                "recursive": True,
                "files_only": True
            }
        }
        
        response = requests.post(
            f"{mcp_server_url}/tools/call",
            json=list_request,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                data = result.get("data", {})
                entries = data.get("entries", [])
                
                if entries:
                    print(f"  📂 找到 {len(entries)} 个文件:")
                    for entry in entries[:5]:  # 显示前5个
                        size = entry.get('size', 0)
                        size_str = f"{size / 1024:.1f}KB" if size else "0B"
                        print(f"    - {entry.get('relative', entry.get('name', 'N/A'))} ({size_str})")
                    
                    if len(entries) > 5:
                        print(f"    ... 还有 {len(entries) - 5} 个文件")
                else:
                    print("  📂 客户机BASE_DIR中没有文件可同步")
                    print("  💡 提示: 请在客户机的BASE_DIR中放置一些文件进行测试")
            else:
                print("  ❌ 无法列出源目录文件")
        
    except Exception as e:
        print(f"  ❌ 检查源文件状态异常: {e}")


def check_target_files_status(target_base_path: str, vm_id: str, session_id: str):
    """检查目标目录的文件状态"""
    print("\n🔍 检查同步目标目录...")
    
    target_dir = Path(target_base_path) / f"{vm_id}_{session_id}" / "mcp_files"
    
    try:
        if target_dir.exists():
            files = list(target_dir.rglob("*"))
            file_list = [f for f in files if f.is_file()]
            
            if file_list:
                print(f"  ✅ 目标目录存在: {target_dir}")
                print(f"  📂 同步的文件 ({len(file_list)} 个):")
                
                for file_path in file_list[:5]:  # 显示前5个
                    try:
                        relative_path = file_path.relative_to(target_dir)
                        size = file_path.stat().st_size
                        size_str = f"{size / 1024:.1f}KB" if size else "0B"
                        print(f"    - {relative_path} ({size_str})")
                    except Exception as e:
                        print(f"    - {file_path.name} (读取信息失败: {e})")
                
                if len(file_list) > 5:
                    print(f"    ... 还有 {len(file_list) - 5} 个文件")
                    
                # 显示总大小
                total_size = sum(f.stat().st_size for f in file_list if f.is_file())
                print(f"  📊 总大小: {total_size / 1024:.1f}KB")
                
            else:
                print(f"  📂 目标目录存在但为空: {target_dir}")
        else:
            print(f"  ❌ 目标目录不存在: {target_dir}")
            print(f"  💡 这可能表示同步未实际执行或路径配置错误")
            
    except Exception as e:
        print(f"  ❌ 检查目标目录异常: {e}")


def call_file_sync_tool(mcp_server_url: str, sync_request: Dict[str, Any], test_name: str) -> bool:
    """调用文件同步工具"""
    try:
        # 直接调用工具 - 需要将参数包装在req字段中
        tool_request = {
            "vm_id": sync_request["vm_id"],
            "session_id": sync_request["session_id"],
            "tool_name": "sync_files_to_target",
            "arguments": {
                "req": sync_request
            }
        }
        
        response = requests.post(
            f"{mcp_server_url}/tools/call",
            json=tool_request,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"    🔍 调试: 响应数据 = {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            if result.get("success"):
                data = result.get("data", {})
                print(f"    ✅ {test_name} 成功")
                
                # 获取消息
                message = data.get('message') or result.get('message', 'N/A')
                print(f"    📄 {message}")
                
                # 解析同步摘要
                summary = data.get("sync_summary", {})
                if summary:
                    print(f"    📊 统计: 总文件{summary.get('total_files', 0)}, "
                          f"需同步{summary.get('synced', 0)}, "
                          f"跳过{summary.get('skipped', 0)}, "
                          f"错误{summary.get('errors', 0)}")
                    
                    if summary.get('target_path'):
                        print(f"    🎯 目标路径: {summary['target_path']}")
                        
                    if not summary.get('dry_run', True):
                        print(f"    💾 实际同步完成!")
                else:
                    print("    📊 未找到同步摘要信息")
                
                # 显示同步的文件列表
                synced_files = data.get("synced_files", [])
                if synced_files:
                    print(f"    📂 同步文件 ({len(synced_files)} 个):")
                    for i, file in enumerate(synced_files[:5]):  # 显示前5个
                        print(f"      - {file}")
                    if len(synced_files) > 5:
                        print(f"      ... 还有 {len(synced_files) - 5} 个文件")
                else:
                    print("    📂 没有需要同步的文件")
                
                # 显示跳过的文件
                skipped_files = data.get("skipped_files", [])
                if skipped_files:
                    print(f"    ⏭️  跳过文件 ({len(skipped_files)} 个):")
                    for i, file in enumerate(skipped_files[:3]):
                        print(f"      - {file}")
                    if len(skipped_files) > 3:
                        print(f"      ... 还有 {len(skipped_files) - 3} 个文件")
                
                # 显示错误文件
                error_files = data.get("error_files", [])
                if error_files:
                    print(f"    ❌ 错误文件 ({len(error_files)} 个):")
                    for error in error_files[:2]:
                        print(f"      - {error.get('file', 'N/A')}: {error.get('error', 'N/A')}")
                
                return True
            else:
                print(f"    ❌ {test_name} 失败: {result.get('message', 'Unknown error')}")
                print(f"    🔍 完整响应: {json.dumps(result, indent=2, ensure_ascii=False)}")
                return False
        else:
            print(f"    ❌ HTTP错误 {response.status_code}: {response.text}")
            return False
            
    except Exception as e:
        print(f"    ❌ 测试异常 ({test_name}): {e}")
        return False




def test_file_sync_functionality(mcp_server_url: str, vm_id: str, session_id: str) -> bool:
    """测试文件同步功能"""
    print("\n📁 步骤3: 测试文件同步功能")
    print("-" * 40)
    
    # 先检查客户机端的BASE_DIR状态
    check_source_files_status(mcp_server_url, vm_id, session_id)
    
    # 目标路径（服务器端）
    target_base_path = "/mnt/efs/data/useit/users_workspace"
    
    # 测试不同的同步策略
    strategies = [
        ("size_hash", "大小+MD5哈希策略 (默认推荐)"),
        # ("hash", "SHA256哈希策略 (高安全性)")
    ]
    
    sync_success = False
    
    for strategy, description in strategies:
        print(f"\n🧪 测试 {description}")
        
        # 预演模式测试
        print("  📋 预演模式...")
        sync_request = {
            "vm_id": vm_id,
            "session_id": session_id,
            "target_base_path": target_base_path,
            "sync_strategy": strategy,
            "dry_run": True,
            "force_sync": False,
            "chunk_size": 8192
        }
        
        success = call_file_sync_tool(mcp_server_url, sync_request, f"{strategy} (预演)")
        
        if success and strategy == "size_hash":  # 对默认策略进行实际同步
            print("  📁 实际同步...")
            sync_request["dry_run"] = False
            actual_success = call_file_sync_tool(mcp_server_url, sync_request, f"{strategy} (实际)")
            if actual_success:
                sync_success = True
        elif success and strategy != "size_hash":
            sync_success = True
    
    # 同步完成后，检查目标目录
    if sync_success:
        check_target_files_status(target_base_path, vm_id, session_id)
    
    return sync_success