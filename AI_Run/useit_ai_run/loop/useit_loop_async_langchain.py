"""
基于 LangChain 的异步流式版本的 useit_loop

基于原有 useit_loop.py 架构，保持相同的分 type 处理方式。
在 GUI milestone 节点时使用 LangChain 流式传输，其他节点类型保持原有逻辑。

支持:
- 保持原有的节点类型分发架构
- GUI milestone 节点使用 LangChain Planner 流式输出
- GUI milestone 节点使用 LangChain Actor 流式输出  
- 实时返回思考过程、token 统计和 action
- 新CUA事件格式 (cua_start/delta/update/end)
"""

import os
import uuid
from typing import Dict, List, Optional, Any, AsyncGenerator, TypedDict

from useit_ai_run.node_handler.functional_nodes.computer_use.gui.ui_parser import GUIParser
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.teachmode_actor_async import TeachmodeActorAsync

from useit_ai_run.workflow_management import (
    FlowProcessor,
    FUNCTIONAL_NODE_TYPES,
    FLOW_CONTROL_NODE_TYPES,
    TOOL_NODE_TYPES,
    COMPUTER_USE_NODE_TYPE,
    MCP_NODE_TYPES,
    # 新的节点类型常量
    COMPUTER_USE_GUI_NODE_TYPE,
    COMPUTER_USE_EXCEL_NODE_TYPE,
    COMPUTER_USE_AUTOCAD_NODE_TYPE,
    COMPUTER_USE_WORD_NODE_TYPE,
    COMPUTER_USE_NODE_TYPES,
    # 工具函数
    is_computer_use_node,
)

from useit_ai_run.loop.node_inference import (
    flow_control_node_inference,
    functional_node_inference,
    mcp_node_inference,
    tool_execution_node_inference,
)

