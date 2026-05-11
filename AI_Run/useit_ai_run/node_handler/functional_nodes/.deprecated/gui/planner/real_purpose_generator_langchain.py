"""
基于 LangChain 的 Real Purpose Generator for GUI Milestones

This module generates a contextually-aware purpose for computer-use nodes using LangChain architecture.
"""

import json
import os
from datetime import datetime
from typing import Dict, Optional, List, AsyncGenerator, Any

from langchain_core.messages import HumanMessage

from .base_langchain_planner import BaseLangChainPlanner
from ..prompt_templates.renderer import render_template


class RealPurposeGeneratorLangChain(BaseLangChainPlanner):
    """
    基于 LangChain 的 Real Purpose Generator
    支持流式输出和现代化的架构
    """
    
    def __init__(
        self,
        model: str,
        max_tokens: int = 500,
        temperature: float = 0.1,
        api_keys: Optional[Dict] = None,
        streaming: bool = True,
    ):
        super().__init__(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=None,  # RealPurposeGenerator 不需要截图处理
            component_name="RealPurposeGeneratorLangChain",
            streaming=streaming,
        )
    
    async def generate_real_purpose_streaming(
        self,
        current_node: Dict,
        screenshot_path: str,
        action_history_list_for_node: List,
        logging_dir: str,
        current_state: Dict,
        overall_task_query: Optional[str] = None,
        history_md: Optional[str] = None,
        loop_context: Optional[Dict] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式生成真实目的
        
        Yields:
            - {"type": "status", "content": "..."}
            - {"type": "reasoning_delta", "content": "..."}
            - {"type": "purpose_complete", "content": "..."}
        """
        milestone_id = current_node.get('id', 'unknown')
        
        yield {
            "type": "status",
            "content": f"开始为里程碑 {milestone_id} 生成真实目的..."
        }
        
        try:
            # 准备提示内容
            system_prompt, user_prompt = self._prepare_prompts(
                current_node, screenshot_path, action_history_list_for_node,
                current_state, overall_task_query, history_md, loop_context
            )
            
            yield {
                "type": "status",
                "content": "调用 LLM 生成目的描述..."
            }
            
            # 记录输入日志
            await self._log_input_data(
                milestone_id, system_prompt, user_prompt, overall_task_query,
                current_node, loop_context, logging_dir, screenshot_path
            )
            
            # 创建消息
            user_message = HumanMessage(content=user_prompt)
            
            # 流式调用 LLM
            async for event in self.call_llm_streaming(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name=f"real_purpose_generator_{milestone_id}",
                logging_dir=logging_dir
            ):
                if event["type"] in ["token", "reasoning_delta"]:
                    # 转发推理过程
                    yield event
                elif event["type"] == "complete":
                    # 处理完成的响应
                    response_data = event["content"]
                    real_purpose = response_data.get("response", "").strip()
                    
                    if real_purpose:
                        self.logger.logger.info(f"Generated real purpose for milestone {milestone_id}: {real_purpose[:100]}...")
                        
                        # 记录成功日志
                        await self._log_output_data(
                            milestone_id, current_node, real_purpose, overall_task_query,
                            loop_context, response_data.get("token_usage", {}), "success", logging_dir
                        )
                        
                        yield {
                            "type": "purpose_complete",
                            "content": real_purpose
                        }
                    else:
                        # 生成回退目的
                        fallback_purpose = self._generate_fallback_purpose(
                            current_node, overall_task_query, loop_context
                        )
                        
                        await self._log_output_data(
                            milestone_id, current_node, fallback_purpose, overall_task_query,
                            loop_context, {}, "empty_response", logging_dir
                        )
                        
                        yield {
                            "type": "purpose_complete", 
                            "content": fallback_purpose
                        }
                    return
                elif event["type"] == "error":
                    # 处理错误情况
                    fallback_purpose = self._generate_fallback_purpose(
                        current_node, overall_task_query, loop_context
                    )
                    
                    await self._log_output_data(
                        milestone_id, current_node, fallback_purpose, overall_task_query,
                        loop_context, {}, "error", logging_dir, event.get("content", "")
                    )
                    
                    yield {
                        "type": "purpose_complete",
                        "content": fallback_purpose
                    }
                    return
                    
        except Exception as e:
            error_msg = f"生成真实目的时发生错误: {str(e)}"
            self.logger.logger.error(f"[RealPurposeGeneratorLangChain] {error_msg}")
            
            # 生成回退目的
            fallback_purpose = self._generate_fallback_purpose(
                current_node, overall_task_query, loop_context
            )
            
            await self._log_output_data(
                milestone_id, current_node, fallback_purpose, overall_task_query,
                loop_context, {}, "exception", logging_dir, str(e)
            )
            
            yield {
                "type": "purpose_complete",
                "content": fallback_purpose
            }
    
    async def generate_real_purpose(
        self,
        current_node: Dict,
        screenshot_path: str,
        action_history_list_for_node: List,
        logging_dir: str,
        current_state: Dict,
        overall_task_query: Optional[str] = None,
        history_md: Optional[str] = None,
        loop_context: Optional[Dict] = None
    ) -> str:
        """
        同步生成真实目的（非流式）
        """
        milestone_id = current_node.get('id', 'unknown')
        
        try:
            # 准备提示内容
            system_prompt, user_prompt = self._prepare_prompts(
                current_node, screenshot_path, action_history_list_for_node,
                current_state, overall_task_query, history_md, loop_context
            )
            
            # 记录输入日志
            await self._log_input_data(
                milestone_id, system_prompt, user_prompt, overall_task_query,
                current_node, loop_context, logging_dir, screenshot_path
            )
            
            # 创建消息
            user_message = HumanMessage(content=user_prompt)
            
            # 调用 LLM
            response_data = await self.call_llm(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name=f"real_purpose_generator_{milestone_id}",
                logging_dir=logging_dir
            )
            
            real_purpose = response_data.get("response", "").strip()
            
            if real_purpose:
                self.logger.logger.info(f"Generated real purpose for milestone {milestone_id}: {real_purpose[:100]}...")
                
                # 记录成功日志
                await self._log_output_data(
                    milestone_id, current_node, real_purpose, overall_task_query,
                    loop_context, response_data.get("token_usage", {}), "success", logging_dir
                )
                
                return real_purpose
            else:
                # 生成回退目的
                fallback_purpose = self._generate_fallback_purpose(
                    current_node, overall_task_query, loop_context
                )
                
                await self._log_output_data(
                    milestone_id, current_node, fallback_purpose, overall_task_query,
                    loop_context, {}, "empty_response", logging_dir
                )
                
                return fallback_purpose
                
        except Exception as e:
            self.logger.logger.error(f"Failed to generate real purpose for milestone {milestone_id}: {e}")
            
            # 生成回退目的
            fallback_purpose = self._generate_fallback_purpose(
                current_node, overall_task_query, loop_context
            )
            
            await self._log_output_data(
                milestone_id, current_node, fallback_purpose, overall_task_query,
                loop_context, {}, "exception", logging_dir, str(e)
            )
            
            return fallback_purpose
    
    # 兼容原有接口的同步方法
    async def plan_streaming(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """实现基类的抽象方法"""
        async for event in self.generate_real_purpose_streaming(**kwargs):
            yield event
    
    async def plan(self, **kwargs) -> Dict[str, Any]:
        """实现基类的抽象方法"""
        purpose = await self.generate_real_purpose(**kwargs)
        return {"generated_purpose": purpose}
    
    def _prepare_prompts(
        self,
        current_node: Dict,
        screenshot_path: str,
        action_history_list_for_node: List,
        current_state: Dict,
        overall_task_query: Optional[str],
        history_md: Optional[str],
        loop_context: Optional[Dict]
    ) -> tuple[str, str]:
        """准备系统和用户提示"""
        
        # 提取基本信息
        milestone_id = current_node.get('id', 'unknown')
        # 优先读取 data.instruction，其次是 instruction，最后才是 description
        node_data = current_node.get('data', {})
        original_description = (
            node_data.get('instruction') or
            current_node.get('instruction') or
            node_data.get('description') or
            current_node.get('description', 'No description provided.')
        )
        milestone_title = node_data.get('title') or current_node.get('title', 'Untitled Milestone')
        
        # 处理指导步骤
        raw_milestone_steps = current_node.get('milestone_steps', [])
        if raw_milestone_steps:
            guidance_steps = raw_milestone_steps
        else:
            guidance_steps = []
            for traj_item in current_node.get('trajectories', []):
                action_text = traj_item.get('caption', {}).get('action', 'Unknown step')
                guidance_steps.append(action_text)
        
        guidance_steps_text = self._format_guidance_steps(guidance_steps)
        
        # 处理动作历史
        action_history_text = self._format_action_history(action_history_list_for_node)
        
        # 提取循环信息
        loop_info = ""
        if loop_context:
            loop_id = loop_context.get('loop_id')
            current_iteration = loop_context.get('current_iteration', 0)
            max_iterations = loop_context.get('max_iterations', 1)
            loop_goal = loop_context.get('loop_goal', '')
            
            # 尝试获取当前迭代的具体子任务
            iteration_plan = loop_context.get('iteration_plan', [])
            
            # 如果可用，使用实际的子任务计数，否则回退到配置的 max_iterations
            actual_max_iterations = len(iteration_plan) if iteration_plan else max_iterations
            
            if iteration_plan and current_iteration < len(iteration_plan):
                current_subtask = iteration_plan[current_iteration]
                loop_info = f"This milestone is part of a loop (iteration {current_iteration + 1}/{actual_max_iterations}). Current subtask: {current_subtask}"
            elif loop_goal:
                loop_info = f"This milestone is part of a loop (iteration {current_iteration + 1}/{actual_max_iterations}) with goal: {loop_goal}"
            else:
                loop_info = f"This milestone is part of a loop (iteration {current_iteration + 1}/{actual_max_iterations})"
        
        # 尝试使用模板
        try:
            user_prompt = render_template(
                "real_purpose_generator/user_prompt.txt",
                overall_task_query=overall_task_query or "No overall task specified.",
                history_md=history_md or "No previous history available.",
                milestone_title=milestone_title,
                original_description=original_description,
                guidance_steps_text=guidance_steps_text,
                action_history_text=action_history_text,
                loop_info=loop_info,
                current_state_info=self._format_current_state(current_state),
                has_screenshot="Yes" if screenshot_path and screenshot_path.strip() else "No"
            )
            
            system_prompt = render_template("real_purpose_generator/system_prompt.txt")
            
        except Exception as e:
            self.logger.logger.warning(f"模板加载失败: {e}. 使用回退提示。")
            
            # 回退提示
            
            system_prompt = (
                "You are an AI assistant that generates contextually-aware purposes for GUI milestones. "
                "Your job is to refine the original milestone description based on the overall task context, "
                "history, and current situation to create a more specific and actionable purpose."
            )
            
            user_prompt = f"""
Overall Task: {overall_task_query}

Current Milestone: {milestone_title}
Original Description: {original_description}

{loop_info}

History Context:
{history_md or "No previous history available."}

Guidance Steps for this Milestone:
{guidance_steps_text}

Previous Actions for this Node:
{action_history_text}

Current State Info:
{self._format_current_state(current_state)}

Screenshot Available: {"Yes" if screenshot_path and screenshot_path.strip() else "No"}

Please generate a refined, contextually-aware purpose for this milestone that:
1. Considers the overall task context
2. Takes into account the historical progress
3. Is more specific and actionable than the original description
4. Considers the loop context if applicable
5. Uses simple, concise, and straightforward language
6. Clearly defines the completion conditions - what specific state or result indicates this milestone is finished
7. Focuses on concrete actions and measurable outcomes

Return only the refined purpose as a single paragraph, without any additional formatting or explanation. Keep it concise and crystal clear.
"""
        
        return system_prompt, user_prompt
    
    def _format_current_state(self, current_state: Optional[Dict]) -> str:
        """格式化当前状态信息用于提示"""
        if not current_state:
            return "No current state information available."
        
        # 提取相关状态信息
        relevant_info = []
        
        # 循环迭代信息
        if 'iteration' in current_state:
            relevant_info.append(f"Current loop iteration: {current_state['iteration']}")
        
        # 循环 ID 信息
        if 'loop_id' in current_state:
            relevant_info.append(f"Loop ID: {current_state['loop_id']}")
        
        # 任何完成标志
        completion_keys = [k for k in current_state.keys() if 'complete' in k.lower() or 'finish' in k.lower()]
        for key in completion_keys:
            relevant_info.append(f"{key}: {current_state[key]}")
        
        # 变量或数据
        if 'variables' in current_state:
            relevant_info.append(f"Variables: {current_state['variables']}")
        
        if relevant_info:
            return "; ".join(relevant_info)
        else:
            return "No specific state information available."
    
    def _format_guidance_steps(self, guidance_steps: List) -> str:
        """格式化指导步骤用于提示"""
        if not guidance_steps:
            return "No guidance steps available for this milestone."
        
        formatted_steps = []
        for i, step in enumerate(guidance_steps, 1):
            formatted_steps.append(f"{i}. {step}")
        
        return "\n".join(formatted_steps)
    
    def _format_action_history(self, action_history: List) -> str:
        """格式化动作历史用于提示"""
        if not action_history:
            return "No previous actions recorded for this node."
        
        formatted_actions = []
        for i, action in enumerate(action_history, 1):
            if isinstance(action, str):
                formatted_actions.append(f"{i}. {action}")
            else:
                # 处理字典或其他格式
                formatted_actions.append(f"{i}. {str(action)}")
        
        return "\n".join(formatted_actions)
    
    def _generate_fallback_purpose(
        self,
        current_node: Dict,
        overall_task_query: Optional[str],
        loop_context: Optional[Dict]
    ) -> str:
        """生成回退目的"""
        # 优先读取 data.instruction，其次是 instruction，最后才是 description
        node_data = current_node.get('data', {})
        original_description = (
            node_data.get('instruction') or
            current_node.get('instruction') or
            node_data.get('description') or
            current_node.get('description', 'No description provided.')
        )
        
        # 回退：返回带有上下文前缀的原始描述
        fallback_purpose = f"[Context: {overall_task_query}] {original_description}"
        if loop_context:
            loop_id = loop_context.get('loop_id')
            current_iteration = loop_context.get('current_iteration', 0)
            max_iterations = loop_context.get('max_iterations', 1)
            loop_info = f"Loop iteration {current_iteration + 1}/{max_iterations}"
            fallback_purpose = f"[{loop_info}] {fallback_purpose}"
        
        return fallback_purpose
    
    async def _log_input_data(
        self,
        milestone_id: str,
        system_prompt: str,
        user_prompt: str,
        overall_task_query: Optional[str],
        current_node: Dict,
        loop_context: Optional[Dict],
        logging_dir: str,
        screenshot_path: str
    ):
        """记录输入数据"""
        # 优先读取 data.instruction，其次是 instruction，最后才是 description
        node_data = current_node.get('data', {})
        original_instruction = (
            node_data.get('instruction') or
            current_node.get('instruction') or
            node_data.get('description') or
            current_node.get('description', '')
        )

        input_log_data = {
            "milestone_id": milestone_id,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "model": self.model,
            "overall_task": overall_task_query,
            "original_description": original_instruction,
            "guidance_steps": current_node.get('milestone_steps', []),
            "loop_context": loop_context,
            "has_screenshot": "Yes" if screenshot_path and screenshot_path.strip() else "No",
            "timestamp": datetime.now().isoformat()
        }
        
        self.logger.log_json(input_log_data, f"real_purpose_generator_input_{milestone_id}.json", logging_dir)
    
    async def _log_output_data(
        self,
        milestone_id: str,
        current_node: Dict,
        generated_purpose: str,
        overall_task_query: Optional[str],
        loop_context: Optional[Dict],
        token_usage: Dict,
        status: str,
        logging_dir: str,
        error_message: str = ""
    ):
        """记录输出数据"""
        # 优先读取 data.instruction，其次是 instruction，最后才是 description
        node_data = current_node.get('data', {})
        original_instruction = (
            node_data.get('instruction') or
            current_node.get('instruction') or
            node_data.get('description') or
            current_node.get('description', '')
        )

        output_log_data = {
            "milestone_id": milestone_id,
            "original_description": original_instruction,
            "generated_purpose": generated_purpose,
            "overall_task": overall_task_query,
            "loop_context": loop_context,
            "token_usage": token_usage,
            "model": self.model,
            "timestamp": datetime.now().isoformat(),
            "status": status,
        }
        
        if error_message:
            output_log_data["error_message"] = error_message
        
        self.logger.log_json(output_log_data, f"real_purpose_generator_output_{milestone_id}.json", logging_dir)


# 工厂函数，用于根据配置选择合适的 RealPurposeGenerator
def create_real_purpose_generator(
    model: str,
    api_keys: Optional[Dict] = None,
    max_tokens: int = 500,
    temperature: float = 0.1,
    streaming: bool = True,
    use_langchain: Optional[bool] = None
):
    """
    创建 RealPurposeGenerator 实例
    
    Args:
        use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
    """
    from .base_langchain_planner import PlannerConfig
    
    should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
    
    if should_use_langchain:
        return RealPurposeGeneratorLangChain(
            model=model,
            api_keys=api_keys,
            max_tokens=max_tokens,
            temperature=temperature,
            streaming=streaming,
        )
    else:
        # 导入原始版本
        from .real_purpose_generator import RealPurposeGenerator
        return RealPurposeGenerator(
            model=model,
            api_keys=api_keys,
        )


if __name__ == "__main__":
    # 测试 RealPurposeGenerator LangChain 版本
    import asyncio
    
    async def test_real_purpose_generator():
        print("=" * 60)
        print("测试基于 LangChain 的 RealPurposeGenerator")
        print("=" * 60)
        
        try:
            generator = RealPurposeGeneratorLangChain(
                model="gpt-4o-mini",
                streaming=True,
            )
            
            # 模拟测试数据
            test_node = {
                "id": "test_milestone_002",
                "description": "登录到应用程序",
                "title": "用户登录",
                "milestone_steps": [
                    "输入用户名",
                    "输入密码",
                    "点击登录按钮",
                    "验证登录成功"
                ],
                "trajectories": []
            }
            
            test_current_state = {
                "user_id": None,
                "session_active": False,
                "login_attempts": 0
            }
            
            test_loop_context = {
                "loop_id": "user_auth_loop",
                "current_iteration": 0,
                "max_iterations": 3,
                "loop_goal": "成功登录系统",
                "iteration_plan": ["首次尝试登录", "处理错误重试", "最终验证"]
            }
            
            print("1. 测试流式目的生成...")
            async for event in generator.generate_real_purpose_streaming(
                current_node=test_node,
                screenshot_path="",
                action_history_list_for_node=[],
                logging_dir="./test_logs",
                current_state=test_current_state,
                overall_task_query="自动化测试用户身份验证流程",
                history_md="Previous attempt failed due to network error.",
                loop_context=test_loop_context
            ):
                event_type = event.get('type', 'unknown')
                content_preview = str(event.get('content', ''))[:100]
                print(f"  事件 [{event_type}]: {content_preview}...")
                
                if event_type == 'purpose_complete':
                    print(f"  目的生成完成: {event['content']}")
                    break
            
            print(f"\n2. 统计信息: {generator.get_stats()}")
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
    
    # 运行测试
    print("RealPurposeGeneratorLangChain 已创建，可以运行 python 文件来测试。")
    # asyncio.run(test_real_purpose_generator())