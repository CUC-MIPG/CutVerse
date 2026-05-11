# TODO: make this into also part of the node handler
"""
Computer Use 节点推理

支持同步和异步流式两种模式：
- computer_use_node_inference: 同步模式
- computer_use_node_inference_streaming: 异步流式模式
"""

import os
import json
import time
import uuid
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, AsyncGenerator

from useit_ai_run.node_handler.functional_nodes.computer_use.gui.ui_parser.gui_parser import GUIParser
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.teachmode_actor import TeachmodeActor
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.teachmode_actor_async import TeachmodeActorAsync
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.teachmode_planner_langchain import TeachModePlannerLangChain as TeachModePlanner
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.real_purpose_generator_langchain import RealPurposeGeneratorLangChain as RealPurposeGenerator
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory
from useit_ai_run.workflow_management.flow_processor import FlowProcessor

from useit_ai_run.utils.visualize_utils import plot_action_vis
from useit_ai_run.utils.logger_utils import LoggerUtils

app_logger = LoggerUtils(component_name="computer_use_node_inference")


def computer_use_node_inference(
    # agent components
    flow_processor: FlowProcessor,
    vlm_gui_planner: TeachModePlanner,
    gui_parser: GUIParser,
    teachmode_actor: TeachmodeActor,
    # parameters from useit_loop
    query: str,
    task_id: str,
    screenshot_path: str,
    uia_data: Dict,
    action_history: Dict[str, List[str]],
    log_folder: str,
    history_md: Optional[str],
    # active node info
    active_node_id: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    current_node_type: str = "computer-use",
    # model
    actor_model: str = "oai-operator",  # ["oai-operator", "claude-computer-use", "uia-ocr-llm", "ui-tars"]
    max_his_len: int = 15,
    max_in_ctx_len: int = 15,
    # our model
    save_action_vis: bool = True,
    icon_scale_factor: str = "1.0x",
) -> Dict:
    """
    Process a computer-use node.
    This involves using the VLM planner to generate a plan, and if the milestone is not complete,
    parsing the GUI and using the actor to generate an action.
    """
    time_start = time.time()
    
    # Check and generate real_purpose if needed
    real_purpose = _ensure_real_purpose(
        flow_processor=flow_processor,
        vlm_gui_planner=vlm_gui_planner,
        current_node_dict=current_node_dict,
        current_node_state=current_node_state,
        active_node_id=active_node_id,
        query=query,
        history_md=history_md,
        log_folder=log_folder,
        screenshot_path=screenshot_path,
        action_history=action_history
    )
    
    # Create a modified node dict with real_purpose for the planner
    node_dict_with_purpose = current_node_dict.copy()
    # 将 real_purpose 赋值到正确的字段：优先 data.instruction，其次 instruction
    if 'data' in node_dict_with_purpose:
        if not isinstance(node_dict_with_purpose['data'], dict):
            node_dict_with_purpose['data'] = {}
        node_dict_with_purpose['data']['instruction'] = real_purpose
    else:
        node_dict_with_purpose['instruction'] = real_purpose
    # 为了向后兼容，也保留 description 字段
    node_dict_with_purpose['description'] = real_purpose
    
    vlm_plan = vlm_gui_planner.generate_gui_plan(
        current_node=node_dict_with_purpose,
        screenshot_path=screenshot_path,
        action_history_list_for_node=action_history.get(active_node_id, []),
        max_history_length=max_his_len,
        max_in_ctx_len=max_in_ctx_len,
        logging_dir=log_folder,
        current_state=current_node_state,
        overall_task_query=query,
        history_md=history_md,
        ordered_nodes=flow_processor.graph_manager.get_ordered_nodes(),
        actor_model=actor_model,
    )
    time_vlm_plan = time.time()
    
    # Get token usage from the planner output
    planner_token_usage = vlm_plan.get('token_usage', {})
    is_node_completed = vlm_plan.get("is_node_completed", False)
    
    # If milestone is complete
    if is_node_completed:

        plan_details_for_response = {
            "milestone_goal": vlm_plan.get('milestone_goal', "Goal not specified."),
            "step_info": "",
            "observation": vlm_plan.get('Observation', "Milestone finished, moving to next step."),
            "reasoning": vlm_plan.get('Reasoning', "The milestone's completion condition was met."),
            "action_from_planner": "Milestone completed. No action required."
        }
        
        # Add summary to result, llm generated summary first
        summary = vlm_plan.get('node_completion_summary', "") if vlm_plan.get('node_completion_summary', "") else node_completion_summary(vlm_plan)
        
        # Store real_purpose in result before clearing it (for history_md display)
        node_state = flow_processor.node_states.get(active_node_id, {})
        stored_real_purpose = node_state.get("real_purpose")
        
        # Clear real_purpose when milestone completes (for loop handling)
        _clear_real_purpose(flow_processor, active_node_id)
            
        time_end = time.time()
        result = {
            "vlm_plan": vlm_plan,
            "plan_details_for_response": plan_details_for_response,
            "action": {"type": "finish_milestone", "message": f"Milestone '{active_node_id}' completed."},
            "result_node_type": current_node_type,
            "node_summary": summary,
            "real_purpose": stored_real_purpose,  # Add real_purpose for history display
            "token_usage": planner_token_usage,  # Add token usage by model
            "status": "success",
            "error_message": None,
        }
        result["timing_usage"] = {
            "planning_time_seconds": time_vlm_plan - time_start,
            "gui_parsing_time_seconds": 0.0,
            "actor_time_seconds": 0.0,
            "total_node_time_seconds": time_end - time_start,
        }
        return result 
    
    # If milestone is not complete, continue to gui parser —> actor
    else:
        vlm_plan_milestone_goal = vlm_plan.get('milestone_goal', "Goal not specified.")
        vlm_plan_observation = vlm_plan.get('Observation', "")
        vlm_plan_reasoning = vlm_plan.get('Reasoning', "")
        vlm_plan_next_action = vlm_plan.get('Action', "")
        vlm_plan_curr_step_expl = vlm_plan.get('Current Step Reason', "")
        
        # uia parsing
        if actor_model == "uia-ocr-llm":
            vlm_plan_curr_step_icon = vlm_plan.get('Current Step Icon')
            parsed_gui = gui_parser(
                scaleFactor=icon_scale_factor,
                uia_data=uia_data,
                screenshot_path=screenshot_path,
                icon_query=vlm_plan_curr_step_icon,
                logging_dir=log_folder,
            )
            formatted_gui_str = gui_parser.format_parsed_gui(parsed_gui)
            # Log parsed GUI
            parsed_gui_path = os.path.join(log_folder, f"actor_parsed_gui_tid_{task_id}_node_{active_node_id}.json")
            with open(parsed_gui_path, "w") as f:
                json.dump(parsed_gui, f, ensure_ascii=False, indent=4)
        else:
            formatted_gui_str = ""
        
        time_parsed_gui = time.time()
        
        # intra planner-actor: vlm_plan -> instruction
        # TODO: improve this!
        simple_planner_instruction = vlm_plan_reasoning + " " + vlm_plan_next_action
        
        # call actor (CUA 格式)
        actor_result = teachmode_actor(
            model=actor_model,
            instruction=simple_planner_instruction,
            formatted_gui=formatted_gui_str,
            screenshot_path=screenshot_path,
            logging_dir=log_folder,
        )

        # 提取字段 (CUA 格式返回字典)
        action = actor_result["action"]  # CUA 格式的 action
        action_summary_from_actor = actor_result["action_summary"]
        is_task_completed = actor_result["complete_flag"]
        actor_token_usage = actor_result["token_usage"]

        # both planner and actor may set is_node_completed to True
        vlm_plan['is_node_completed'] = is_task_completed or vlm_plan.get('is_node_completed', False)
        
        time_action = time.time()
        
        # Log action
        action_log_filename = f"action_{actor_model}_tid_{task_id}_node_{active_node_id}.json"
        action_path = os.path.join(log_folder, action_log_filename)
        with open(action_path, "w") as f:
            json.dump(action, f, ensure_ascii=False, indent=4)
        
        if save_action_vis:
            action_vis_filename = f"action_{actor_model}_tid_{task_id}_node_{active_node_id}.png"
            action_vis_path = os.path.join(log_folder, action_vis_filename)
            plot_action_vis(action, screenshot_path, action_vis_path)
        
        plan_details_for_response = {
            "milestone_goal": vlm_plan_milestone_goal,
            "step_info": vlm_plan_curr_step_expl,
            "observation": vlm_plan_observation,
            "reasoning": vlm_plan_reasoning,
            "action_from_planner": vlm_plan_next_action
        }
        
        # Add summary to result
        summary = node_step_completion_summary(vlm_plan, action)
        
        # Aggregate token usage from planner and actor
        combined_token_usage = planner_token_usage.copy()
        for model, tokens in actor_token_usage.items():
            if model in combined_token_usage:
                combined_token_usage[model] += tokens
            else:
                combined_token_usage[model] = tokens
        
        time_end = time.time()

        # Logging performance
        app_logger.logger.info(f"[infer_node_computer_use] (task_id: {task_id}, node_id: {active_node_id[:4]})")
        app_logger.logger.info(f"Planning generation time: {time_vlm_plan - time_start:.2f} secs")
        app_logger.logger.info(f"GUI parsing time: {time_parsed_gui - time_vlm_plan:.2f} secs")
        app_logger.logger.info(f"Actor action generation time: {time_action - time_parsed_gui:.2f} secs")
        app_logger.logger.info(f"Total node processing time: {time_end - time_start:.2f} secs")
        
        app_logger.log_json(
            {
                "Planning generation time": f"{time_vlm_plan - time_start:.2f} secs",
                "GUI parsing time": f"{time_parsed_gui - time_vlm_plan:.2f} secs",
                "Actor action generation time": f"{time_action - time_parsed_gui:.2f} secs",
                "Total node processing time": f"{time_end - time_start:.2f} secs",
            },
            "app_timing_computer_use_node_inference.json",
            log_folder,
        )
        
        result = {
            "vlm_plan": vlm_plan,
            "plan_details_for_response": plan_details_for_response,
            "action": action,
            "result_node_type": current_node_type,
            "node_summary": summary,
            "token_usage": combined_token_usage,  # Add combined token usage by model
            "status": "success",
            "error_message": None,
        }
        result["timing_usage"] = {
            "planning_time_seconds": time_vlm_plan - time_start,
            "gui_parsing_time_seconds": time_parsed_gui - time_vlm_plan,
            "actor_time_seconds": time_action - time_parsed_gui,
            "total_node_time_seconds": time_end - time_start,
        }

        return result