# 新架构的 Handlers（统一的入口函数）
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.handler import (
    handle_node_streaming as handle_gui_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.excel.handler import (
    handle_node_streaming as handle_excel_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.autocad.handler import (
    handle_node_streaming as handle_autocad_node_streaming
)
from useit_ai_run.node_handler.functional_nodes.computer_use.word.handler import (
    handle_node_streaming as handle_word_node_streaming
)

from useit_ai_run.utils.logger_utils import LoggerUtils

app_logger = LoggerUtils(component_name="UseItLoopAsyncLangChain")


class UseItLoopStandardRtn(TypedDict, total=False):
    action: Dict[str, Any]
    plan_details: Dict[str, Any]
    processed_node_id: Optional[str]
    processed_node_type: str
    node_type: str
    step_id_in_gui_node: Optional[str]
    is_node_completed: bool
    is_workflow_completed: bool
    workflow_id: str
    next_node_id_to_process: Optional[str]
    action_summary: str
    node_completion_summary: Optional[str]
    handler_outcome: Dict[str, Any]
    error_message: str
    token_usage: Dict[str, int]
    timing_usage: Dict[str, float]


def get_default_useit_loop_rtn(workflow_id: str = "unknown") -> UseItLoopStandardRtn:
    return {
        "action": {"type": "action", "message": "Default action"},
        "plan_details": {},
        "processed_node_id": None,
        "processed_node_type": "undefined",
        "node_type": "undefined",
        "step_id_in_gui_node": None,
        "is_node_completed": False,
        "is_workflow_completed": False,
        "workflow_id": workflow_id,
        "next_node_id_to_process": None,
        "action_summary": "",
        "node_completion_summary": None,
        "handler_outcome": {},
        "error_message": None,
        "token_usage": {},
        "timing_usage": {},
    }


def get_default_useit_loop_rtn_error(workflow_id: str = "unknown") -> UseItLoopStandardRtn:
    return {
        "action": {"type": "error", "message": "UseIt loop error"},
        "plan_details": {},
        "processed_node_id": None,
        "processed_node_type": "error",
        "node_type": "error",
        "step_id_in_gui_node": None,
        "is_node_completed": False,
        "is_workflow_completed": False,
        "workflow_id": workflow_id,
        "next_node_id_to_process": None,
        "action_summary": "",
        "node_completion_summary": None,
        "handler_outcome": {},
        "error_message": None,
        "token_usage": {},
        "timing_usage": {},
    }


async def useit_loop_async_langchain(
    # agent components
    flow_processor: FlowProcessor,
    gui_parser: GUIParser,
    teachmode_actor_async: TeachmodeActorAsync,
    # required parameters
    query: str,
    task_id: str,
    screenshot: str,
    screenshot_path: str,
    uia_data: Dict,
    action_history: Dict[str, List[str]],
    # optional parameters with defaults
    planner_model: str = "gpt-4o-mini",
    planner_api_keys: Optional[Dict] = None,
    actor_model: str = "oai-operator",
    log_folder: str = "./logs",
    history_md: Optional[str] = None,
    icon_scale_factor: str = "1.0x",
    vm_id: str = "UseIt-Dev-VM",
    use_langchain_planners: bool = True,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    基于 LangChain 的异步流式版本的 useit_loop
    保持与原有 useit_loop.py 相同的节点类型处理架构
    """
    
    try:
        # Step 0: Initialize
        std_rtn = get_default_useit_loop_rtn(flow_processor.workflow_id)
        
        # Step 1: Get current active node from the flow processor
        active_node_id, current_node_dict, current_node_state = flow_processor.get_active_node_details()
        
        # Step 1.1: If no active node, start procedure
        if not active_node_id:
            app_logger.logger.info(f"No active node in FlowProcessor for procedure '{task_id}', attempting to start procedure.")
            active_node_id, current_node_dict = flow_processor.start_procedure()
            if active_node_id and current_node_dict:
                _, _, current_node_state = flow_processor.get_active_node_details()
            else:
                error_msg = f"Procedure '{task_id}' could not be started or no valid start node found."
                app_logger.logger.error(f"Error: {error_msg}")
                yield {
                    "type": "error",
                    "content": error_msg
                }
                return

        current_node_type = current_node_dict.get('type')

        # Step 2: Process node based on its type
        # Step 2.1: Computer Use 节点（根据具体的 node_type 分发到对应 handler）
        if is_computer_use_node(current_node_type):
            app_logger.logger.info(f"[useit_loop] Processing Computer Use node: {active_node_id}, type: {current_node_type}")

            # 统一的参数字典（所有 Computer Use handler 共享）
            common_params = {
                "flow_processor": flow_processor,
                "active_node_id": active_node_id,
                "current_node_dict": current_node_dict,
                "current_node_state": current_node_state,
                "query": query,
                "task_id": task_id,
                "screenshot_path": screenshot_path,
                "action_history": action_history,
                "log_folder": log_folder,
                "history_md": history_md,
            }

            # 根据节点类型分发到对应的 handler
            handler_func = None

            if current_node_type == COMPUTER_USE_GUI_NODE_TYPE:
                app_logger.logger.info(f"[useit_loop] Dispatching to GUI handler")
                handler_func = handle_gui_node_streaming
                handler_params = {
                    **common_params,
                    "gui_parser": gui_parser,
                    "teachmode_actor_async": teachmode_actor_async,
                    "planner_model": planner_model,
                    "planner_api_keys": planner_api_keys or {},
                    "actor_model": actor_model,
                    "uia_data": uia_data,
                }

            elif current_node_type == COMPUTER_USE_EXCEL_NODE_TYPE:
                app_logger.logger.info(f"[useit_loop] Dispatching to Excel handler")
                handler_func = handle_excel_node_streaming
                handler_params = {
                    **common_params,
                    "planner_model": planner_model,
                    "planner_api_keys": planner_api_keys or {},
                    "uia_data": uia_data,
                }

            elif current_node_type == COMPUTER_USE_AUTOCAD_NODE_TYPE:
                app_logger.logger.info(f"[useit_loop] Dispatching to AutoCAD handler")
                handler_func = handle_autocad_node_streaming
                handler_params = {
                    **common_params,
                    "gui_parser": gui_parser,
                    "teachmode_actor_async": teachmode_actor_async,
                    "planner_model": planner_model,
                    "planner_api_keys": planner_api_keys or {},
                    "actor_model": actor_model,
                    "uia_data": uia_data,
                }

            elif current_node_type == COMPUTER_USE_WORD_NODE_TYPE:
                app_logger.logger.info(f"[useit_loop] Dispatching to Word handler")
                handler_func = handle_word_node_streaming
                handler_params = {
                    **common_params,
                    "planner_model": planner_model,
                    "planner_api_keys": planner_api_keys or {},
                    "uia_data": uia_data,
                }

            else:
                # 旧的 computer-use 节点（向后兼容），根据 action_type 选择 handler
                action_type = current_node_dict.get("data", {}).get("action_type", "gui")
                app_logger.logger.warning(f"[useit_loop] Legacy computer-use node type '{current_node_type}' with action_type '{action_type}'")

                if action_type == "excel":
                    app_logger.logger.info(f"[useit_loop] Dispatching to Excel handler (legacy node)")
                    handler_func = handle_excel_node_streaming
                    handler_params = {
                        **common_params,
                        "planner_model": planner_model,
                        "planner_api_keys": planner_api_keys or {},
                        "uia_data": uia_data,
                    }
                elif action_type == "word":
                    app_logger.logger.info(f"[useit_loop] Dispatching to Word handler (legacy node)")
                    handler_func = handle_word_node_streaming
                    handler_params = {
                        **common_params,
                        "planner_model": planner_model,
                        "planner_api_keys": planner_api_keys or {},
                        "uia_data": uia_data,
                    }
                elif action_type == "autocad":
                    app_logger.logger.info(f"[useit_loop] Dispatching to AutoCAD handler (legacy node)")
                    handler_func = handle_autocad_node_streaming
                    handler_params = {
                        **common_params,
                        "gui_parser": gui_parser,
                        "teachmode_actor_async": teachmode_actor_async,
                        "planner_model": planner_model,
                        "planner_api_keys": planner_api_keys or {},
                        "actor_model": actor_model,
                        "uia_data": uia_data,
                    }
                else:
                    # 默认使用 GUI handler (action_type == "gui" 或其他未知值)
                    app_logger.logger.info(f"[useit_loop] Dispatching to GUI handler (legacy node)")
                    handler_func = handle_gui_node_streaming
                    handler_params = {
                        **common_params,
                        "gui_parser": gui_parser,
                        "teachmode_actor_async": teachmode_actor_async,
                        "planner_model": planner_model,
                        "planner_api_keys": planner_api_keys or {},
                        "actor_model": actor_model,
                        "uia_data": uia_data,
                    }

            # 调用 handler 并处理事件
            async for event in handler_func(**handler_params):
                # 处理节点完成事件，更新流程状态
                if event.get("type") == "node_complete":
                    content = event.get("content", {})
                    handler_result = content.get("vlm_plan", {})

                    is_node_completed = handler_result.get("is_node_completed", False)

                    if is_node_completed:
                        next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                            handler_result=handler_result,
                            ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                        )
                        is_workflow_completed = next_node_id is None
                    else:
                        next_node_id = active_node_id
                        is_workflow_completed = False

                    event["content"]["next_node_id"] = next_node_id
                    event["content"]["is_workflow_completed"] = is_workflow_completed

                    if is_workflow_completed:
                        yield {
                            "type": "workflow_complete",
                            "content": "The workflow finished."
                        }

                yield event
        
        # Step 2.2: flow control nodes (保持原有逻辑)
        elif current_node_type in FLOW_CONTROL_NODE_TYPES:
            app_logger.logger.info(f"[useit_loop_async_langchain] Processing flow control node: {active_node_id}, type: {current_node_type}")

            # 创建传统planners
            from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import FlowLogicPlanner
            vlm_flowlogic_planner = FlowLogicPlanner(
                model=planner_model,
                api_keys=planner_api_keys or {}
            )
            
            node_result = flow_control_node_inference(
                flow_processor=flow_processor,
                vlm_flowlogic_planner=vlm_flowlogic_planner,
                query=query,
                screenshot_path=screenshot_path,
                log_folder=log_folder,
                history_md=history_md,
                active_node_id=active_node_id,
                current_node_dict=current_node_dict,
                current_node_state=current_node_state,
                current_node_type=current_node_type
            )
            
            # 发送流控制完成事件
            yield {
                "type": "flow_control_complete",
                "content": node_result.get("vlm_plan", {})
            }
            
            # 处理流程推进
            if node_result.get("status") != "error":
                handler_result = node_result["vlm_plan"]
                is_node_completed = handler_result.get("is_node_completed", True)

                if is_node_completed:
                    next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                        handler_result=handler_result,
                        ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                    )
                    is_workflow_completed = next_node_id is None

                    yield {
                        "type": "node_complete",
                        "content": {
                            "node_id": active_node_id,
                            "node_type": current_node_type,
                            "next_node_id": next_node_id,
                            "is_node_completed": True,
                            "is_workflow_completed": is_workflow_completed,
                            "vlm_plan": handler_result
                        }
                    }

                    # 如果工作流完成，yield workflow_completed 事件
                    if is_workflow_completed:
                        yield {
                            "type": "workflow_complete",
                            "content": "The workflow finished."
                        }
        
        # Step 2.3: functional nodes (保持原有逻辑)
        elif current_node_type in FUNCTIONAL_NODE_TYPES:
            app_logger.logger.info(f"[useit_loop_async_langchain] Processing functional node: {active_node_id}, type: {current_node_type}")

            from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import FunctionalToolPlanner
            vlm_tool_planner = FunctionalToolPlanner(
                model=planner_model,
                api_keys=planner_api_keys or {}
            )
            
            node_result = functional_node_inference(
                flow_processor=flow_processor,
                planner=vlm_tool_planner,
                query=query,
                screenshot_path=screenshot_path,
                log_folder=log_folder,
                history_md=history_md,
                active_node_id=active_node_id,
                current_node_dict=current_node_dict,
                current_node_state=current_node_state,
                current_node_type=current_node_type,
            )
            
            yield {
                "type": "functional_complete",
                "content": node_result.get("vlm_plan", {})
            }
            
            # 功能节点通常一步完成
            if node_result.get("status") != "error":
                handler_result = node_result["vlm_plan"]
                next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                    handler_result=handler_result,
                    ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                )
                is_workflow_completed = next_node_id is None

                yield {
                    "type": "node_complete",
                    "content": {
                        "node_id": active_node_id,
                        "node_type": current_node_type,
                        "next_node_id": next_node_id,
                        "is_node_completed": True,
                        "is_workflow_completed": is_workflow_completed,
                        "vlm_plan": handler_result
                    }
                }

                # 如果工作流完成，yield workflow_completed 事件
                if is_workflow_completed:
                    yield {
                        "type": "workflow_complete",
                        "content": "The workflow finished."
                    }
        
        # Step 2.4: MCP nodes (保持原有逻辑)
        elif current_node_type in MCP_NODE_TYPES:
            app_logger.logger.info(f"[useit_loop_async_langchain] Processing MCP node: {active_node_id}, type: {current_node_type}")

            from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import FunctionalToolPlanner
            vlm_tool_planner = FunctionalToolPlanner(
                model=planner_model,
                api_keys=planner_api_keys or {}
            )
            
            node_result = mcp_node_inference(
                flow_processor=flow_processor,
                planner=vlm_tool_planner,
                query=query,
                screenshot_path=screenshot_path,
                log_folder=log_folder,
                history_md=history_md,
                active_node_id=active_node_id,
                current_node_dict=current_node_dict,
                current_node_state=current_node_state,
                current_node_type=current_node_type,
                vm_id=vm_id,
                session_id=task_id,
            )
            
            yield {
                "type": "mcp_complete",
                "content": node_result.get("vlm_plan", {})
            }

            if node_result.get("status") != "error":
                handler_result = node_result["vlm_plan"]
                next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                    handler_result=handler_result,
                    ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                )
                is_workflow_completed = next_node_id is None

                yield {
                    "type": "node_complete",
                    "content": {
                        "node_id": active_node_id,
                        "node_type": current_node_type,
                        "next_node_id": next_node_id,
                        "is_node_completed": True,
                        "is_workflow_completed": is_workflow_completed,
                        "vlm_plan": handler_result
                    }
                }

                # 如果工作流完成，yield workflow_completed 事件
                if is_workflow_completed:
                    yield {
                        "type": "workflow_complete",
                        "content": "The workflow finished."
                    }
        
        # Step 2.5: tools (保持原有逻辑)
        elif current_node_type in TOOL_NODE_TYPES:
            app_logger.logger.info(f"[useit_loop_async_langchain] Processing tool node: {active_node_id}, type: {current_node_type}")

            from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import FlowLogicPlanner
            vlm_flowlogic_planner = FlowLogicPlanner(
                model=planner_model,
                api_keys=planner_api_keys or {}
            )
            
            node_result = tool_execution_node_inference(
                flow_processor=flow_processor,
                vlm_flowlogic_planner=vlm_flowlogic_planner,
                query=query,
                screenshot_path=screenshot_path,
                log_folder=log_folder,
                history_md=history_md,
                active_node_id=active_node_id,
                current_node_dict=current_node_dict,
                current_node_state=current_node_state,
                current_node_type=current_node_type,
            )
            
            yield {
                "type": "tool_complete",
                "content": node_result.get("vlm_plan", {})
            }

            if node_result.get("status") != "error":
                handler_result = node_result["vlm_plan"]
                next_node_id, _, _ = flow_processor.process_node_result_and_advance(
                    handler_result=handler_result,
                    ordered_nodes_list=flow_processor.graph_manager.get_ordered_nodes()
                )
                is_workflow_completed = next_node_id is None

                yield {
                    "type": "node_complete",
                    "content": {
                        "node_id": active_node_id,
                        "node_type": current_node_type,
                        "next_node_id": next_node_id,
                        "is_node_completed": True,
                        "is_workflow_completed": is_workflow_completed,
                        "vlm_plan": handler_result
                    }
                }

                # 如果工作流完成，yield workflow_completed 事件
                if is_workflow_completed:
                    yield {
                        "type": "workflow_complete",
                        "content": "The workflow finished."
                    }
        
        # Step 2.x: invalid node type
        else:
            error_msg = f"Invalid node type for UseIt Loop: {current_node_type}"
            app_logger.logger.error(error_msg)
            yield {
                "type": "error",
                "content": error_msg
            }
            return
        
    except Exception as e:
        error_msg = f"useit_loop_async_langchain failed: {str(e)}"
        app_logger.logger.error(error_msg, exc_info=True)
        yield {
            "type": "error",
            "content": error_msg
        }