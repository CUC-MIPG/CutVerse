"""
MCP Client - 标准 MCP SDK 客户端封装

支持连接任意标准 MCP Server（stdio/SSE/HTTP）。

使用方式：
    async with MCPClient(config) as client:
        tools = await client.list_tools()
        result = await client.call_tool("tool_name", {"arg": "value"})
"""

from __future__ import annotations

import os
import asyncio
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from useit_ai_run.utils.logger_utils import LoggerUtils


logger = LoggerUtils(component_name="MCPClient")


@dataclass
class MCPServerConfig:
    """MCP Server 配置"""
    name: str
    transport: str = "stdio"  # "stdio" | "sse" | "http"
    
    # stdio 配置
    command: str = ""
    args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    
    # SSE/HTTP 配置
    url: str = ""
    
    @classmethod
    def from_dict(cls, name: str, config: Dict[str, Any]) -> "MCPServerConfig":
        """从字典创建配置"""
        return cls(
            name=name,
            transport=config.get("transport", "stdio"),
            command=config.get("command", ""),
            args=config.get("args", []),
            env=config.get("env", {}),
            url=config.get("url", ""),
        )


@dataclass
class MCPTool:
    """MCP Tool 定义"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    
    def to_llm_tool_format(self) -> Dict[str, Any]:
        """
        转换为 LLM tool calling 格式
        
        Returns:
            OpenAI/Anthropic 兼容的 tool 定义
        """
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.input_schema,
        }


class MCPClient:
    """
    MCP Client - 连接和调用 MCP Server
    
    支持：
    - stdio 传输（本地进程）
    - SSE 传输（远程服务器）
    - HTTP 传输（远程服务器）
    
    使用方式：
        config = MCPServerConfig(
            name="filesystem",
            transport="stdio",
            command="npx",
            args=["-y", "@modelcontextprotocol/server-filesystem", "/tmp"],
        )
        
        async with MCPClient(config) as client:
            tools = await client.list_tools()
            result = await client.call_tool("read_file", {"path": "/tmp/test.txt"})
    """
    
    def __init__(self, config: MCPServerConfig):
        self.config = config
        self.session: Optional[ClientSession] = None
        self._tools: Optional[List[MCPTool]] = None
        self._read_stream = None
        self._write_stream = None
        self._stdio_context = None
        self._session_context = None
    
    async def __aenter__(self) -> "MCPClient":
        """异步上下文管理器入口"""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器退出"""
        await self.disconnect()
    
    async def connect(self):
        """连接到 MCP Server"""
        if self.config.transport == "stdio":
            await self._connect_stdio()
        elif self.config.transport == "sse":
            await self._connect_sse()
        elif self.config.transport == "http":
            await self._connect_http()
        else:
            raise ValueError(f"不支持的传输类型: {self.config.transport}")
        
        logger.logger.info(f"已连接到 MCP Server: {self.config.name}")
    
    async def _connect_stdio(self):
        """连接 stdio 类型的 MCP Server"""
        # 处理环境变量
        env = os.environ.copy()
        for key, value in self.config.env.items():
            # 支持 ${VAR} 格式的环境变量引用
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
        
        # 手动管理上下文（因为我们需要保持连接）
        self._stdio_context = stdio_client(server_params)
        self._read_stream, self._write_stream = await self._stdio_context.__aenter__()
        
        self._session_context = ClientSession(self._read_stream, self._write_stream)
        self.session = await self._session_context.__aenter__()
        
        # 初始化会话
        await self.session.initialize()
        
        logger.logger.info(
            f"stdio 连接成功: {self.config.command} {' '.join(self.config.args)}"
        )
    
    async def _connect_sse(self):
        """连接 SSE 类型的 MCP Server"""
        from mcp.client.sse import sse_client
        
        self._stdio_context = sse_client(self.config.url)
        self._read_stream, self._write_stream = await self._stdio_context.__aenter__()
        
        self._session_context = ClientSession(self._read_stream, self._write_stream)
        self.session = await self._session_context.__aenter__()
        
        await self.session.initialize()
        
        logger.logger.info(f"SSE 连接成功: {self.config.url}")
    
    async def _connect_http(self):
        """连接 HTTP 类型的 MCP Server（Streamable HTTP）"""
        from mcp.client.streamable_http import streamablehttp_client
        
        self._stdio_context = streamablehttp_client(self.config.url)
        self._read_stream, self._write_stream = await self._stdio_context.__aenter__()
        
        self._session_context = ClientSession(self._read_stream, self._write_stream)
        self.session = await self._session_context.__aenter__()
        
        await self.session.initialize()
        
        logger.logger.info(f"HTTP 连接成功: {self.config.url}")
    
    async def disconnect(self):
        """断开连接"""
        try:
            if self._session_context:
                await self._session_context.__aexit__(None, None, None)
            if self._stdio_context:
                await self._stdio_context.__aexit__(None, None, None)
        except Exception as e:
            logger.logger.warning(f"断开连接时出错: {e}")
        finally:
            self.session = None
            self._tools = None
            self._read_stream = None
            self._write_stream = None
            self._stdio_context = None
            self._session_context = None
        
        logger.logger.info(f"已断开 MCP Server: {self.config.name}")
    
    async def list_tools(self, force_refresh: bool = False) -> List[MCPTool]:
        """
        获取可用的 tools 列表
        
        Args:
            force_refresh: 是否强制刷新（默认使用缓存）
            
        Returns:
            MCPTool 列表
        """
        if not self.session:
            raise RuntimeError("未连接到 MCP Server")
        
        if self._tools is not None and not force_refresh:
            return self._tools
        
        response = await self.session.list_tools()
        
        self._tools = [
            MCPTool(
                name=tool.name,
                description=tool.description or "",
                input_schema=tool.inputSchema,
            )
            for tool in response.tools
        ]
        
        logger.logger.info(
            f"获取到 {len(self._tools)} 个 tools: {[t.name for t in self._tools]}"
        )
        
        return self._tools
    
    def get_tools_for_llm(self) -> List[Dict[str, Any]]:
        """
        获取 LLM tool calling 格式的 tools
        
        Returns:
            OpenAI/Anthropic 兼容的 tools 列表
        """
        if not self._tools:
            raise RuntimeError("请先调用 list_tools()")
        
        return [tool.to_llm_tool_format() for tool in self._tools]
    
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        调用 MCP tool
        
        Args:
            tool_name: tool 名称
            arguments: tool 参数
            
        Returns:
            {
                "success": bool,
                "content": str,  # tool 返回的内容
                "is_error": bool,
                "raw_result": Any,  # 原始返回值
            }
        """
        if not self.session:
            raise RuntimeError("未连接到 MCP Server")
        
        logger.logger.info(f"调用 tool: {tool_name}, 参数: {arguments}")
        
        try:
            result = await self.session.call_tool(tool_name, arguments)
            
            # 解析结果
            content_parts = []
            is_error = result.isError if hasattr(result, 'isError') else False
            
            for content in result.content:
                if hasattr(content, 'text'):
                    content_parts.append(content.text)
                elif hasattr(content, 'data'):
                    content_parts.append(str(content.data))
                else:
                    content_parts.append(str(content))
            
            content_str = "\n".join(content_parts)
            
            logger.logger.info(
                f"tool {tool_name} 返回: success={not is_error}, "
                f"content_length={len(content_str)}"
            )
            
            return {
                "success": not is_error,
                "content": content_str,
                "is_error": is_error,
                "raw_result": result,
            }
            
        except Exception as e:
            logger.logger.error(f"调用 tool {tool_name} 失败: {e}")
            return {
                "success": False,
                "content": f"Error: {str(e)}",
                "is_error": True,
                "raw_result": None,
            }


# ==================== 便捷函数 ====================

async def create_mcp_client(config: Dict[str, Any]) -> MCPClient:
    """
    创建并连接 MCP Client
    
    Args:
        config: 配置字典，格式：
            {
                "name": "server_name",
                "transport": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-xxx"],
                "env": {"API_KEY": "${ENV_VAR}"}
            }
    
    Returns:
        已连接的 MCPClient
    """
    server_config = MCPServerConfig.from_dict(
        name=config.get("name", "default"),
        config=config,
    )
    client = MCPClient(server_config)
    await client.connect()
    return client
