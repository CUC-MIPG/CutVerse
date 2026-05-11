"""
MCP Node Handler - 核心处理逻辑

支持多步 tool 调用循环：
1. LLM 决定调用哪个 tool
2. 执行 tool
3. 将结果反馈给 LLM
4. 重复直到 LLM 认为任务完成

使用方式：
    handler = MCPNodeHandler(config)
    result = await handler.execute(task, mcp_server_config)
"""

from __future__ import annotations

import json
from typing import Dict, Any, List, Optional, AsyncGenerator
from dataclasses import dataclass, field

from .client import MCPClient, MCPServerConfig
from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.utils.llm_client import (
    VLMClient,
    LLMConfig,
)
from useit_ai_run.utils.logger_utils import LoggerUtils


logger = LoggerUtils(component_name="MCPNodeHandler")


# ==================== Prompt 模板 ====================

SYSTEM_PROMPT = """You are an AI assistant that can use MCP (Model Context Protocol) tools to complete tasks.

Available MCP Tools:
{tools_description}

Instructions:
1. Analyze the user's task
2. Decide which tool(s) to use
3. Call tools one at a time using the tool_call format
4. After receiving tool results, decide if you need more tool calls or if the task is complete
5. When the task is complete, provide a final summary

IMPORTANT:
- Call ONE tool at a time
- Wait for the tool result before deciding the next action
- When the task is complete, respond WITHOUT any tool calls and provide a summary
"""

USER_PROMPT = """Task: {task}

{history_section}

Based on the task and any previous tool results, decide your next action.
If you need to use a tool, make a tool call.
If the task is complete, provide a final summary without any tool calls."""


# ==================== 数据模型 ====================

@dataclass
class MCPExecutionStep:
    """单步执行记录"""
    step_number: int
    tool_name: str
    tool_args: Dict[str, Any]
    tool_result: str
    success: bool


@dataclass
class MCPExecutionResult:
    """执行结果"""
    success: bool
    final_response: str
    steps: List[MCPExecutionStep] = field(default_factory=list)
    total_steps: int = 0
    token_usage: Dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "final_response": self.final_response,
            "steps": [
                {
                    "step": s.step_number,
                    "tool_name": s.tool_name,
                    "tool_args": s.tool_args,
                    "tool_result": s.tool_result[:500] + "..." if len(s.tool_result) > 500 else s.tool_result,
                    "success": s.success,
                }
                for s in self.steps
            ],
            "total_steps": self.total_steps,
            "token_usage": self.token_usage,
            "error": self.error,
        }


# ==================== Handler ====================

