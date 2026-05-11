"""
基于 LangChain 的 TeachModePlanner
提供流式规划输出和现代化的 LangChain 架构
"""

import os
import json
import time
from typing import Dict, List, Optional, AsyncGenerator, Any

from langchain_core.messages import HumanMessage

from .base_langchain_planner import BaseLangChainPlanner
from ..prompt_templates.renderer import render_template


class TeachModePlannerLangChain(BaseLangChainPlanner):
    """
    基于 LangChain 的 TeachModePlanner
    支持流式规划输出和现代化的架构
    """
    
    def __init__(
        self,
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0.0,
        api_keys: Optional[Dict] = None,
        screen_max_side_length: Optional[int] = 1024,
        streaming: bool = True,
    ):
        super().__init__(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
            component_name="TeachModePlannerLangChain",
            streaming=streaming,
        )
        
        # 初始化完成摘要相关的提示模板
        self.node_completion_summary_sys_prompt = render_template(
            "planner_node_completion_summary/system_prompt.txt"
        )
        self.node_completion_summary_user_prompt_tpl = "planner_node_completion_summary/user_prompt.txt"
    
    async def plan_streaming(
        self,
        current_node: dict,
        screenshot_path: str,
        action_history_list_for_node: list,
        max_history_length: int,
        max_in_ctx_len: int,
        logging_dir: str,
        current_state: dict,
        ordered_nodes: List[Dict],
        overall_task_query: Optional[str] = None,
        history_md: Optional[str] = None,
        actor_model: str = "oai-operator",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式生成 GUI 计划
        
        Yields:
            - {"type": "status", "content": "..."}
            - {"type": "reasoning_delta", "content": "..."}
            - {"type": "plan_complete", "content": {...}}
        """
        milestone_id = current_node['id']
        
        yield {
            "type": "status",
            "content": f"开始规划里程碑: {milestone_id}"
        }
        
        try:
            # 准备系统和用户提示
            system_prompt, user_prompt = self._prepare_prompts(
                current_node, overall_task_query, history_md, max_in_ctx_len, actor_model
            )
            
            # 准备截图
            yield {
                "type": "status", 
                "content": "处理截图..."
            }
            
            resized_screenshot_path = self._prepare_screenshot(screenshot_path, logging_dir)
            
            # 创建多模态消息
            user_message = self._create_multimodal_message(
                user_prompt, resized_screenshot_path
            )
            
            yield {
                "type": "status",
                "content": "调用 LLM 进行规划..."
            }
            
            # 流式调用 LLM
            async for event in self.call_llm_streaming(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name=f"planner_computer_use_{milestone_id}",
                logging_dir=logging_dir
            ):
                if event["type"] == "reasoning_delta":
                    # 转发推理过程
                    yield event
                elif event["type"] == "complete":
                    # 处理完成的响应
                    response_data = event["content"]
                    
                    yield {
                        "type": "status",
                        "content": "解析规划结果..."
                    }
                    
                    # 解析并处理响应
                    parsed_result = await self._process_planning_response(
                        response_data,
                        current_node,
                        current_state,
                        ordered_nodes,
                        action_history_list_for_node,
                        overall_task_query,
                        logging_dir
                    )
                    
                    yield {
                        "type": "plan_complete",
                        "content": parsed_result
                    }
                    return
                elif event["type"] == "error":
                    yield event
                    return
                    
        except Exception as e:
            error_msg = f"规划过程中发生错误: {str(e)}"
            self.logger.logger.error(f"[TeachModePlannerLangChain] {error_msg}")
            yield {
                "type": "error",
                "content": error_msg
            }
    
    async def plan(
        self,
        current_node: dict,
        screenshot_path: str,
        action_history_list_for_node: list,
        max_history_length: int,
        max_in_ctx_len: int,
        logging_dir: str,
        current_state: dict,
        ordered_nodes: List[Dict],
        overall_task_query: Optional[str] = None,
        history_md: Optional[str] = None,
        actor_model: str = "oai-operator",
    ) -> Dict[str, Any]:
        """
        同步生成 GUI 计划（非流式）
        """
        milestone_id = current_node['id']
        
        try:
            # 准备系统和用户提示
            system_prompt, user_prompt = self._prepare_prompts(
                current_node, overall_task_query, history_md, max_in_ctx_len, actor_model
            )
            
            # 准备截图
            resized_screenshot_path = self._prepare_screenshot(screenshot_path, logging_dir)
            
            # 创建多模态消息
            user_message = self._create_multimodal_message(
                user_prompt, resized_screenshot_path
            )
            
            # 调用 LLM
            response_data = await self.call_llm(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name=f"planner_computer_use_{milestone_id}",
                logging_dir=logging_dir
            )
            
            # 处理响应
            parsed_result = await self._process_planning_response(
                response_data,
                current_node,
                current_state,
                ordered_nodes,
                action_history_list_for_node,
                overall_task_query,
                logging_dir
            )
            
            return parsed_result
            
        except Exception as e:
            error_msg = f"规划失败: {str(e)}"
            self.logger.logger.error(f"[TeachModePlannerLangChain] {error_msg}")
            raise RuntimeError(error_msg)
    
    def _prepare_prompts(
        self,
        current_node: dict,
        overall_task_query: Optional[str],
        history_md: Optional[str],
        max_in_ctx_len: int,
        actor_model: str
    ) -> tuple[str, str]:
        """准备系统和用户提示"""
        milestone_description = current_node.get('description', "No description provided for this milestone.")
        raw_milestone_steps = current_node.get('milestone_steps', [])
        
        # 格式化指导轨迹示例
        if raw_milestone_steps:
            guidance_steps_for_prompt = raw_milestone_steps
        else:
            guidance_steps_for_prompt = []
            for traj_item in current_node.get('trajectories', []):
                action_text = traj_item.get('caption', {}).get('action', 'Unknown step')
                guidance_steps_for_prompt.append(action_text)

        guidance_trajectory_example_str = self._format_milestone_steps(
            guidance_steps_for_prompt, max_in_ctx_len
        )
        
        # 根据 actor 模型选择合适的提示模板
        if actor_model == "uia-ocr-llm":
            system_prompt = render_template(
                "planner_useit_llm/system_prompt.txt", os_name="Windows"
            )
            continous_hint = render_template("planner_useit_llm/continous_action_prompt.txt")
            user_prompt = render_template(
                "planner_useit_llm/user_prompt.txt",
                overall_task_description=overall_task_query,
                history_md=history_md,
                milestone_specific_task=milestone_description,
                guidance_trajectory_example=guidance_trajectory_example_str,
                continous_action_prompt=continous_hint,
            )
        elif actor_model in ["oai-operator", "claude-computer-use", "ui-tars"]:
            system_prompt = render_template(
                "planner_useit_cua/system_prompt.txt", os_name="Windows"
            )
            user_prompt = render_template(
                "planner_useit_cua/user_prompt.txt",
                overall_task_description=overall_task_query,
                history_md=history_md,
                milestone_specific_task=milestone_description,
                guidance_trajectory_example=guidance_trajectory_example_str,
            )
        else:
            raise ValueError(f"Invalid actor model: {actor_model}")
        
        return system_prompt, user_prompt
    
    async def _process_planning_response(
        self,
        response_data: dict,
        current_node: dict,
        current_state: dict,
        ordered_nodes: List[Dict],
        action_history_list_for_node: list,
        overall_task_query: Optional[str],
        logging_dir: str
    ) -> dict:
        """处理规划响应"""
        milestone_id = current_node['id']
        milestone_description = current_node.get('description', '')
        
        # 解析 JSON 响应
        if isinstance(response_data.get("parsed"), dict):
            parsed_dict = response_data["parsed"]
        else:
            # 如果解析失败，尝试从原始响应中解析
            raw_response = response_data.get("response", "")
            try:
                parsed_dict = json.loads(raw_response.strip())
            except json.JSONDecodeError as e:
                self.logger.logger.error(f"JSON 解析失败: {e}")
                raise ValueError(f"无法解析 LLM 响应: {raw_response}")

        # 处理当前步骤信息
        current_step_response_raw = parsed_dict.get('Current Step', "(1, 'No reasoning provided')")
        current_step_response = self._escape_quotes_in_tuple_string(current_step_response_raw)
        current_step_tuple = self._safer_parse_step_response(current_step_response)
        parsed_dict['Current Step'] = current_step_tuple[0]
        parsed_dict['Current Step Reason'] = current_step_tuple[1]
        
        # 获取当前步骤的图标
        parsed_dict['Current Step Icon'] = None
        current_step_number = parsed_dict.get('Current Step')
        if isinstance(current_step_number, int):
            current_step_icon = self._get_milestone_step_icon_static(
                milestone_id, current_step_number, ordered_nodes
            )
            if current_step_icon:
                parsed_dict['Current Step Icon'] = current_step_icon
        
        # 添加里程碑目标和解析
        parsed_dict['milestone_goal'] = milestone_description
        parsed_dict = self._parse_planner_output(parsed_dict)
        
        # 重命名以便在常规节点处理中保持清晰性
        is_milestone_completed = parsed_dict.get('MilestoneCompleted', False)
        parsed_dict['is_node_completed'] = is_milestone_completed
        parsed_dict['current_state'] = current_state
        
        # 如果里程碑已完成，生成并添加完成摘要
        if is_milestone_completed:
            summary_action_history_str = ""
            if action_history_list_for_node:
                summary_action_history_str = "\n".join([str(action) for action in action_history_list_for_node[:]])
            
            guidance_trajectory_example_str = self._format_milestone_steps(
                current_node.get('milestone_steps', [])
            )
            
            completion_summary, summary_token_usage = await self._generate_node_completion_summary(
                milestone_description=milestone_description,
                guidance_trajectory_example_str=guidance_trajectory_example_str,
                action_history_str=summary_action_history_str,
                milestone_id=milestone_id,
                logging_dir=logging_dir,
                overall_task_query=overall_task_query
            )
            
            parsed_dict['node_completion_summary'] = completion_summary
            
            # 聚合摘要生成的 token 使用情况
            token_usage = response_data.get("token_usage", {})
            for model, tokens in summary_token_usage.items():
                if model in token_usage:
                    token_usage[model] += tokens
                else:
                    token_usage[model] = tokens
            parsed_dict['token_usage'] = token_usage
        else:
            # 添加 token 使用情况
            if 'token_usage' not in parsed_dict:
                parsed_dict['token_usage'] = response_data.get("token_usage", {})

        # 记录最终的解析结果（在所有字段都添加完成后）
        self.logger.log_json(
            parsed_dict, f"planner_computer_use_response_parsed.json", logging_dir
        )

        return parsed_dict
    
    async def _generate_node_completion_summary(
        self,
        milestone_description: str,
        guidance_trajectory_example_str: str,
        action_history_str: str,
        milestone_id: str,
        logging_dir: str,
        overall_task_query: Optional[str] = None
    ) -> tuple[Optional[str], dict]:
        """
        使用 LLM 为已完成的里程碑生成简洁的一句话摘要
        """
        self.logger.logger.info(f"为里程碑生成完成摘要: {milestone_description}")
        
        summary_system_prompt = self.node_completion_summary_sys_prompt
        user_prompt_content = render_template(
            self.node_completion_summary_user_prompt_tpl,
            overall_task_query=overall_task_query,
            milestone_description=milestone_description,
            guidance_trajectory_example_str=guidance_trajectory_example_str,
            action_history_str=action_history_str
        )
        
        summary_message = HumanMessage(content=user_prompt_content)
        
        try:
            summary_response = await self.call_llm(
                messages=[summary_message],
                system_prompt=summary_system_prompt,
                log_base_name=f"planner_computer_use_summarize_{milestone_id}",
                logging_dir=logging_dir,
            )
            
            summary_text = summary_response.get("response", "")
            summary_token_usage = summary_response.get("token_usage", {})
            
            return summary_text, summary_token_usage
            
        except Exception as e:
            self.logger.logger.error(f"生成完成摘要时发生错误: {e}")
            return None, {}
    
    def _format_milestone_steps(self, steps_list: list, max_length: int = None) -> str:
        """将步骤列表格式化为编号字符串，限制最大长度"""
        formatted_steps = []
        
        steps_to_format = steps_list
        if max_length is not None and len(steps_list) > max_length:
            steps_to_format = steps_list[:max_length]
            
        for i, step_text in enumerate(steps_to_format):
            formatted_steps.append(f"Step [{i+1}]: {step_text}")
        return "\n".join(formatted_steps)
    
    def _get_milestone_step_icon_static(
        self, milestone_id: str, step_idx: int, ordered_milestones: List[Dict]
    ) -> Optional[str]:
        """获取特定里程碑步骤的图标名称的静态助手"""
        if not ordered_milestones:
            return None
        milestone = next((m for m in ordered_milestones if m.get("id") == milestone_id), None)
        if not milestone:
            return None

        trajectories = milestone.get("trajectories", [])
        for trajectory_item in trajectories:
            if trajectory_item.get("step_idx") == step_idx:
                if (trajectory_item.get("caption", {}).get("is_icon") and
                        trajectory_item.get("icon_info")):
                    try:
                        return trajectory_item["icon_info"][0]["name"]
                    except (IndexError, KeyError, TypeError):
                        return None
                return None
        return None
    
    def _parse_planner_output(self, planner_dict: dict) -> dict:
        """解析和验证 planner 输出字典"""
        # 验证必需字段 - 如果缺失则抛出错误，不使用默认值
        # 注意：当 MilestoneCompleted 为 True 时，Action 可以为 None
        required_fields = ["Reasoning", "MilestoneCompleted"]
        missing_fields = []

        for field in required_fields:
            if field not in planner_dict or planner_dict.get(field) is None:
                missing_fields.append(field)
                self.logger.logger.error(f"LLM 输出缺少必需字段: '{field}'")

        # 验证 Action 字段：只有在 MilestoneCompleted 为 False 时才要求 Action 必须存在
        milestone_completed = planner_dict.get("MilestoneCompleted")
        action_value = planner_dict.get("Action")
        
        if "Action" not in planner_dict:
            missing_fields.append("Action")
            self.logger.logger.error(f"LLM 输出缺少必需字段: 'Action'")
        elif action_value is None and not milestone_completed:
            # 只有在 MilestoneCompleted 为 False 时才要求 Action 不能为 None
            missing_fields.append("Action")
            self.logger.logger.error(f"LLM 输出 Action 字段为 None，但 MilestoneCompleted 为 False")

        if missing_fields:
            error_msg = f"LLM 输出缺少必需字段: {', '.join(missing_fields)}。完整输出: {planner_dict}"
            self.logger.logger.error(error_msg)
            raise ValueError(error_msg)

        # 验证当前步骤信息
        if "Current Step" not in planner_dict or "Current Step Reason" not in planner_dict:
            error_msg = f"planner 输出中缺少步骤信息。完整输出: {planner_dict}"
            self.logger.logger.error(error_msg)
            raise ValueError(error_msg)

        # 验证 MilestoneCompleted 是布尔值
        if not isinstance(planner_dict.get("MilestoneCompleted"), bool):
            error_msg = f"MilestoneCompleted 必须是布尔值，实际值: {planner_dict.get('MilestoneCompleted')}"
            self.logger.logger.error(error_msg)
            raise ValueError(error_msg)

        return planner_dict
    
    def _escape_quotes_in_tuple_string(self, tuple_string: str) -> str:
        """在元组字符串中转义内部的单引号"""
        import re
        
        # 定位第一个单引号
        first_quote = tuple_string.find("'")
        if first_quote == -1:  # 根本没有引号
            return tuple_string

        # 定位最后一个单引号（可能与第一个相同）
        last_quote = tuple_string.rfind("'")
        if last_quote == first_quote:  # 只有一个引号 → 无需转义
            return tuple_string

        # 切片和转义
        prefix = tuple_string[:first_quote + 1]          # 保持开引号
        content = tuple_string[first_quote + 1:last_quote]
        suffix = tuple_string[last_quote:]               # 保持闭引号
        
        # 只有当引号*未*转义时才转义引号
        # 负向后瞻 (?<!\\) = "前一个字符不是反斜杠"
        escaped_content = re.sub(r"(?<!\\)'", r"\\'", content)
        return f"{prefix}{escaped_content}{suffix}"
    
    def _safer_parse_step_response(self, s: str) -> tuple:
        """
        稳健地解析类似于以下的字符串：
        "(4, The previous step was to scroll to find the 'Aventurine' character, ...)"
        
        返回: (int, str)
        """
        import re
        
        if not isinstance(s, str):
            self.logger.logger.warning(f"_safer_parse_step_response 的输入无效: 期望字符串，得到 {type(s)}。输入: {s}")
            return (1, "提供的步骤格式无效")

        s_stripped = s.strip()

        try:
            # 情况 1: 处理只是数字的字符串
            if s_stripped.isdigit():
                return (int(s_stripped), "缺少说明，只找到步骤编号。")

            # 情况 2: 处理 "(num, 'text')" 格式
            if not s_stripped.startswith("(") or not s_stripped.endswith(")"):
                self.logger.logger.warning(f"步骤响应字符串不符合预期的 (num, 'text') 格式: {s}")
                return (1, f"格式错误的步骤数据: {s}")
            
            content = s_stripped[1:-1].strip()
            
            match = re.match(r"\s*(\d+)\s*,\s*(.+)", content, re.DOTALL)
            if not match:
                # 如果正则表达式失败，回退到更宽松的分割
                parts = content.split(',', 1)
                if len(parts) == 2 and parts[0].strip().isdigit():
                    step_num = int(parts[0].strip())
                    explanation = parts[1].strip()
                else:
                    self.logger.logger.warning(f"无法解析步骤内容: {content}")
                    return (1, f"无法解析的步骤内容: {content}")
            else:
                step_num = int(match.group(1))
                explanation = match.group(2).strip()

            # 从说明中移除可能的包围引号
            if (explanation.startswith("'") and explanation.endswith("'")) or \
               (explanation.startswith('"') and explanation.endswith('"')):
                explanation = explanation[1:-1]
            
            return (step_num, explanation)

        except (ValueError, IndexError) as e:
            self.logger.logger.error(f"解析步骤响应 '{s}' 时出错: {e}")
            return (1, f"无法解析的步骤内容: {s}")


# 工厂函数，用于根据配置选择合适的 TeachModePlanner
def create_teachmode_planner(
    model: str,
    max_tokens: int = 8192,
    temperature: float = 0.0,
    api_keys: Optional[Dict] = None,
    screen_max_side_length: Optional[int] = 1024,
    streaming: bool = True,
    use_langchain: Optional[bool] = None
):
    """
    创建 TeachModePlanner 实例
    
    Args:
        use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
    """
    from .base_langchain_planner import PlannerConfig
    
    should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
    
    if should_use_langchain:
        return TeachModePlannerLangChain(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
            streaming=streaming,
        )
    else:
        # 导入原始版本
        from .teachmode_planner import TeachModePlanner
        return TeachModePlanner(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
        )


if __name__ == "__main__":
    # 测试 TeachModePlanner LangChain 版本
    import asyncio
    
    async def test_teachmode_planner():
        print("=" * 60)
        print("测试基于 LangChain 的 TeachModePlanner")
        print("=" * 60)
        
        try:
            planner = TeachModePlannerLangChain(
                model="gpt-4o-mini",
                streaming=True,
            )
            
            # 模拟测试数据
            test_node = {
                "id": "test_milestone_001",
                "description": "测试里程碑：打开浏览器并导航到指定网页",
                "milestone_steps": [
                    "打开浏览器",
                    "导航到目标网页",
                    "验证页面加载完成"
                ],
                "trajectories": []
            }
            
            test_screenshot = "/tmp/test_screenshot.png"
            test_logging_dir = "./test_logs"
            
            print("1. 测试流式规划...")
            async for event in planner.plan_streaming(
                current_node=test_node,
                screenshot_path=test_screenshot,
                action_history_list_for_node=[],
                max_history_length=10,
                max_in_ctx_len=5,
                logging_dir=test_logging_dir,
                current_state={},
                ordered_nodes=[test_node],
                overall_task_query="测试自动化任务",
                history_md="",
                actor_model="oai-operator"
            ):
                event_type = event.get('type', 'unknown')
                content_preview = str(event.get('content', ''))[:100]
                print(f"  事件 [{event_type}]: {content_preview}...")
                
                if event_type == 'plan_complete':
                    print(f"  规划完成，结果包含字段: {list(event['content'].keys())}")
                    break
            
            print(f"\n2. 统计信息: {planner.get_stats()}")
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
    
    # 运行测试
    print("TeachModePlannerLangChain 已创建，可以运行 python 文件来测试。")
    # asyncio.run(test_teachmode_planner())