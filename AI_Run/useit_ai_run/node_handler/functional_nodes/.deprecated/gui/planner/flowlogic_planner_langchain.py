"""
基于 LangChain 的 FlowLogicPlanner
提供流式规划输出和现代化的 LangChain 架构
"""

import os
import json
from typing import Dict, List, Optional, AsyncGenerator, Any

from langchain_core.messages import HumanMessage

from .base_langchain_planner import BaseLangChainPlanner


class FlowLogicPlannerLangChain(BaseLangChainPlanner):
    """
    基于 LangChain 的 FlowLogicPlanner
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
            component_name="FlowLogicPlannerLangChain",
            streaming=streaming,
        )
    
    async def plan_streaming(
        self,
        flow_context: Dict[str, Any],
        current_state: Optional[Dict] = None,
        logging_dir: str = "./logs",
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式生成流程逻辑计划
        
        Args:
            flow_context: 流程上下文信息
            current_state: 当前状态
            logging_dir: 日志目录
            **kwargs: 其他参数
            
        Yields:
            - {"type": "status", "content": "..."}
            - {"type": "reasoning_delta", "content": "..."}
            - {"type": "plan_complete", "content": {...}}
        """
        
        yield {
            "type": "status",
            "content": "开始流程逻辑规划..."
        }
        
        try:
            # 构建系统提示
            system_prompt = self._build_system_prompt()
            
            # 构建用户提示
            user_prompt = self._build_user_prompt(flow_context, current_state)
            
            yield {
                "type": "status",
                "content": "调用 LLM 进行流程逻辑分析..."
            }
            
            # 创建消息
            user_message = HumanMessage(content=user_prompt)
            
            # 流式调用 LLM
            async for event in self.call_llm_streaming(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name="flowlogic_planner",
                logging_dir=logging_dir
            ):
                if event["type"] in ["token", "reasoning_delta"]:
                    # 转发推理过程
                    yield event
                elif event["type"] == "complete":
                    # 处理完成的响应
                    response_data = event["content"]
                    
                    yield {
                        "type": "status",
                        "content": "解析流程逻辑结果..."
                    }
                    
                    # 解析响应
                    parsed_result = self._parse_flow_response(response_data)
                    
                    yield {
                        "type": "plan_complete",
                        "content": parsed_result
                    }
                    return
                elif event["type"] == "error":
                    yield event
                    return
                    
        except Exception as e:
            error_msg = f"流程逻辑规划过程中发生错误: {str(e)}"
            self.logger.logger.error(f"[FlowLogicPlannerLangChain] {error_msg}")
            yield {
                "type": "error",
                "content": error_msg
            }
    
    async def plan(
        self,
        flow_context: Dict[str, Any],
        current_state: Optional[Dict] = None,
        logging_dir: str = "./logs",
        **kwargs
    ) -> Dict[str, Any]:
        """
        同步生成流程逻辑计划（非流式）
        """
        try:
            # 构建系统和用户提示
            system_prompt = self._build_system_prompt()
            user_prompt = self._build_user_prompt(flow_context, current_state)
            
            # 创建消息
            user_message = HumanMessage(content=user_prompt)
            
            # 调用 LLM
            response_data = await self.call_llm(
                messages=[user_message],
                system_prompt=system_prompt,
                log_base_name="flowlogic_planner",
                logging_dir=logging_dir
            )
            
            # 解析响应
            parsed_result = self._parse_flow_response(response_data)
            
            return parsed_result
            
        except Exception as e:
            error_msg = f"流程逻辑规划失败: {str(e)}"
            self.logger.logger.error(f"[FlowLogicPlannerLangChain] {error_msg}")
            raise RuntimeError(error_msg)
    
    def _build_system_prompt(self) -> str:
        """构建系统提示"""
        return """你是一个专业的流程逻辑规划师。你的任务是分析给定的流程上下文，并提供：

1. 流程分析 - 分析当前流程的状态和需求
2. 逻辑建议 - 提供下一步的逻辑决策建议
3. 执行计划 - 制定具体的执行步骤

请以 JSON 格式返回你的分析结果，包含以下字段：
- "flow_analysis": 流程分析结果
- "logic_recommendation": 逻辑建议
- "execution_plan": 执行计划
- "next_action": 建议的下一步动作
- "reasoning": 决策推理过程"""
    
    def _build_user_prompt(
        self, 
        flow_context: Dict[str, Any], 
        current_state: Optional[Dict] = None
    ) -> str:
        """构建用户提示"""
        
        # 格式化流程上下文
        context_str = json.dumps(flow_context, indent=2, ensure_ascii=False)
        
        # 格式化当前状态
        state_str = "无" if not current_state else json.dumps(current_state, indent=2, ensure_ascii=False)
        
        return f"""请分析以下流程上下文并提供逻辑规划建议：

流程上下文：
{context_str}

当前状态：
{state_str}

请提供详细的流程逻辑分析和下一步建议。"""
    
    def _parse_flow_response(self, response_data: Dict[str, Any]) -> Dict[str, Any]:
        """解析流程逻辑响应"""
        try:
            # 尝试从解析的结果获取
            if isinstance(response_data.get("parsed"), dict):
                parsed_dict = response_data["parsed"]
            else:
                # 如果解析失败，尝试从原始响应中解析
                raw_response = response_data.get("response", "")
                try:
                    parsed_dict = json.loads(raw_response.strip())
                except json.JSONDecodeError:
                    # 如果 JSON 解析失败，返回原始文本
                    parsed_dict = {"raw_response": raw_response}
            
            # 确保必需的字段存在
            required_fields = ["flow_analysis", "logic_recommendation", "execution_plan", "next_action", "reasoning"]
            for field in required_fields:
                if field not in parsed_dict:
                    parsed_dict[field] = f"未提供 {field}"
            
            # 添加 token 使用情况
            parsed_dict['token_usage'] = response_data.get("token_usage", {})
            
            return parsed_dict
            
        except Exception as e:
            self.logger.logger.error(f"解析流程逻辑响应时发生错误: {e}")
            return {
                "flow_analysis": "解析失败",
                "logic_recommendation": "解析失败",
                "execution_plan": "解析失败",
                "next_action": "解析失败",
                "reasoning": f"解析错误: {str(e)}",
                "token_usage": response_data.get("token_usage", {}),
                "raw_response": response_data.get("response", "")
            }


