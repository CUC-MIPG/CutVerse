"""
GUI Handler - 通用 GUI 操作节点处理器

处理通用的 GUI 操作，包括：
- 点击、输入、滚动等基础操作
- 使用 Planner 生成操作计划
- 使用 Actor 执行具体动作

节点类型：computer-use-gui
"""

import uuid
from typing import Dict, Any, AsyncGenerator, Optional

from useit_ai_run.node_handler.functional_nodes.computer_use.base_handler import BaseComputerUseHandler
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.real_purpose_generator_langchain import (
    RealPurposeGeneratorLangChain as RealPurposeGenerator
)


class GUIHandler(BaseComputerUseHandler):
    """
    GUI 操作节点处理器

    处理通用的 GUI 操作，使用 Planner-Actor 架构：
    1. Planner: 生成高层次的操作计划
    2. Actor: 执行具体的 GUI 动作
    """

    async def handle_node_streaming(
        self,
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],
        query: str,
        task_id: str,
        screenshot_path: str,
        action_history: Dict[str, Any],
        log_folder: str,
        history_md: Optional[str] = None,

        # GUI 特定参数
        gui_parser=None,
        teachmode_actor_async=None,
        planner_model: str = "gpt-4o-mini",
        planner_api_keys: Optional[Dict] = None,
        actor_model: str = "oai-operator",
        uia_data: Optional[Dict] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理 GUI 操作节点（流式版本）

        流程：
        1. 生成 real_purpose（如果需要）
        2. Planner 生成操作计划（流式输出）
        3. 如果节点完成，返回完成事件
        4. 否则，Actor 生成具体动作（流式输出）
        5. 返回执行结果

        Args:
            flow_processor: 流程处理器
            active_node_id: 当前节点 ID
            current_node_dict: 节点配置字典
            current_node_state: 节点状态字典
            query: 用户查询
            task_id: 任务 ID
            screenshot_path: 截图路径
            action_history: 动作历史
            log_folder: 日志目录
            history_md: 历史 Markdown
            gui_parser: GUI 解析器
            teachmode_actor_async: 异步 Actor
            planner_model: Planner 模型名称
            planner_api_keys: API keys
            actor_model: Actor 模型名称
            uia_data: UIA 数据
            **kwargs: 其他参数

        Yields:
            事件流
        """
        self.logger.logger.info(f"[GUIHandler] Processing node: {active_node_id}")

        # 生成 CUA ID
        cua_id = f"cua_{uuid.uuid4().hex[:8]}_{active_node_id}"

        # 获取节点标题和指令
        node_title = self._get_node_title(current_node_dict)
        node_instruction = self._get_node_instruction(current_node_dict, query)

        try:
            # 发送节点开始事件（只在第一次调用时发送）
            if self._is_first_call(flow_processor, active_node_id):
                yield {
                    "type": "node_start",
                    "nodeId": active_node_id,
                    "title": node_title,
                    "nodeType": "computer-use-gui",
                    "instruction": node_instruction,
                    "progress": {
                        "status": "running",
                        "message": f"Processing: {node_title}"
                    }
                }

            # 计算当前是第几步
            step_count = self._increment_step_count(flow_processor, active_node_id)

            # 发送 CUA 开始事件
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": step_count,
                "title": node_title,
                "screenshotIndex": step_count - 1,
                "nodeId": active_node_id
            }

            # Step 1: 确保 real_purpose 存在
            real_purpose = await self._ensure_real_purpose_async(
                flow_processor=flow_processor,
                current_node_dict=current_node_dict,
                current_node_state=current_node_state,
                active_node_id=active_node_id,
                query=query,
                history_md=history_md,
                log_folder=log_folder,
                screenshot_path=screenshot_path,
                action_history=action_history,
                planner_model=planner_model,
                planner_api_keys=planner_api_keys
            )

            # 创建带 real_purpose 的节点字典
            node_dict_with_purpose = current_node_dict.copy()
            if 'data' in node_dict_with_purpose:
                if not isinstance(node_dict_with_purpose['data'], dict):
                    node_dict_with_purpose['data'] = {}
                node_dict_with_purpose['data']['instruction'] = real_purpose
            else:
                node_dict_with_purpose['instruction'] = real_purpose
            node_dict_with_purpose['description'] = real_purpose

            # Step 2: Planner 阶段 - 流式生成计划
            planner = PlannerFactory.create_planner(
                planner_type="teachmode",
                model=planner_model,
                api_keys=planner_api_keys or {}
            )

            vlm_plan = {}
            planner_reasoning = ""

            if hasattr(planner, 'plan_streaming'):
                async for planner_event in planner.plan_streaming(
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
                vlm_plan = await planner.plan(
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
                }
            }

            # 检查是否节点完成
            is_node_completed = vlm_plan.get("is_node_completed", False)

            if is_node_completed:
                # 节点完成，清理 real_purpose
                self._clear_real_purpose(flow_processor, active_node_id)

                # 生成综合摘要
                planner_summary = vlm_plan.get('node_completion_summary', '')
                node_actions = action_history.get(active_node_id, [])

                if planner_summary:
                    node_summary = planner_summary
                else:
                    milestone_goal = vlm_plan.get('milestone_goal', current_node_dict.get('description', 'Milestone'))
                    node_summary = f"Completed: {milestone_goal}"

                # 发送 CUA 结束事件
                yield {
                    "type": "cua_end",
                    "cuaId": cua_id,
                    "status": "completed",
                    "title": "Sub-Task Completed",
                    "action": {"type": "finish_milestone", "message": node_summary}
                }

                # 发送 node_complete 事件
                yield {
                    "type": "node_complete",
                    "nodeId": active_node_id,
                    "status": "completed",
                    "progress": {
                        "status": "completed",
                        "message": "Node completed successfully"
                    },
                    "result": {
                        "node_type": "computer-use-gui",
                        "action": {"type": "finish_milestone"},
                        "summary": "Node completed"
                    },
                    "content": {
                        "node_id": active_node_id,
                        "node_type": "computer-use-gui",
                        "vlm_plan": vlm_plan,
                        "node_summary": node_summary,
                        "action_summary": node_summary,
                        "node_completion_summary": node_summary
                    }
                }
                return

            # Step 3: Actor 阶段 - 流式生成 Action
            # 构建 Actor 指令
            vlm_plan_reasoning = vlm_plan.get('Reasoning', "")
            vlm_plan_next_action = vlm_plan.get('Action', "")
            simple_planner_instruction = vlm_plan_reasoning + " " + vlm_plan_next_action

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
                        "content": action,
                        "kind": "actor"
                    }

                    # 同时发送 tool_call 事件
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

            # 生成动作标题
            action_title = self._generate_action_title(action)

            # 标准化 action 格式
            normalized_action = action.copy() if action else {}
            if normalized_action and "type" not in normalized_action:
                if "action" in normalized_action:
                    normalized_action["type"] = normalized_action["action"]

            # 发送 CUA 结束事件
            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "completed",
                "title": action_title,
                "action": normalized_action
            }

            # 更新 vlm_plan 的完成状态
            vlm_plan['is_node_completed'] = complete_flag or vlm_plan.get('is_node_completed', False)

            # 构建 action_summary
            planner_action_desc = vlm_plan.get('Action', '')
            actor_action_type = action.get('action', 'unknown') if action else 'none'

            if planner_action_desc:
                action_summary = f"{planner_action_desc} [Executed: {actor_action_type}]"
            else:
                action_summary = f"Action: {actor_action_type}"

            # 发送节点事件
            node_status = "completed" if vlm_plan.get('is_node_completed', False) else "running"

            yield {
                "type": "node_complete",
                "nodeId": active_node_id,
                "status": node_status,
                "progress": {
                    "status": node_status,
                    "message": "Action executed" if node_status == "running" else "Node completed"
                },
                "result": {
                    "node_type": "computer-use-gui",
                    "action": action,
                    "summary": f"Action: {action.get('action', 'unknown') if action else 'none'}"
                },
                "content": {
                    "node_id": active_node_id,
                    "node_type": "computer-use-gui",
                    "vlm_plan": vlm_plan,
                    "action_summary": action_summary,
                    "action": action
                }
            }

        except Exception as e:
            error_msg = f"GUI node inference failed: {str(e)}"
            self.logger.logger.error(error_msg, exc_info=True)

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "error": error_msg
            }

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
        self,
        flow_processor,
        current_node_dict: Dict,
        current_node_state: Dict,
        active_node_id: str,
        query: str,
        history_md: Optional[str],
        log_folder: str,
        screenshot_path: str,
        action_history: Dict,
        planner_model: str,
        planner_api_keys: Dict
    ) -> str:
        """确保 real_purpose 存在（异步版本）"""
        # 检查是否已存在
        existing_purpose = current_node_state.get('real_purpose')
        if existing_purpose:
            self.logger.logger.info(f"Using existing real_purpose for node {active_node_id}")
            return existing_purpose

        self.logger.logger.info(f"Generating new real_purpose for node {active_node_id}")

        # 提取循环上下文
        loop_context = self._extract_loop_context(
            flow_processor,
            current_node_dict,
            current_node_state
        )

        try:
            purpose_generator = RealPurposeGenerator(
                model=planner_model,
                api_keys=planner_api_keys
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

            self.logger.logger.info(f"Generated and stored real_purpose for node {active_node_id}")
            return real_purpose

        except Exception as e:
            self.logger.logger.error(f"Failed to generate real_purpose for node {active_node_id}: {e}")
            original_description = current_node_dict.get('description', 'No description provided.')
            return original_description

    def _extract_loop_context(
        self,
        flow_processor,
        current_node_dict: Dict,
        current_node_state: Dict
    ) -> Optional[Dict]:
        """提取循环上下文信息"""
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

        return loop_context

    def _generate_action_title(self, action: Optional[Dict]) -> str:
        """生成用户友好的动作标题"""
        if not action:
            return "Completed"

        action_type = action.get("type") or action.get("action") or ""
        action_type_lower = action_type.lower()

        if action_type_lower in ["click", "double_click"]:
            x, y = self._get_coordinates(action)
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

    def _get_coordinates(self, action: Dict) -> tuple:
        """从 action 中提取坐标"""
        # Try direct x, y fields
        if "x" in action and "y" in action:
            return (action["x"], action["y"])

        # Try coordinate array
        coord = action.get("coordinate")
        if isinstance(coord, (list, tuple)) and len(coord) >= 2:
            return (coord[0], coord[1])

        # Try position array
        pos = action.get("position")
        if isinstance(pos, (list, tuple)) and len(pos) >= 2:
            return (pos[0], pos[1])

        return (0, 0)


# ==================== 导出主函数（便捷接口） ====================

async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    GUI 节点处理主函数（便捷接口）

    这是 GUI 操作节点的入口函数，方便直接调用。

    Args:
        **kwargs: 传递给 GUIHandler 的所有参数

    Yields:
        事件流
    """
    handler = GUIHandler()
    async for event in handler.handle_node_streaming(**kwargs):
        yield event