def node_step_completion_summary(vlm_plan: Dict, action: Dict) -> str:
    """Generate a simple summary for 1 step of a GUI milestone node processing."""
    high_lvl_plan = vlm_plan.get('Action', "")
    return f"Planning: {high_lvl_plan}, Action: {action}"

def node_completion_summary(vlm_plan: Dict) -> str:
    """Generate a summary for a GUI milestone node processing."""
    overall_task_query = vlm_plan.get('milestone_goal', "")
    return f"GUI Milestone objective: '{overall_task_query}' is completed."


def _get_coordinates(action: Dict) -> tuple:
    """Extract x, y coordinates from action supporting multiple formats:
    - {x: 100, y: 200}
    - {coordinate: [100, 200]}
    - {position: [100, 200]}
    """
    # Try direct x, y fields
    if "x" in action and "y" in action:
        return (action["x"], action["y"])
    
    # Try coordinate array
    coord = action.get("coordinate")
    if isinstance(coord, (list, tuple)) and len(coord) >= 2:
        return (coord[0], coord[1])
    
    # Try position array (used by oai_operator_agent)
    pos = action.get("position")
    if isinstance(pos, (list, tuple)) and len(pos) >= 2:
        return (pos[0], pos[1])
    
    return (0, 0)


def _generate_action_title(action: Optional[Dict]) -> str:
    """Generate user-friendly title based on action"""
    if not action:
        return "Completed"
    
    action_type = action.get("type") or action.get("action") or ""
    action_type_lower = action_type.lower()
    
    if action_type_lower in ["click", "double_click"]:
        # Handle different coordinate formats: x/y, coordinate, or position
        x, y = _get_coordinates(action)
        return f"Click ({x}, {y})"
    elif action_type_lower == "type":
        text = action.get("text", "")
        display_text = text[:15] + "..." if len(text) > 15 else text
        return f"Type: {display_text}"
    elif action_type_lower == "key":
        key = action.get("key", "")
        return f"Key: {key}"
    elif action_type_lower == "scroll":
        direction = action.get("direction", "")
        return f"Scroll: {direction}"
    elif action_type_lower == "screenshot":
        return "Screenshot"
    elif action_type_lower == "wait":
        return "Wait"
    elif action_type_lower in ["stop", "finish_milestone"]:
        return "Sub-Task Completed"
    else:
        return f"Action: {action_type}"


