"""
MCP 独立测试脚本（不依赖项目其他模块）

运行：
    cd /home/ec2-user/useit_agent
    python test_mcp_standalone.py
"""

import asyncio
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

# ==================== MCP Client (简化版) ====================

@dataclass
class MCPServerConfig:
    """MCP Server 配置"""
    name: str
    transport: str = "stdio"
    command: str = ""
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    url: str = ""


class MCPClient:
    """简化版 MCP Client"""
    
    def __init__(self, config: MCPServerConfig):
        self.config = config
        self.session = None
        self._tools = None
        self._stdio_context = None
        self._session_context = None
    
    async def __aenter__(self):
        await self.connect()
        return self
    
    async def __aexit__(self, *args):
        await self.disconnect()
    
    async def connect(self):
        """连接到 MCP Server"""
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        
        env = os.environ.copy()
        for key, value in self.config.env.items():
            if value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]
                env[key] = os.getenv(env_var, "")
            else:
                env[key] = value
        
        server_params = StdioServerParameters(
            command=self.config.command,
            args=self.config.args,
            env=env,
        )
        
        self._stdio_context = stdio_client(server_params)
        read_stream, write_stream = await self._stdio_context.__aenter__()
        
        self._session_context = ClientSession(read_stream, write_stream)
        self.session = await self._session_context.__aenter__()
        
        await self.session.initialize()
        print(f"✓ 已连接到 MCP Server: {self.config.name}")
    
    async def disconnect(self):
        """断开连接"""
        try:
            if self._session_context:
                await self._session_context.__aexit__(None, None, None)
            if self._stdio_context:
                await self._stdio_context.__aexit__(None, None, None)
        except Exception as e:
            print(f"断开连接时出错: {e}")
        finally:
            self.session = None
    
    async def list_tools(self):
        """获取 tools 列表"""
        response = await self.session.list_tools()
        self._tools = [
            {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": tool.inputSchema,
            }
            for tool in response.tools
        ]
        return self._tools
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]):
        """调用 tool"""
        result = await self.session.call_tool(tool_name, arguments)
        
        content_parts = []
        is_error = result.isError if hasattr(result, 'isError') else False
        
        for content in result.content:
            if hasattr(content, 'text'):
                content_parts.append(content.text)
            elif hasattr(content, 'data'):
                content_parts.append(str(content.data))
            else:
                content_parts.append(str(content))
        
        return {
            "success": not is_error,
            "content": "\n".join(content_parts),
            "is_error": is_error,
        }


# ==================== 测试函数 ====================

async def test_filesystem():
    """测试 Filesystem MCP Server"""
    print("\n" + "="*60)
    print("测试: Filesystem MCP Server")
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
            print(f"\n获取到 {len(tools)} 个 tools:")
            for tool in tools:
                print(f"  - {tool['name']}: {tool['description'][:60]}...")
            
            # 测试 read_directory
            print("\n调用 read_directory('/tmp')...")
            result = await client.call_tool("read_directory", {"path": "/tmp"})
            print(f"成功: {result['success']}")
            print(f"结果:\n{result['content'][:500]}")
            
            return True
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_gdrive():
    """测试 Google Drive MCP Server"""
    print("\n" + "="*60)
    print("测试: Google Drive MCP Server")
    print("="*60)
    
    config = MCPServerConfig(
        name="gdrive",
        transport="stdio",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-gdrive"],
    )
    
    try:
        async with MCPClient(config) as client:
            tools = await client.list_tools()
            print(f"\n获取到 {len(tools)} 个 tools:")
            for tool in tools:
                print(f"  - {tool['name']}: {tool['description'][:60]}...")
            
            # 测试搜索
            print("\n调用 search('test')...")
            result = await client.call_tool("search", {"query": "test"})
            print(f"成功: {result['success']}")
            print(f"结果:\n{result['content'][:500]}")
            
            return True
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    print("="*60)
    print("MCP 独立测试")
    print("="*60)
    
    # 检查 mcp 包是否安装
    try:
        import mcp
        print(f"✓ mcp 包已安装: {mcp.__version__ if hasattr(mcp, '__version__') else 'unknown'}")
    except ImportError:
        print("✗ mcp 包未安装，请运行: pip install mcp")
        return
    
    # 检查 npx 是否可用
    import subprocess
    try:
        result = subprocess.run(["npx", "--version"], capture_output=True, text=True)
        print(f"✓ npx 可用: {result.stdout.strip()}")
    except FileNotFoundError:
        print("✗ npx 未安装，请安装 Node.js")
        return
    
    # 测试 filesystem
    fs_ok = await test_filesystem()
    
    # 测试 gdrive (可选)
    # gdrive_ok = await test_gdrive()
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)


if __name__ == "__main__":
    asyncio.run(main())
