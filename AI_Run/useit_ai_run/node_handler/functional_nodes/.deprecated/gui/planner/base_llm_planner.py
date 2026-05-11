from typing import Dict, List, Optional, Tuple

from useit_ai_run.utils.logger_utils import LoggerUtils
from useit_ai_run.llm_utils import UnifiedClient

# 保持向后兼容的导入
try:
    from ..llm.run_llm import run_llm
except ImportError:
    run_llm = None


class BaseLLMPlanner:
    """
    Base class for LLM-backed planners.
    
    已迁移至使用统一LLM调用接口。
    提供共享配置、日志记录和统一的LLM调用辅助函数。
    """

    def __init__(
        self,
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0,
        print_usage: bool = False,
        api_keys: dict | None = None,
        screen_max_side_length: int | None = 1024,
        component_name: str = "BaseLLMPlanner",
    ) -> None:
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

        self.print_usage = print_usage
        self.total_token_usage = 0
        self.total_cost = 0

        self.api_keys = api_keys or {}
        self.screen_max_side_length = screen_max_side_length

        self.system_prompt = "You are a helpful assistant."

        # Initialize logger with the given component name
        self.logger = LoggerUtils(component_name=component_name)
        
        # 初始化统一LLM客户端
        self._setup_unified_client()
    
    def _setup_unified_client(self):
        """设置统一LLM客户端"""
        try:
            # 从api_keys中获取合适的API key
            api_key = None
            for key_name in ["OPENAI_API_KEY", "openai_api_key", "api_key"]:
                if key_name in self.api_keys:
                    api_key = self.api_keys[key_name]
                    break
            
            self.llm_client = UnifiedClient(
                model=self.model,
                api_key=api_key,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                session_id=f"{self.__class__.__name__}_{id(self)}"
            )
            
        except Exception as e:
            self.logger.logger.error(f"Failed to setup unified LLM client: {e}")
            self.llm_client = None

    def call_llm(
        self,
        messages: List[Dict],
        system_prompt: str,
        llm_model: str,
        log_base_name: str,
        logging_dir: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        tools: Optional[list] = None,
    ) -> Tuple[Optional[str], Dict[str, int]]:
        """
        调用LLM并记录请求/响应到日志目录（使用统一接口）

        - messages: 聊天消息列表或多模态段列表
        - system_prompt: 系统提示字符串
        - llm_model: 要使用的模型标识符
        - log_base_name: 请求/响应文件的基本名称
        - logging_dir: 日志目录
        - max_tokens/temperature: 可选覆盖（默认为self值）
        """

        use_max_tokens = self.max_tokens if max_tokens is None else max_tokens
        use_temperature = self.temperature if temperature is None else temperature

        data_to_log = {
            "messages": messages,
            "system_prompt": system_prompt,
            "llm_model": llm_model,
            "max_tokens": use_max_tokens,
            "temperature": use_temperature,
            "tools": tools,
        }

        self.logger.log_json(
            data_to_log, f"{log_base_name}_request.json", logging_dir
        )

        try:
            # 尝试使用统一LLM客户端
            if self.llm_client:
                import asyncio
                
                # 转换消息格式 - 从字典列表转换为interleave list
                interleave_messages = []
                for msg in messages:
                    if isinstance(msg, dict) and "content" in msg:
                        content = msg["content"]
                        if isinstance(content, list):
                            # 多模态内容
                            for item in content:
                                if isinstance(item, str):
                                    interleave_messages.append(item)
                                elif isinstance(item, dict):
                                    if item.get("type") == "text":
                                        interleave_messages.append(item.get("text", ""))
                                    elif item.get("type") == "image_url":
                                        interleave_messages.append("[图片]")  # 简化处理
                        else:
                            interleave_messages.append(str(content))
                    else:
                        interleave_messages.append(str(msg))
                
                # 异步调用
                async def _call():
                    response = await self.llm_client.call(
                        messages=interleave_messages,
                        system_prompt=system_prompt
                    )
                    return response
                
                # 运行异步调用
                try:
                    loop = asyncio.get_event_loop()
                    response = loop.run_until_complete(_call())
                except RuntimeError:
                    # 如果没有事件循环，创建一个新的
                    response = asyncio.run(_call())
                
                # 更新统计
                self.total_token_usage += response.token_usage.total_tokens
                self.total_cost += response.token_usage.cost
                
                # 记录响应
                response_data = {
                    "response": response.content,
                    "token_usage": response.token_usage.total_tokens,
                    "model": llm_model,
                    "cost": response.token_usage.cost
                }
                
                self.logger.log_json(
                    response_data, f"{log_base_name}_response.json", logging_dir
                )
                
                return response.content, {llm_model: response.token_usage.total_tokens}
            
            # 回退到原始run_llm（如果可用）
            elif run_llm is not None:
                llm_response, token_usage_dict = run_llm(
                    messages=messages,
                    system=system_prompt,
                    llm=llm_model,
                    max_tokens=use_max_tokens,
                    temperature=use_temperature,
                    api_keys=self.api_keys,
                    tools=tools,
                )

                self.logger.log_json(
                    llm_response, f"{log_base_name}_response.json", logging_dir
                )

                return llm_response, token_usage_dict
            
            else:
                error_msg = "No LLM client available (统一客户端和原始run_llm都不可用)"
                self.logger.logger.error(error_msg)
                return error_msg, {llm_model: 0}
                
        except Exception as e:
            error_msg = f"LLM调用失败: {str(e)}"
            self.logger.logger.error(error_msg)
            return error_msg, {llm_model: 0}