def _ensure_real_purpose(
    flow_processor: FlowProcessor,
    vlm_gui_planner: TeachModePlanner,
    current_node_dict: Dict,
    current_node_state: Dict,
    active_node_id: str,
    query: str,
    history_md: Optional[str],
    log_folder: str,
    screenshot_path: str,
    action_history: Dict[str, List[str]]
) -> str:
    """
    Ensure that a real_purpose exists for the computer-use node.
    If not found, generate one using RealPurposeGenerator.
    
    Returns:
        The real purpose string for the milestone
    """
    
    # Check if real_purpose already exists in node_states
    existing_purpose = current_node_state.get('real_purpose')
    if existing_purpose:
        app_logger.logger.info(f"Using existing real_purpose for node {active_node_id}")
        return existing_purpose
    
    app_logger.logger.info(f"Generating new real_purpose for node {active_node_id}")
    
    # Extract loop context if the node is in a loop
    loop_context = None
    if current_node_state.get('loop_id') or current_node_dict.get('parentId'):
        loop_id = current_node_state.get('loop_id') or current_node_dict.get('parentId')
        current_iteration = current_node_state.get('iteration', 0)
        
        # Get loop information from the graph
        if loop_id:
            loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            if loop_node:
                loop_data = loop_node.get('data', {})
                max_iterations = loop_data.get('max_iteration', loop_data.get('max_iterations', 1))
                loop_goal = (
                    loop_data.get('condition') or 
                    loop_data.get('description') or 
                    loop_data.get('title') or
                    loop_node.get('title', '')
                )
                
                # Get iteration plan from flow processor node_states
                iteration_plan = []
                if hasattr(flow_processor, 'node_states') and loop_id in flow_processor.node_states:
                    loop_state = flow_processor.node_states[loop_id]
                    iteration_plan = (
                        loop_state.get("iteration_plan") or 
                        loop_state.get(f"{loop_id}_iteration_plan") or
                        []
                    )
                
                loop_context = {
                    'loop_id': loop_id,
                    'current_iteration': current_iteration,
                    'max_iterations': max_iterations,
                    'loop_goal': loop_goal,
                    'iteration_plan': iteration_plan
                }
    
    # Create RealPurposeGenerator and generate purpose
    try:
        # Get model and API keys from the planner
        purpose_generator = RealPurposeGenerator(
            model=vlm_gui_planner.model,
            api_keys=vlm_gui_planner.api_keys
        )

        # Use asyncio.run to call the async method from sync context
        real_purpose = asyncio.run(purpose_generator.generate_real_purpose(
            current_node=current_node_dict,
            screenshot_path=screenshot_path,
            action_history_list_for_node=action_history.get(active_node_id, []),
            logging_dir=log_folder,
            current_state=current_node_state,
            overall_task_query=query,
            history_md=history_md,
            loop_context=loop_context
        ))

        # Store the generated purpose in node_states
        flow_processor.node_states[active_node_id]['real_purpose'] = real_purpose

        app_logger.logger.info(f"Generated and stored real_purpose for node {active_node_id}")
        return real_purpose

    except Exception as e:
        app_logger.logger.error(f"Failed to generate real_purpose for node {active_node_id}: {e}")
        # Fallback to original description
        original_description = current_node_dict.get('description', 'No description provided.')
        app_logger.logger.info(f"Using fallback description for node {active_node_id}")
        return original_description


