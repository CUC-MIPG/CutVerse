"""
MCP Node Adapter - V2 接口适配器

将 MCPNodeHandler 适配为框架的 BaseNodeHandlerV2 接口。
"""

from __future__ import annotations

from typing import Dict, Any, List, AsyncGenerator

from useit_ai_run.node_handler.base_v2 import (
    BaseNodeHandlerV2,
    NodeContext,
    NodeCompleteEvent,
    StreamingEvent,
    ErrorEvent,
)
from useit_ai_run.utils.logger_utils import LoggerUtils

from .handler import MCPNodeHandler


logger = LoggerUtils(component_name="MCPNodeAdapter")


class MCPNodeAdapter(BaseNodeHandlerV2):
    """
    MCP 节点适配器
    
    将 MCPNodeHandler 适配为 V2 接口。
    
    节点配置示例（在 graph 中）：
    {
        "id": "mcp_node_1",
        "type": "mcp",
        "data": {
            "title": "文件操作",
            "description": "读取并处理文件",
            "mcp_server": {
                "name": "filesystem",
                "transport": "stdio",
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-filesystem", "/tmp"]
            },
            "max_steps": 10
        }
    }
    """
    
    @classmethod
    def supported_types(cls) -> List[str]:
        return ["mcp"]
    
    async def execute(self, ctx: NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
        """执行 MCP 节点"""
        try:
            node_data = ctx.node_dict.get("data", {})
            
            # 获取任务描述
            task = (
                node_data.get("description") or
                node_data.get("instruction") or
                node_data.get("human_task_query") or
                ctx.query or
                ""
            )
            
            if not task:
                yield ErrorEvent(
                    message="MCP 节点缺少任务描述 (description/instruction)",
                    node_id=ctx.node_id,
                ).to_dict()
                return
            
            # 获取 MCP Server 配置
            mcp_server_config = node_data.get("mcp_server", {})
            
            if not mcp_server_config:
                yield ErrorEvent(
                    message="MCP 节点缺少 mcp_server 配置",
                    node_id=ctx.node_id,
                ).to_dict()
                return
            
            # 获取配置参数
            max_steps = node_data.get("max_steps", 10)
            
            # 创建 Handler
            handler = MCPNodeHandler(
                model=ctx.planner_model,
                api_keys=ctx.planner_api_keys,
                max_steps=max_steps,
                log_dir=ctx.log_folder,
            )
            
            # 获取历史上下文
            history_md = ctx.get_history_md() if hasattr(ctx, 'get_history_md') else ""
            
            # 流式执行
            async for event in handler.execute_streaming(
                task=task,
                mcp_server_config=mcp_server_config,
                context=history_md,
            ):
                event_type = event.get("type", "")
                
                if event_type == "step_start":
                    # 发送步骤开始事件
                    yield StreamingEvent(
                        content=f"[MCP] Step {event['step']}: Calling {event['tool_name']}...",
                        source="mcp",
                    ).to_dict()
                
                elif event_type == "step_result":
                    # 发送步骤结果事件
                    status = "✓" if event["success"] else "✗"
                    yield StreamingEvent(
                        content=f"[MCP] Step {event['step']}: {event['tool_name']} {status}",
                        source="mcp",
                    ).to_dict()
                
                elif event_type == "thinking":
                    yield StreamingEvent(
                        content=event.get("content", ""),
                        source="mcp",
                    ).to_dict()
                
                elif event_type == "complete":
                    result = event.get("result", {})
                    
                    yield NodeCompleteEvent(
                        node_id=ctx.node_id,
                        node_type=ctx.node_type,
                        is_node_completed=result.get("success", False),
                        handler_result=result,
                        action_summary=f"MCP: {result.get('total_steps', 0)} steps",
                        node_completion_summary=result.get("final_response", ""),
                    ).to_dict()
                    return
                
                elif event_type == "error":
                    yield ErrorEvent(
                        message=event.get("message", "Unknown error"),
                        node_id=ctx.node_id,
                    ).to_dict()
                    return
            
        except Exception as e:
            logger.logger.error(f"MCPNodeAdapter error: {e}", exc_info=True)
            yield ErrorEvent(message=str(e), node_id=ctx.node_id).to_dict()
