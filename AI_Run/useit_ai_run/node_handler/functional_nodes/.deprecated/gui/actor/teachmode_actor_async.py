"""
异步流式版本的 TeachmodeActor
支持实时输出思考过程和 action
"""
from typing import AsyncGenerator, Dict, Any, Optional
from useit_ai_run.utils.logger_utils import LoggerUtils
from ..prompt_templates.renderer import render_template

# Import the separate agent modules
from .agents import (
    ClaudeComputerUseAgent,
    UIAOCRLLMAgent,
    UITarsAgent
)
from .agents.agent_config import AgentConfig

# Format converter no longer needed - direct CUA output


class TeachmodeActorAsync:
    """
    异步流式 TeachmodeActor

    支持实时返回思考过程和 action
    输出 CUA 兼容格式
    """

    def __init__(self,
                 llm_model="computer-use-preview",
                 os_name="Windows",
                 api_keys=None,
                 local_cua_model_url="http://89.169.96.139:8000/"):

        self.llm_model = llm_model
        self.api_keys = api_keys

        # Initialize logger
        self.logger = LoggerUtils(component_name="teachmode_actor_async")

        # Extract API keys
        operator_openai_api_key = api_keys.get("OPERATOR_OPENAI_API_KEY", api_keys.get("OPENAI_API_KEY", "")) if api_keys else ""
        claude_api_key = api_keys.get("CLAUDE_API_KEY", "") if api_keys else ""

        # Initialize agent modules
        self.uia_ocr_llm_agent = UIAOCRLLMAgent(
            llm_model=llm_model,
            api_keys=api_keys,
            logger=self.logger
        )

        # 使用配置管理器创建 OAI Operator Agent
        self.oai_operator_agent = AgentConfig.create_oai_operator_agent(
            api_key=operator_openai_api_key,
            local_cua_model_url=local_cua_model_url,
            logger=self.logger
        )

        self.claude_computer_use_agent = ClaudeComputerUseAgent(
            api_key=claude_api_key,
            logger=self.logger
        )

        self.ui_tars_agent = UITarsAgent(
            local_cua_model_url=local_cua_model_url,
            logger=self.logger
        )

        # Define system prompts rendered from Jinja2 templates
        llm_action_space = render_template("actor_llm/action_space.txt")
        self.llm_system_prompt = render_template(
            "actor_llm/system_prompt.txt", os_name=os_name, action_space=llm_action_space
        )

        oai_operator_action_space = render_template("actor_cua_openai/action_space.txt")
        self.oai_operator_system_prompt = render_template(
            "actor_cua_openai/system_prompt.txt", os_name=os_name, action_space=oai_operator_action_space
        )

        self.claude_cua_system_prompt = render_template("actor_cua_claude/system_prompt.txt", os_name=os_name)
        self.uitars_grounding_system_prompt = render_template("actor_uitars/grounding_prompt.txt")

    async def stream_call(
        self,
        model: str = "oai-operator",
        instruction: dict = {},
        formatted_gui: str = "",
        screenshot_path: str = "",
        logging_dir: str = ".cache/",
        session_id: Optional[str] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        异步流式调用 Actor

        Args:
            model: 模型类型 ("oai-operator", "claude-computer-use", "uia-ocr-llm", "ui-tars")
            instruction: 指令字典或字符串
            formatted_gui: 格式化的 GUI 信息 (仅 uia-ocr-llm 使用)
            screenshot_path: 截图路径
            logging_dir: 日志目录
            session_id: 会话 ID (用于追踪)

        Yields:
            流式事件:
            - {"type": "reasoning_delta", "content": "..."}  # 思考过程增量
            - {"type": "reasoning_summary", "content": "..."}  # 思考摘要
            - {"type": "tool_call", "action": {...}}  # Action (CUA 格式)
            - {"type": "metadata", "content": {...}}  # Token 统计等
            - {"type": "complete", "content": {...}}  # 完成
            - {"type": "error", "content": "..."}  # 错误
        """
        self.logger.logger.info(f"[TeachmodeActorAsync] Model: {model}, Session: {session_id}")

        # 根据 model 选择并执行对应的 agent
        try:
            if model == "oai-operator":
                # 使用 OAI Operator 的流式执行
                async for event in self._stream_oai_operator(
                    instruction=instruction,
                    screenshot_path=screenshot_path,
                    logging_dir=logging_dir
                ):
                    yield event

            elif model == "claude-computer-use":
                # Claude 暂不支持流式，使用同步方式
                response, complete_flag, token_usage = self.claude_computer_use_agent.execute(
                    instruction=instruction,
                    screenshot_path=screenshot_path,
                    system_prompt=self.claude_cua_system_prompt,
                    logging_dir=logging_dir
                )

                # 转换为流式事件
                async for event in self._convert_sync_to_stream(response, complete_flag, token_usage):
                    yield event

            elif model == "uia-ocr-llm":
                # UIA OCR LLM 暂不支持流式
                response, complete_flag, token_usage = self.uia_ocr_llm_agent.execute(
                    instruction=instruction,
                    formatted_gui=formatted_gui,
                    system_prompt=self.llm_system_prompt,
                    logging_dir=logging_dir
                )

                async for event in self._convert_sync_to_stream(response, complete_flag, token_usage):
                    yield event

            elif model == "ui-tars":
                # UI-tars 暂不支持流式
                response, complete_flag, token_usage = self.ui_tars_agent.execute(
                    instruction=instruction,
                    screenshot_path=screenshot_path,
                    system_prompt=self.uitars_grounding_system_prompt,
                    logging_dir=logging_dir
                )

                async for event in self._convert_sync_to_stream(response, complete_flag, token_usage):
                    yield event

            else:
                error_msg = f"Invalid model for TeachmodeActorAsync: {model}"
                self.logger.logger.error(error_msg)
                yield {
                    "type": "error",
                    "content": error_msg
                }

        except Exception as e:
            self.logger.logger.error(f"Error in stream_call: {e}")
            import traceback
            traceback.print_exc()

            yield {
                "type": "error",
                "content": str(e)
            }

    async def _stream_oai_operator(
        self,
        instruction: str,
        screenshot_path: str,
        logging_dir: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式调用 OAI Operator Agent

        Yields:
            流式事件
        """
        self.logger.logger.info(f"[_stream_oai_operator] Starting stream with instruction: {instruction[:100]}...")
        
        try:
            event_count = 0
            complete_received = False
            
            # 调用 OAI Operator 的流式方法
            async for event in self.oai_operator_agent.stream_execute(
                instruction=instruction,
                screenshot_path=screenshot_path,
                system_prompt=self.oai_operator_system_prompt,
                logging_dir=logging_dir
            ):
                event_count += 1
                event_type = event.get("type")
                self.logger.logger.info(f"[_stream_oai_operator] Event #{event_count}: {event_type}")

                # 转发 reasoning 事件
                if event_type == "reasoning_delta":
                    yield {
                        "type": "reasoning_delta",
                        "content": event.get("content", "")
                    }

                elif event_type == "reasoning_summary":
                    yield {
                        "type": "reasoning_summary",
                        "content": event.get("content", "")
                    }

                # 转换 action 为 CUA 格式
                elif event_type == "action":
                    airun_action = event.get("action", {})
                    self.logger.logger.info(f"[_stream_oai_operator] Received action: {airun_action}")

                    # 直接使用 action（现在已是 CUA 格式）
                    yield {
                        "type": "tool_call",
                        "action": airun_action
                    }

                # 转发 metadata
                elif event_type == "metadata":
                    self.logger.logger.info(f"[_stream_oai_operator] Received metadata: {event.get('content', {})}")
                    yield event

                # 转发 complete
                elif event_type == "complete":
                    self.logger.logger.info(f"[_stream_oai_operator] Received complete event: {event.get('content', {})}")
                    complete_received = True
                    yield event

                # 转发 error
                elif event_type == "error":
                    self.logger.logger.error(f"[_stream_oai_operator] Received error: {event.get('content', '')}")
                    yield event
                    return

                else:
                    self.logger.logger.warning(f"[_stream_oai_operator] Unknown event type: {event_type}")

            # 检查是否收到了 complete 事件
            if not complete_received:
                error_msg = f"Stream ended without complete event. Received {event_count} events total."
                self.logger.logger.error(f"[_stream_oai_operator] {error_msg}")
                
                # 生成一个错误的 complete 事件
                yield {
                    "type": "error",
                    "content": error_msg
                }
            else:
                self.logger.logger.info(f"[_stream_oai_operator] Stream completed successfully with {event_count} events")

        except Exception as e:
            error_msg = f"Exception in _stream_oai_operator: {str(e)}"
            self.logger.logger.error(error_msg)
            import traceback
            traceback.print_exc()
            
            yield {
                "type": "error",
                "content": error_msg
            }

    async def _convert_sync_to_stream(
        self,
        response: Dict[str, Any],
        complete_flag: bool,
        token_usage: Dict[str, int]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        将同步 agent 的返回值转换为流式事件

        Args:
            response: AI_Run 格式的 action
            complete_flag: 是否完成
            token_usage: Token 使用统计

        Yields:
            流式事件
        """
        # 直接使用 response（现在已是 CUA 格式）
        action_summary = str(response.get('type', 'unknown_action'))

        # 模拟流式输出 - 直接返回 action
        # (未来可以改进为真正的流式)
        yield {
            "type": "tool_call",
            "action": response
        }

        # 返回 metadata
        yield {
            "type": "metadata",
            "content": {
                "token_usage": token_usage,
                "action_summary": action_summary,
                "complete_flag": complete_flag
            }
        }

        # 返回 complete
        yield {
            "type": "complete",
            "content": {
                "action": response,
                "action_summary": action_summary,
                "complete_flag": complete_flag,
                "token_usage": token_usage
            }
        }


if __name__ == "__main__":
    import asyncio

    async def test():
        actor = TeachmodeActorAsync(
            llm_model="computer-use-preview",
            api_keys={"OPENAI_API_KEY": "test"}
        )

        print("TeachmodeActorAsync initialized successfully")

    asyncio.run(test())