class MCPNodeHandler:
    """
    MCP Node Handler
    
    核心逻辑：LLM + MCP tool 调用循环
    """
    
    def __init__(
        self,
        model: str = "gpt-4o",
        api_keys: Optional[Dict[str, str]] = None,
        max_steps: int = 10,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        log_dir: Optional[str] = None,
    ):
        self.model = model
        self.api_keys = api_keys or {}
        self.max_steps = max_steps
        self.log_dir = log_dir
        
        # 初始化 LLM 客户端
        config = LLMConfig(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            role="mcp_handler",
        )
        self.llm = VLMClient(config=config, api_keys=api_keys, logger=logger)
    
    async def execute(
        self,
        task: str,
        mcp_server_config: Dict[str, Any],
        context: str = "",
    ) -> MCPExecutionResult:
        """
        执行 MCP 任务
        
        Args:
            task: 任务描述
            mcp_server_config: MCP Server 配置
            context: 额外上下文（如历史记录）
            
        Returns:
            MCPExecutionResult
        """
        # 创建 MCP Client
        server_config = MCPServerConfig.from_dict(
            name=mcp_server_config.get("name", "default"),
            config=mcp_server_config,
        )
        
        steps: List[MCPExecutionStep] = []
        token_usage: Dict[str, int] = {}
        
        try:
            async with MCPClient(server_config) as client:
                # 获取 tools
                await client.list_tools()
                tools = client.get_tools_for_llm()
                
                if not tools:
                    return MCPExecutionResult(
                        success=False,
                        final_response="",
                        error="MCP Server 没有提供任何 tools",
                    )
                
                # 构建 system prompt
                tools_desc = self._format_tools_description(tools)
                system_prompt = SYSTEM_PROMPT.format(tools_description=tools_desc)
                
                # 执行循环
                history: List[Dict[str, str]] = []
                step_count = 0
                
                while step_count < self.max_steps:
                    step_count += 1
                    
                    # 构建 user prompt
                    history_section = self._format_history(history)
                    user_prompt = USER_PROMPT.format(
                        task=task,
                        history_section=history_section,
                    )
                    
                    if context:
                        user_prompt = f"Context:\n{context}\n\n{user_prompt}"
                    
                    # 调用 LLM（带 tool calling）
                    logger.logger.info(f"Step {step_count}: 调用 LLM")
                    
                    response = await self.llm.call_with_tools(
                        prompt=user_prompt,
                        tools=tools,
                        system_prompt=system_prompt,
                        tool_choice="auto",
                        log_dir=self.log_dir,
                    )
                    
                    # 累计 token 使用
                    for model_name, tokens in response.get("token_usage", {}).items():
                        token_usage[model_name] = token_usage.get(model_name, 0) + tokens
                    
                    # 检查是否有 tool call
                    if not response.get("has_tool_calls"):
                        # 没有 tool call，任务完成
                        logger.logger.info(f"任务完成，共 {step_count} 步")
                        return MCPExecutionResult(
                            success=True,
                            final_response=response.get("content", ""),
                            steps=steps,
                            total_steps=step_count,
                            token_usage=token_usage,
                        )
                    
                    # 执行 tool call
                    tool_calls = response.get("tool_calls", [])
                    for tool_call in tool_calls:
                        tool_name = tool_call.get("name", "")
                        tool_args = tool_call.get("args", {})
                        
                        logger.logger.info(f"Step {step_count}: 调用 tool {tool_name}")
                        
                        # 调用 MCP tool
                        result = await client.call_tool(tool_name, tool_args)
                        
                        # 记录步骤
                        step = MCPExecutionStep(
                            step_number=step_count,
                            tool_name=tool_name,
                            tool_args=tool_args,
                            tool_result=result["content"],
                            success=result["success"],
                        )
                        steps.append(step)
                        
                        # 添加到历史
                        history.append({
                            "role": "assistant",
                            "content": f"Tool call: {tool_name}({json.dumps(tool_args)})",
                        })
                        history.append({
                            "role": "tool",
                            "content": f"Result: {result['content']}",
                        })
                
                # 超过最大步数
                logger.logger.warning(f"达到最大步数限制: {self.max_steps}")
                return MCPExecutionResult(
                    success=False,
                    final_response="",
                    steps=steps,
                    total_steps=step_count,
                    token_usage=token_usage,
                    error=f"达到最大步数限制 ({self.max_steps})",
                )
                
        except Exception as e:
            logger.logger.error(f"MCP 执行失败: {e}", exc_info=True)
            return MCPExecutionResult(
                success=False,
                final_response="",
                steps=steps,
                total_steps=len(steps),
                token_usage=token_usage,
                error=str(e),
            )
    
    async def execute_streaming(
        self,
        task: str,
        mcp_server_config: Dict[str, Any],
        context: str = "",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式执行 MCP 任务
        
        Yields:
            - {"type": "step_start", "step": int, "tool_name": str, "tool_args": dict}
            - {"type": "step_result", "step": int, "tool_name": str, "result": str, "success": bool}
            - {"type": "thinking", "content": str}
            - {"type": "complete", "result": MCPExecutionResult.to_dict()}
            - {"type": "error", "message": str}
        """
        server_config = MCPServerConfig.from_dict(
            name=mcp_server_config.get("name", "default"),
            config=mcp_server_config,
        )
        
        steps: List[MCPExecutionStep] = []
        token_usage: Dict[str, int] = {}
        
        try:
            async with MCPClient(server_config) as client:
                await client.list_tools()
                tools = client.get_tools_for_llm()
                
                if not tools:
                    yield {"type": "error", "message": "MCP Server 没有提供任何 tools"}
                    return
                
                tools_desc = self._format_tools_description(tools)
                system_prompt = SYSTEM_PROMPT.format(tools_description=tools_desc)
                
                history: List[Dict[str, str]] = []
                step_count = 0
                
                while step_count < self.max_steps:
                    step_count += 1
                    
                    history_section = self._format_history(history)
                    user_prompt = USER_PROMPT.format(
                        task=task,
                        history_section=history_section,
                    )
                    
                    if context:
                        user_prompt = f"Context:\n{context}\n\n{user_prompt}"
                    
                    # 调用 LLM
                    response = await self.llm.call_with_tools(
                        prompt=user_prompt,
                        tools=tools,
                        system_prompt=system_prompt,
                        tool_choice="auto",
                        log_dir=self.log_dir,
                    )
                    
                    for model_name, tokens in response.get("token_usage", {}).items():
                        token_usage[model_name] = token_usage.get(model_name, 0) + tokens
                    
                    if not response.get("has_tool_calls"):
                        # 完成
                        result = MCPExecutionResult(
                            success=True,
                            final_response=response.get("content", ""),
                            steps=steps,
                            total_steps=step_count,
                            token_usage=token_usage,
                        )
                        yield {"type": "complete", "result": result.to_dict()}
                        return
                    
                    # 执行 tool calls
                    for tool_call in response.get("tool_calls", []):
                        tool_name = tool_call.get("name", "")
                        tool_args = tool_call.get("args", {})
                        
                        yield {
                            "type": "step_start",
                            "step": step_count,
                            "tool_name": tool_name,
                            "tool_args": tool_args,
                        }
                        
                        result = await client.call_tool(tool_name, tool_args)
                        
                        step = MCPExecutionStep(
                            step_number=step_count,
                            tool_name=tool_name,
                            tool_args=tool_args,
                            tool_result=result["content"],
                            success=result["success"],
                        )
                        steps.append(step)
                        
                        yield {
                            "type": "step_result",
                            "step": step_count,
                            "tool_name": tool_name,
                            "result": result["content"][:1000],  # 截断长结果
                            "success": result["success"],
                        }
                        
                        history.append({
                            "role": "assistant",
                            "content": f"Tool call: {tool_name}({json.dumps(tool_args)})",
                        })
                        history.append({
                            "role": "tool",
                            "content": f"Result: {result['content']}",
                        })
                
                # 超过最大步数
                result = MCPExecutionResult(
                    success=False,
                    final_response="",
                    steps=steps,
                    total_steps=step_count,
                    token_usage=token_usage,
                    error=f"达到最大步数限制 ({self.max_steps})",
                )
                yield {"type": "complete", "result": result.to_dict()}
                
        except Exception as e:
            logger.logger.error(f"MCP 执行失败: {e}", exc_info=True)
            yield {"type": "error", "message": str(e)}
    
    def _format_tools_description(self, tools: List[Dict[str, Any]]) -> str:
        """格式化 tools 描述"""
        lines = []
        for i, tool in enumerate(tools, 1):
            name = tool.get("name", "unknown")
            desc = tool.get("description", "No description")
            params = tool.get("parameters", {})
            
            lines.append(f"{i}. {name}")
            lines.append(f"   Description: {desc}")
            
            # 简化参数描述
            properties = params.get("properties", {})
            required = params.get("required", [])
            if properties:
                param_strs = []
                for param_name, param_info in properties.items():
                    param_type = param_info.get("type", "any")
                    is_required = param_name in required
                    req_str = " (required)" if is_required else ""
                    param_strs.append(f"{param_name}: {param_type}{req_str}")
                lines.append(f"   Parameters: {', '.join(param_strs)}")
            
            lines.append("")
        
        return "\n".join(lines)
    
    def _format_history(self, history: List[Dict[str, str]]) -> str:
        """格式化历史记录"""
        if not history:
            return "No previous actions."
        
        lines = ["Previous actions:"]
        for item in history:
            role = item.get("role", "unknown")
            content = item.get("content", "")
            # 截断长内容
            if len(content) > 500:
                content = content[:500] + "..."
            lines.append(f"[{role}] {content}")
        
        return "\n".join(lines)
