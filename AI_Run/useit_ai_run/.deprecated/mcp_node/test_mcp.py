"""
MCP Node 测试脚本

测试方式：
    1. 先测试 filesystem server（无需认证）
    2. 再测试 Google Drive server（需要 OAuth 认证）

运行：
    cd /home/ec2-user/useit_agent
    python -m useit_ai_run.node_handler.functional_nodes.mcp_node.test_mcp
"""

import asyncio
import os
import sys

# 添加项目根目录到 path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))

from useit_ai_run.node_handler.functional_nodes.mcp_node.client import MCPClient, MCPServerConfig
from useit_ai_run.node_handler.functional_nodes.mcp_node.handler import MCPNodeHandler


# ==================== 测试 1: Filesystem Server ====================

async def test_filesystem_client():
    """测试 Filesystem MCP Server（仅 Client 层）"""
    print("\n" + "="*60)
    print("测试 1: Filesystem MCP Client")
    print("="*60)
    
    config = MCPServerConfig(
        name="filesystem",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
    )
    
    try:
        async with MCPClient(config) as client:
            # 列出 tools
            tools = await client.list_tools()
            print(f"\n✓ 连接成功！获取到 {len(tools)} 个 tools:")
            for tool in tools:
                print(f"  - {tool.name}: {tool.description[:50]}...")
            
            # 测试调用 tool
            print("\n测试调用 read_directory tool...")
            result = await client.call_tool("read_directory", {"path": "/tmp"})
            print(f"✓ 调用成功: success={result['success']}")
            print(f"  结果预览: {result['content'][:200]}...")
            
            return True
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        return False


async def test_filesystem_handler():
    """测试 Filesystem MCP Handler（完整流程）"""
    print("\n" + "="*60)
    print("测试 2: Filesystem MCP Handler (LLM + Tool 循环)")
    print("="*60)
    
    # 需要设置 API Key
    api_keys = {
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY"),
    }
    
    if not api_keys.get("OPENAI_API_KEY") and not api_keys.get("GOOGLE_API_KEY"):
        print("⚠ 跳过：未设置 OPENAI_API_KEY 或 GOOGLE_API_KEY")
        return False
    
    handler = MCPNodeHandler(
        model="gpt-4o-mini",  # 使用便宜的模型测试
        api_keys=api_keys,
        max_steps=5,
    )
    
    mcp_server_config = {
        "name": "filesystem",
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
    }
    
    task = "列出 /tmp 目录下的文件，并告诉我有多少个文件"
    
    print(f"\n任务: {task}")
    print("\n执行中...")
    
    try:
        # 流式执行
        async for event in handler.execute_streaming(task, mcp_server_config):
            event_type = event.get("type", "")
            
            if event_type == "step_start":
                print(f"  → Step {event['step']}: 调用 {event['tool_name']}")
            elif event_type == "step_result":
                status = "✓" if event["success"] else "✗"
                print(f"  ← Step {event['step']}: {event['tool_name']} {status}")
            elif event_type == "complete":
                result = event["result"]
                print(f"\n✓ 完成！共 {result['total_steps']} 步")
                print(f"最终回答: {result['final_response'][:300]}...")
                return True
            elif event_type == "error":
                print(f"\n✗ 错误: {event['message']}")
                return False
        
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


# ==================== 测试 3: Google Drive Server ====================

async def test_gdrive_client():
    """
    测试 Google Drive MCP Server
    
    前置条件（需要手动完成）：
    1. 创建 Google Cloud 项目
    2. 启用 Google Drive API
    3. 配置 OAuth consent screen
    4. 创建 OAuth Client ID (Desktop App)
    5. 下载 OAuth keys JSON 文件
    6. 运行认证: npx @modelcontextprotocol/server-gdrive auth
    """
    print("\n" + "="*60)
    print("测试 3: Google Drive MCP Client")
    print("="*60)
    
    # 检查是否已认证
    credentials_path = os.path.expanduser("~/.gdrive-server-credentials.json")
    if not os.path.exists(credentials_path):
        print(f"""
⚠ Google Drive 认证未完成！

请按以下步骤设置：

1. 创建 Google Cloud 项目:
   https://console.cloud.google.com/projectcreate

2. 启用 Google Drive API:
   https://console.cloud.google.com/workspace-api/products

3. 配置 OAuth consent screen:
   https://console.cloud.google.com/apis/credentials/consent
   - 选择 "Internal" (测试用)
   - 添加 scope: https://www.googleapis.com/auth/drive.readonly

4. 创建 OAuth Client ID:
   https://console.cloud.google.com/apis/credentials/oauthclient
   - 类型: Desktop App
   - 下载 JSON 文件

5. 运行认证:
   export GOOGLE_APPLICATION_CREDENTIALS=/path/to/your-oauth-keys.json
   npx @modelcontextprotocol/server-gdrive auth

6. 认证完成后重新运行此测试
""")
        return False
    
    config = MCPServerConfig(
        name="gdrive",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-gdrive"],
    )
    
    try:
        async with MCPClient(config) as client:
            tools = await client.list_tools()
            print(f"\n✓ 连接成功！获取到 {len(tools)} 个 tools:")
            for tool in tools:
                print(f"  - {tool.name}: {tool.description[:50]}...")
            
            # 测试搜索
            print("\n测试搜索 Google Drive...")
            result = await client.call_tool("search", {"query": "test"})
            print(f"✓ 搜索成功: {result['content'][:200]}...")
            
            return True
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        return False


# ==================== 主函数 ====================

async def main():
    print("="*60)
    print("MCP Node 测试")
    print("="*60)
    
    results = {}
    
    # 测试 1: Filesystem Client
    results["filesystem_client"] = await test_filesystem_client()
    
    # 测试 2: Filesystem Handler (需要 API Key)
    results["filesystem_handler"] = await test_filesystem_handler()
    
    # 测试 3: Google Drive (需要 OAuth)
    # results["gdrive_client"] = await test_gdrive_client()
    
    # 汇总
    print("\n" + "="*60)
    print("测试结果汇总")
    print("="*60)
    for name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {name}: {status}")


if __name__ == "__main__":
    asyncio.run(main())