# 工厂函数，用于根据配置选择合适的 FlowLogicPlanner
def create_flowlogic_planner(
    model: str,
    max_tokens: int = 8192,
    temperature: float = 0.0,
    api_keys: Optional[Dict] = None,
    screen_max_side_length: Optional[int] = 1024,
    streaming: bool = True,
    use_langchain: Optional[bool] = None
):
    """
    创建 FlowLogicPlanner 实例
    
    Args:
        use_langchain: 是否使用 LangChain 版本。如果为 None，则从环境变量读取
    """
    from .base_langchain_planner import PlannerConfig
    
    should_use_langchain = use_langchain if use_langchain is not None else PlannerConfig.should_use_langchain()
    
    if should_use_langchain:
        return FlowLogicPlannerLangChain(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
            streaming=streaming,
        )
    else:
        # 导入原始版本
        from .flowlogic_planner import FlowLogicPlanner
        return FlowLogicPlanner(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
        )


if __name__ == "__main__":
    # 测试 FlowLogicPlanner LangChain 版本
    import asyncio
    
    async def test_flowlogic_planner():
        print("=" * 60)
        print("测试基于 LangChain 的 FlowLogicPlanner")
        print("=" * 60)
        
        try:
            planner = FlowLogicPlannerLangChain(
                model="gpt-4o-mini",
                streaming=True,
            )
            
            # 模拟测试数据
            test_flow_context = {
                "flow_type": "conditional_branch",
                "condition": "user_authentication_status",
                "branches": [
                    {"condition": "authenticated", "action": "proceed_to_dashboard"},
                    {"condition": "not_authenticated", "action": "redirect_to_login"}
                ],
                "current_condition_value": "not_authenticated"
            }
            
            test_current_state = {
                "user_id": None,
                "session_active": False,
                "login_attempts": 0
            }
            
            print("1. 测试流式流程逻辑规划...")
            async for event in planner.plan_streaming(
                flow_context=test_flow_context,
                current_state=test_current_state,
                logging_dir="./test_logs"
            ):
                event_type = event.get('type', 'unknown')
                content_preview = str(event.get('content', ''))[:100]
                print(f"  事件 [{event_type}]: {content_preview}...")
                
                if event_type == 'plan_complete':
                    print(f"  流程逻辑规划完成，结果包含字段: {list(event['content'].keys())}")
                    break
            
            print(f"\n2. 统计信息: {planner.get_stats()}")
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
    
    # 运行测试
    print("FlowLogicPlannerLangChain 已创建，可以运行 python 文件来测试。")
    # asyncio.run(test_flowlogic_planner())