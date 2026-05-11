"""
GUI Agent V2 - Handler 入口

Handler 是与外部系统（FlowProcessor）交互的接口层：
1. 接收 FlowProcessor 的请求
2. 转换为 Agent 需要的上下文
3. 调用 Agent 执行
4. 将结果转换为 FlowProcessor 期望的格式

这是一个薄层，主要负责数据格式转换。
"""

import uuid
from typing import Dict, Any, AsyncGenerator, Optional, List

from .agent import GUIAgent
from .models import NodeContext, AgentStep
from useit_ai_run.node_handler.functional_nodes.computer_use.base_handler import BaseComputerUseHandler
from useit_ai_run.utils.logger_utils import LoggerUtils


class GUIHandlerV2(BaseComputerUseHandler):
    """
    GUI Handler V2 - 简化的 GUI 操作节点处理器
    
    职责：
    1. 从 FlowProcessor 接收请求
    2. 提取必要的上下文信息
    3. 调用 GUIAgent 执行
    4. 格式化输出事件流
    
    这个 Handler 是无状态的，所有状态都由 FlowProcessor 管理。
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
        planner_model: str = "gemini-3-flash-preview",
        planner_api_keys: Optional[Dict] = None,
        actor_model: str = "gemini-3-flash-preview",
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        处理 GUI 操作节点（流式版本）
        
        这是主入口方法，被 FlowProcessor 调用。
        """
        self.logger.logger.info(f"[GUIHandlerV2] 开始处理节点: {active_node_id}")
        
        # 生成唯一的 CUA ID
        cua_id = f"cua_{uuid.uuid4().hex[:8]}_{active_node_id}"
        
        # 提取节点信息
        node_title = self._get_node_title(current_node_dict)
        milestone_objective = self._get_milestone_objective(current_node_dict, query)
        guidance_steps = self._get_guidance_steps(current_node_dict)
        
        try:
            # 发送节点开始事件
            if self._is_first_call(flow_processor, active_node_id):
                yield {
                    "type": "node_start",
                    "nodeId": active_node_id,
                    "title": node_title,
                    "nodeType": "computer-use-gui",
                    "instruction": milestone_objective,
                }
            
            # 计算当前步数
            step_count = self._increment_step_count(flow_processor, active_node_id)
            
            # 发送 CUA 开始事件
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": step_count,
                "title": node_title,
                "nodeId": active_node_id,
            }
            
            # 创建 Agent
            agent = GUIAgent(
                planner_model=planner_model,
                actor_model=actor_model,
                api_keys=planner_api_keys,
            )
            
            # 构建上下文
            context = NodeContext(
                node_id=active_node_id,
                task_description=query,
                milestone_objective=milestone_objective,
                guidance_steps=guidance_steps,
                history_md=history_md or "",
                loop_context=self._extract_loop_context(flow_processor, current_node_dict, current_node_state),
            )
            
            # 执行 Agent（流式）
            agent_step: Optional[AgentStep] = None
            
            async for event in agent.step_streaming(
                context=context,
                screenshot_path=screenshot_path,
                log_dir=log_folder,
            ):
                event_type = event.get("type", "")
                
                # 转发推理事件
                if event_type == "reasoning_delta":
                    yield {
                        "type": "cua_delta",
                        "cuaId": cua_id,
                        "reasoning": event.get("content", ""),
                        "kind": event.get("source", "planner"),
                    }
                
                # 转发规划完成事件
                elif event_type == "plan_complete":
                    yield {
                        "type": "planner_complete",
                        "content": {"vlm_plan": event.get("content", {})},
                    }
                
                # 转发动作事件
                elif event_type == "action":
                    action = event.get("action", {})
                    normalized_action = self._normalize_action_for_frontend(action)
                    yield {
                        "type": "cua_update",
                        "cuaId": cua_id,
                        "content": normalized_action,
                        "kind": "actor",
                    }
                    yield {
                        "type": "tool_call",
                        "action": normalized_action,
                    }
                
                # 捕获最终结果
                elif event_type == "step_complete":
                    content = event.get("content", {})
                    agent_step = AgentStep(
                        planner_output=self._dict_to_planner_output(content.get("planner", {})),
                        device_action=self._dict_to_device_action(content.get("action")),
                        reasoning_text=content.get("reasoning", ""),
                        token_usage=content.get("token_usage", {}),
                    )
                
                # 转发错误
                elif event_type == "error":
                    yield {
                        "type": "error",
                        "content": event.get("content", "Unknown error"),
                    }
                    return
            
            # 处理最终结果
            if agent_step:
                is_completed = agent_step.is_completed
                action_dict = agent_step.device_action.to_dict() if agent_step.device_action else {}
                
                # 规范化 action 格式给前端
                normalized_action = self._normalize_action_for_frontend(action_dict)
                
                # 生成动作标题
                action_title = self._generate_action_title(normalized_action)
                
                # 发送 CUA 结束事件（前端需要这个事件来更新 card 状态）
                yield {
                    "type": "cua_end",
                    "cuaId": cua_id,
                    "status": "completed",
                    "title": action_title,
                    "action": normalized_action,
                }
                
                # 构建 vlm_plan 格式（兼容旧代码）
                vlm_plan = agent_step.planner_output.to_dict() if agent_step.planner_output else {}
                vlm_plan["is_node_completed"] = is_completed
                
                # 发送节点完成事件
                yield {
                    "type": "node_complete",
                    "nodeId": active_node_id,
                    "status": "completed" if is_completed else "running",
                    "result": {
                        "node_type": "computer-use-gui",
                        "action": normalized_action,
                        "summary": action_title,
                    },
                    "content": {
                        "node_id": active_node_id,
                        "node_type": "computer-use-gui",
                        "vlm_plan": vlm_plan,
                        "action": normalized_action,
                        "action_summary": action_title,
                    },
                }
            
        except Exception as e:
            error_msg = f"GUI 节点执行失败: {str(e)}"
            self.logger.logger.error(error_msg, exc_info=True)
            
            yield {"type": "cua_end", "cuaId": cua_id, "status": "error", "error": error_msg}
            yield {"type": "error", "content": error_msg}
    
    # ==================== 辅助方法 ====================
    
    def _get_milestone_objective(self, node_dict: Dict, query: str) -> str:
        """获取里程碑目标"""
        # 优先使用 data.instruction
        data = node_dict.get("data", {})
        if isinstance(data, dict) and data.get("instruction"):
            return data["instruction"]
        
        # 其次使用 description
        if node_dict.get("description"):
            return node_dict["description"]
        
        # 最后使用 query
        return query or "Complete the current task"
    
    def _get_guidance_steps(self, node_dict: Dict) -> List[str]:
        """获取指导步骤"""
        # 从 milestone_steps 获取
        if node_dict.get("milestone_steps"):
            return node_dict["milestone_steps"]
        
        # 从 trajectories 获取
        trajectories = node_dict.get("trajectories", [])
        steps = []
        for traj in trajectories:
            caption = traj.get("caption", {})
            action = caption.get("action", "")
            if action:
                steps.append(action)
        
        return steps
    
    def _extract_loop_context(
        self,
        flow_processor,
        node_dict: Dict,
        node_state: Dict,
    ) -> Optional[Dict[str, Any]]:
        """提取循环上下文"""
        loop_id = node_state.get("loop_id") or node_dict.get("parentId")
        if not loop_id:
            return None
        
        loop_node = flow_processor.graph_manager.get_milestone_by_id(loop_id)
        if not loop_node:
            return None
        
        loop_data = loop_node.get("data", {})
        return {
            "loop_id": loop_id,
            "current_iteration": node_state.get("iteration", 0),
            "max_iterations": loop_data.get("max_iteration", 1),
            "loop_goal": loop_data.get("condition") or loop_data.get("description", ""),
        }
    
    def _generate_action_title(self, action: Optional[Dict]) -> str:
        """生成用户友好的动作标题"""
        if not action:
            return "Completed"
        
        action_type = action.get("type", "").lower()
        
        if action_type in ["click", "double_click"]:
            coord = action.get("coordinate", [0, 0])
            x = action.get("x") or (coord[0] if coord else 0)
            y = action.get("y") or (coord[1] if len(coord) > 1 else 0)
            return f"click ({x}, {y})"
        elif action_type == "type":
            text = action.get("text", "")[:15]
            return f"type: {text}..."
        elif action_type == "key":
            return f"key: {action.get('key', '')}"
        elif action_type == "scroll":
            coord = action.get("coordinate", [0, 0])
            x = action.get("x") or (coord[0] if coord else 0)
            y = action.get("y") or (coord[1] if len(coord) > 1 else 0)
            return f"scroll ({x}, {y})"
        elif action_type == "stop":
            return "Sub-Task Completed"
        else:
            return f"{action_type}"
    
    def _normalize_action_for_frontend(self, action: Optional[Dict]) -> Dict:
        """
        将 action 格式规范化为前端期望的格式
        
        前端期望格式:
        {
            "type": "click",
            "x": 410,
            "y": 984,
            "text": "...",  // for type action
            "key": "...",   // for key action
        }
        """
        if not action:
            return {"type": "stop"}
        
        result = {"type": action.get("type", "stop")}
        
        # 处理坐标：支持 coordinate 数组和 x/y 字段两种格式
        coord = action.get("coordinate", [])
        if coord and len(coord) >= 2:
            result["x"] = coord[0]
            result["y"] = coord[1]
        elif action.get("x") is not None and action.get("y") is not None:
            result["x"] = action["x"]
            result["y"] = action["y"]
        
        # 复制其他字段
        if action.get("text"):
            result["text"] = action["text"]
        if action.get("key"):
            result["key"] = action["key"]
        if action.get("coordinate_system"):
            result["coordinate_system"] = action["coordinate_system"]
        if action.get("scroll"):
            result["scroll_x"] = action["scroll"][0] if len(action["scroll"]) > 0 else 0
            result["scroll_y"] = action["scroll"][1] if len(action["scroll"]) > 1 else 0
        
        return result
    
    def _dict_to_planner_output(self, d: Dict) -> "PlannerOutput":
        """将字典转换为 PlannerOutput"""
        from .models import PlannerOutput
        return PlannerOutput(
            observation=d.get("Observation", ""),
            reasoning=d.get("Reasoning", ""),
            next_action=d.get("Action", ""),
            current_step=d.get("Current Step", 1),
            step_explanation=d.get("Current Step Reason", ""),
            expectation=d.get("Expectation", ""),
            is_milestone_completed=d.get("MilestoneCompleted", False),
        )
    
    def _dict_to_device_action(self, d: Optional[Dict]) -> Optional["DeviceAction"]:
        """将字典转换为 DeviceAction"""
        if not d:
            return None
        
        from .models import DeviceAction, ActionType
        
        action_type_str = d.get("type", "stop")
        try:
            action_type = ActionType(action_type_str)
        except ValueError:
            action_type = ActionType.STOP
        
        coord = d.get("coordinate", [None, None])
        return DeviceAction(
            action_type=action_type,
            x=coord[0] if len(coord) > 0 else None,
            y=coord[1] if len(coord) > 1 else None,
            text=d.get("text"),
            key=d.get("key"),
        )


# ==================== 便捷接口 ====================

async def handle_gui_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    GUI 节点处理便捷函数
    
    这是与旧 handler.py 兼容的接口。
    """
    handler = GUIHandlerV2()
    async for event in handler.handle_node_streaming(**kwargs):
        yield event
