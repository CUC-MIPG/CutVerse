"""
MCP Node - Model Context Protocol 节点

支持连接任意标准 MCP Server，执行多步 tool 调用。

使用方式：
    1. 在 graph 中配置 mcp 类型节点
    2. 指定 mcp_server 配置（stdio/sse/http）
    3. 框架会自动调用 MCPNodeAdapter

示例节点配置：
    {
        "id": "mcp_node_1",
        "type": "mcp",
        "data": {
            "title": "文件操作",
            "description": "读取 /tmp 目录下的所有 txt 文件",
            "mcp_server": {
                "name": "filesystem",
                "transport": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
            },
            "max_steps": 10
        }
    }

支持的 MCP Server 类型：
    - stdio: 本地进程（如 npx 启动的 server）
    - sse: Server-Sent Events（远程）
    - http: Streamable HTTP（远程）
"""

from .client import MCPClient, MCPServerConfig, MCPTool, create_mcp_client
from .handler import MCPNodeHandler, MCPExecutionResult, MCPExecutionStep
from .adapter import MCPNodeAdapter

__all__ = [
    # Client
    "MCPClient",
    "MCPServerConfig",
    "MCPTool",
    "create_mcp_client",
    # Handler
    "MCPNodeHandler",
    "MCPExecutionResult",
    "MCPExecutionStep",
    # Adapter
    "MCPNodeAdapter",
]