def _clear_real_purpose(flow_processor: FlowProcessor, node_id: str) -> None:
    """
    Clear the real_purpose from node_states when milestone completes.
    This is important for loop handling where the same node may be executed multiple times.
    """
    
    if node_id in flow_processor.node_states:
        if 'real_purpose' in flow_processor.node_states[node_id]:
            del flow_processor.node_states[node_id]['real_purpose']
            app_logger.logger.info(f"Cleared real_purpose for completed node {node_id}")
        else:
            app_logger.logger.debug(f"No real_purpose to clear for node {node_id}")
    else:
        app_logger.logger.debug(f"Node {node_id} not found in node_states")


# ==================== 异步流式版本 ====================

async def computer_use_node_inference_streaming(
    flow_processor: FlowProcessor,
    gui_parser: GUIParser,
    teachmode_actor_async: TeachmodeActorAsync,
    planner_model: str,
    planner_api_keys: Dict,
    actor_model: str,
    query: str,
    task_id: str,
    screenshot_path: str,
    uia_data: Dict,
    action_history: Dict[str, List[str]],
    log_folder: str,
    history_md: Optional[str],
    active_node_id: str,
    current_node_dict: Dict,
    current_node_state: Dict,
    current_node_type: str,
    use_langchain_planners: bool = True,
    **kwargs  # 接收额外参数（如 action_type）
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Computer Use 节点的异步流式推理处理
    
    支持流式输出 Planner 思考过程和 Actor 动作生成
    
    Args:
        flow_processor: 流程处理器
        gui_parser: GUI 解析器
        teachmode_actor_async: 异步 Actor
        planner_model: Planner 模型名称
        planner_api_keys: API keys
        actor_model: Actor 模型名称
        query: 用户查询
        task_id: 任务 ID
        screenshot_path: 截图路径
        uia_data: UIA 数据
        action_history: 动作历史
        log_folder: 日志目录
        history_md: 历史 Markdown
        active_node_id: 当前节点 ID
        current_node_dict: 当前节点配置
        current_node_state: 当前节点状态
        current_node_type: 当前节点类型
        use_langchain_planners: 是否使用 LangChain Planners
        **kwargs: 额外参数（如 action_type）
        
    Yields:
        流式事件
    """

    # ==================== 方案 A: Dispatcher 集成 ====================
    # 检查是否应跳过 dispatcher（防止递归调用）
    skip_dispatcher = kwargs.pop('_skip_dispatcher', False)

    if skip_dispatcher:
        app_logger.logger.info(
            f"[ComputerUse] Skipping dispatcher (fallback mode), "
            f"using default GUI handler, node_id={active_node_id}"
        )
    else:
        # 检查 action_type，如果是特殊类型（excel, autocad, word），使用 dispatcher 分发
        action_type_str = current_node_dict.get("data", {}).get("action_type", "gui")

        # 特殊类型使用 dispatcher 处理
        if action_type_str in ["excel", "autocad", "word"]:
            from useit_ai_run.node_handler.functional_nodes.computer_use import dispatch_by_action_type

            app_logger.logger.info(
                f"[ComputerUse] Using dispatcher for action_type='{action_type_str}', "
                f"node_id={active_node_id}"
            )

            # 委托给 dispatcher 处理（传递所有参数）
            async for event in dispatch_by_action_type(
                current_node_dict=current_node_dict,
                flow_processor=flow_processor,
                gui_parser=gui_parser,
                teachmode_actor_async=teachmode_actor_async,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys,
                actor_model=actor_model,
                query=query,
                task_id=task_id,
                screenshot_path=screenshot_path,
                uia_data=uia_data,
                action_history=action_history,
                log_folder=log_folder,
                history_md=history_md,
                active_node_id=active_node_id,
                current_node_state=current_node_state,
                current_node_type=current_node_type,
                use_langchain_planners=use_langchain_planners,
                **kwargs
            ):
                yield event

            # Dispatcher 处理完成，直接返回
            app_logger.logger.info(f"[ComputerUse] Dispatcher completed for action_type='{action_type_str}'")
            return
        else:
            # GUI 类型继续使用原有流程
            app_logger.logger.info(
                f"[ComputerUse] Using default GUI handler for action_type='{action_type_str}', "
                f"node_id={active_node_id}"
            )
    # ==================== 原有 GUI 流程 ====================

    # 生成 CUA ID
    cua_id = f"cua_{uuid.uuid4().hex[:8]}_{active_node_id}"

    # 获取 action_type（如果有）- 保留原有代码以兼容
    action_type = kwargs.get("action_type")
    if action_type:
        app_logger.logger.info(f"[computer_use_streaming] action_type: {action_type}")
    
    # 获取节点标题（优先使用 title，其次 description 的前 30 字符）
    node_title = current_node_dict.get("title") or current_node_dict.get("data", {}).get("title")
    if not node_title:
        desc = current_node_dict.get("description") or current_node_dict.get("data", {}).get("description") or ""
        node_title = desc[:30] + "..." if len(desc) > 30 else desc
    if not node_title:
        node_title = "Computer Use"
    
    # 获取节点的 instruction（任务说明）
    node_instruction = (
        current_node_dict.get("data", {}).get("instruction") or
        current_node_dict.get("instruction") or
        current_node_dict.get("data", {}).get("description") or
        current_node_dict.get("description") or
        query
    )
    
    # 判断是否是该节点的第一次调用（通过 flow_processor.node_states 中的标志判断）
    # 确保 node_states 中有该节点的状态
    if active_node_id not in flow_processor.node_states:
        flow_processor.node_states[active_node_id] = {}
    
    node_state = flow_processor.node_states[active_node_id]
    is_first_call = not node_state.get("_node_start_sent", False)
    
    # 只在节点的第一次调用时发送 node_start 事件
    if is_first_call:
        yield {
            "type": "node_start",
            "nodeId": active_node_id,
            "title": node_title,
            "nodeType": current_node_type,
            "instruction": node_instruction,
            "progress": {
                "status": "running",
                "message": f"Processing: {node_title}"
            }
        }
        # 标记 node_start 已发送
        flow_processor.node_states[active_node_id]["_node_start_sent"] = True
    
    # 计算当前是第几步（从 node_state 中的计数器获取）
    step_count = node_state.get("_step_count", 0) + 1
    flow_processor.node_states[active_node_id]["_step_count"] = step_count
    
    # 发送 CUA 开始事件
    yield {
        "type": "cua_start",
        "cuaId": cua_id,
        "step": step_count,
        "title": node_title,
        "screenshotIndex": step_count - 1,  # 数组索引从 0 开始，step 从 1 开始
        "nodeId": active_node_id
    }
    
    try:
        # 获取 Planner - 使用工厂方法
        if use_langchain_planners:
            vlm_gui_planner = PlannerFactory.create_planner(
                planner_type="teachmode",
                model=planner_model,
                api_keys=planner_api_keys
            )
        else:
            vlm_gui_planner = TeachModePlanner(
                model=planner_model,
                api_keys=planner_api_keys
            )
        
        # 确保 real_purpose 存在
        real_purpose = await _ensure_real_purpose_async(
            flow_processor=flow_processor,
            vlm_gui_planner=vlm_gui_planner,
            current_node_dict=current_node_dict,
            current_node_state=current_node_state,
            active_node_id=active_node_id,
            query=query,
            history_md=history_md,
            log_folder=log_folder,
            screenshot_path=screenshot_path,
            action_history=action_history
        )
        
        # 创建带 real_purpose 的节点字典
        node_dict_with_purpose = current_node_dict.copy()
        # 将 real_purpose 赋值到正确的字段：优先 data.instruction，其次 instruction
        if 'data' in node_dict_with_purpose:
            if not isinstance(node_dict_with_purpose['data'], dict):
                node_dict_with_purpose['data'] = {}
            node_dict_with_purpose['data']['instruction'] = real_purpose
        else:
            node_dict_with_purpose['instruction'] = real_purpose
        # 为了向后兼容，也保留 description 字段
        node_dict_with_purpose['description'] = real_purpose
        
        # Step 1: Planner 阶段 - 流式生成计划
        # yield {
        #     "type": "cua_delta",
        #     "cuaId": cua_id,
        #     "reasoning": "Starting planning phase...",
        #     "kind": "planner"
        # }
        
        # 使用流式 Planner
        vlm_plan = {}
        planner_reasoning = ""
        
        if hasattr(vlm_gui_planner, 'plan_streaming'):
            async for planner_event in vlm_gui_planner.plan_streaming(
                current_node=node_dict_with_purpose,
                screenshot_path=screenshot_path,
                action_history_list_for_node=action_history.get(active_node_id, []),
                max_history_length=15,
                max_in_ctx_len=15,
                logging_dir=log_folder,
                current_state=current_node_state,
                overall_task_query=query,
                history_md=history_md,
                ordered_nodes=flow_processor.graph_manager.get_ordered_nodes(),
                actor_model=actor_model,
            ):
                event_type = planner_event.get("type", "")
                
                if event_type == "reasoning_delta":
                    planner_reasoning += planner_event.get("content", "")
                    yield {
                        "type": "cua_delta",
                        "cuaId": cua_id,
                        "reasoning": planner_event.get("content", ""),
                        "kind": "planner"
                    }
                elif event_type == "plan_complete":
                    vlm_plan = planner_event.get("content", {})
                elif event_type == "error":
                    yield {
                        "type": "error",
                        "content": planner_event.get("content", "Planner error")
                    }
                    return
        else:
            # 非流式 Planner 回退
            vlm_plan = await vlm_gui_planner.plan(
                current_node=node_dict_with_purpose,
                screenshot_path=screenshot_path,
                action_history_list_for_node=action_history.get(active_node_id, []),
                max_history_length=15,
                max_in_ctx_len=15,
                logging_dir=log_folder,
                current_state=current_node_state,
                overall_task_query=query,
                history_md=history_md,
                ordered_nodes=flow_processor.graph_manager.get_ordered_nodes(),
                actor_model=actor_model,
            )
        
        # 发送 Planner 完成事件
        yield {
            "type": "planner_complete",
            "content": {
                "vlm_plan": vlm_plan,
                "reasoning": planner_reasoning
            }
        }
        
        # 检查是否节点完成
        is_node_completed = vlm_plan.get("is_node_completed", False)
        
        if is_node_completed:
            # 节点完成，清理 real_purpose
            _clear_real_purpose(flow_processor, active_node_id)

            # 生成包含所有已执行步骤的综合摘要
            # 1. 先尝试使用 Planner 提供的 node_completion_summary
            planner_summary = vlm_plan.get('node_completion_summary', '')

            # 2. 获取该节点已执行的所有步骤
            node_actions = action_history.get(active_node_id, [])

            # 3. 构建包含所有步骤的综合摘要
            if planner_summary:
                # 如果 Planner 提供了摘要，使用它作为主要描述
                node_summary = planner_summary
            else:
                # 否则使用默认的完成描述
                milestone_goal = vlm_plan.get('milestone_goal', current_node_dict.get('description', 'Milestone'))
                node_summary = f"Completed: {milestone_goal}"

            # 4. 不再添加步骤列表到summary中（步骤信息已经在action_summary中记录）
            # if node_actions:
            #     steps_summary = "\nSteps taken:\n" + "\n".join([f"  {i+1}. {action}" for i, action in enumerate(node_actions)])
            #     node_summary += steps_summary

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "completed",
                "title": "Sub-Task Completed",
            #     "action": {"type": "finish_milestone", "message": f"Node '{active_node_id}' completed."}
            # }
            
            # 发送 Node 结束事件
                "action": {"type": "finish_milestone", "message": node_summary}
            }

            # 发送 node_complete 事件（统一的节点完成事件）
            yield {
                "type": "node_complete",
                "nodeId": active_node_id,
                "status": "completed",
                "progress": {
                    "status": "completed",
                    "message": "Node completed successfully"
                },
                "result": {
                    "node_type": current_node_type,
                    "action": {"type": "finish_milestone"},
                    "summary": "Node completed"
                },
                "content": {
                    "node_id": active_node_id,  # 适配器需要此字段
                    "node_type": current_node_type,
                    "vlm_plan": vlm_plan,  # 主循环需要这个字段
                    "node_summary": node_summary,
                    "action_summary": node_summary,  # app需要此字段来更新action history
                    "node_completion_summary": node_summary
                }
            }
            return
        
        # Step 2: Actor 阶段 - 流式生成 Action
        # yield {
        #     "type": "cua_delta",
        #     "cuaId": cua_id,
        #     "reasoning": "Starting action generation...",
        #     "kind": "actor"
        # }
        
        # 构建 Actor 指令
        vlm_plan_reasoning = vlm_plan.get('Reasoning', "")
        vlm_plan_next_action = vlm_plan.get('Action', "")
        simple_planner_instruction = vlm_plan_reasoning + " " + vlm_plan_next_action
        
        # 流式调用 Actor
        action = None
        actor_reasoning = ""
        complete_flag = False
        
        async for actor_event in teachmode_actor_async.stream_call(
            model=actor_model,
            instruction=simple_planner_instruction,
            formatted_gui="",
            screenshot_path=screenshot_path,
            logging_dir=log_folder,
            session_id=task_id
        ):
            event_type = actor_event.get("type", "")
            
            if event_type == "reasoning_delta":
                actor_reasoning += actor_event.get("content", "")
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": actor_event.get("content", ""),
                    "kind": "actor"
                }
            elif event_type == "tool_call":
                action = actor_event.get("action", {})
                yield {
                    "type": "cua_update",
                    "cuaId": cua_id,
                    "content": action,  # 直接传递 action 对象
                    "kind": "actor"
                }
                
                # 同时发送 tool_call 事件（供后端捕获）
                yield {
                    "type": "tool_call",
                    "action": action
                }
            elif event_type == "complete":
                content = actor_event.get("content", {})
                if not action:
                    action = content.get("action", {})
                complete_flag = content.get("complete_flag", False)
            elif event_type == "error":
                yield {
                    "type": "error",
                    "content": actor_event.get("content", "Actor error")
                }
                return
        
        # 发送 CUA 结束事件
        # 生成动作标题
        action_title = _generate_action_title(action)
        
        # 标准化 action 格式，确保有 type 字段（兼容 action 字段）
        normalized_action = action.copy() if action else {}
        if normalized_action and "type" not in normalized_action:
            # 如果只有 action 字段，复制到 type 字段
            if "action" in normalized_action:
                normalized_action["type"] = normalized_action["action"]
        
        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed",
            "title": action_title,
            "action": normalized_action
        }
        
        # 更新 vlm_plan 的完成状态
        vlm_plan['is_node_completed'] = complete_flag or vlm_plan.get('is_node_completed', False)
        
        # 发送节点结束/更新事件
        node_status = "completed" if vlm_plan.get('is_node_completed', False) else "running"

        # 构建完整的 action_summary，包含 Planner 的详细描述和 Actor 的实际动作
        planner_action_desc = vlm_plan.get('Action', '')
        actor_action_type = action.get('action', 'unknown') if action else 'none'

        # 组合成完整描述：Planner描述 + Actor实际动作
        if planner_action_desc:
            action_summary = f"{planner_action_desc} [Executed: {actor_action_type}]"
        else:
            action_summary = f"Action: {actor_action_type}"

        # 发送节点事件（统一使用 node_complete 类型，通过 is_node_completed 区分）
        yield {
            "type": "node_complete",  # 统一事件类型，便于适配器处理
            "nodeId": active_node_id,
            "status": node_status,
            "progress": {
                "status": node_status,
                "message": "Action executed" if node_status == "running" else "Node completed"
            },
            "result": {
                "node_type": current_node_type,
                "action": action,
                "summary": f"Action: {action.get('action', 'unknown') if action else 'none'}"
            },
            "content": {
                "node_id": active_node_id,  # 适配器需要此字段
                "node_type": current_node_type,
                "vlm_plan": vlm_plan,  # 包含 is_node_completed 标志
                "action_summary": action_summary,  # app需要此字段来更新action history
                "action": action
            }
        }
        
    except Exception as e:
        error_msg = f"Computer use node inference failed: {str(e)}"
        app_logger.logger.error(error_msg, exc_info=True)
        
        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            # events.schema CUAEndEvent only accepts: completed|error|action_generated
            "status": "error",
            "error": error_msg
        }
        
        # 发送 Node 失败事件
        yield {
            "type": "node_end",
            "nodeId": active_node_id,
            "status": "error",
            "progress": {
                "status": "error",
                "message": error_msg
            },
            "error": error_msg
        }
        
        yield {
            "type": "error",
            "content": error_msg
        }


async def _ensure_real_purpose_async(
    flow_processor: FlowProcessor,
    vlm_gui_planner,
    current_node_dict: Dict,
    current_node_state: Dict,
    active_node_id: str,
    query: str,
    history_md: Optional[str],
    log_folder: str,
    screenshot_path: str,
    action_history: Dict[str, List[str]]
) -> str:
    """
    确保 real_purpose 存在（异步版本）
    """
    # 检查是否已存在
    existing_purpose = current_node_state.get('real_purpose')
    if existing_purpose:
        app_logger.logger.info(f"Using existing real_purpose for node {active_node_id}")
        return existing_purpose
    
    app_logger.logger.info(f"Generating new real_purpose for node {active_node_id}")
    
    # 提取循环上下文
    loop_context = None
    if current_node_state.get('loop_id') or current_node_dict.get('parentId'):
        loop_id = current_node_state.get('loop_id') or current_node_dict.get('parentId')
        current_iteration = current_node_state.get('iteration', 0)
        
        if loop_id:
            loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
            if loop_node:
                loop_data = loop_node.get('data', {})
                max_iterations = loop_data.get('max_iteration', loop_data.get('max_iterations', 1))
                loop_goal = (
                    loop_data.get('condition') or 
                    loop_data.get('description') or 
                    loop_data.get('title') or
                    loop_node.get('title', '')
                )
                
                iteration_plan = []
                if hasattr(flow_processor, 'node_states') and loop_id in flow_processor.node_states:
                    loop_state = flow_processor.node_states[loop_id]
                    iteration_plan = (
                        loop_state.get("iteration_plan") or 
                        loop_state.get(f"{loop_id}_iteration_plan") or
                        []
                    )
                
                loop_context = {
                    'loop_id': loop_id,
                    'current_iteration': current_iteration,
                    'max_iterations': max_iterations,
                    'loop_goal': loop_goal,
                    'iteration_plan': iteration_plan
                }
    
    try:
        purpose_generator = RealPurposeGenerator(
            model=vlm_gui_planner.model,
            api_keys=vlm_gui_planner.api_keys
        )

        real_purpose = await purpose_generator.generate_real_purpose(
            current_node=current_node_dict,
            screenshot_path=screenshot_path,
            action_history_list_for_node=action_history.get(active_node_id, []),
            logging_dir=log_folder,
            current_state=current_node_state,
            overall_task_query=query,
            history_md=history_md,
            loop_context=loop_context
        )

        flow_processor.node_states[active_node_id]['real_purpose'] = real_purpose

        app_logger.logger.info(f"Generated and stored real_purpose for node {active_node_id}")
        return real_purpose

    except Exception as e:
        app_logger.logger.error(f"Failed to generate real_purpose for node {active_node_id}: {e}")
        original_description = current_node_dict.get('description', 'No description provided.')
        return original_description




