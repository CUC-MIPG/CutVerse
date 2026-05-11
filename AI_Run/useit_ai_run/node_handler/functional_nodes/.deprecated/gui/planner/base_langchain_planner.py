"""
基于统一LLM接口的 Planner 基类
提供现代化的流式输出和标准化的架构

已迁移至使用统一LLM调用接口
"""

import json
import os
import time
from typing import Dict, Any, List, Optional, AsyncGenerator
from abc import ABC, abstractmethod

from useit_ai_run.utils.logger_utils import LoggerUtils
from useit_ai_run.llm_utils import UnifiedClient, MessageBuilder, StreamChunk, LLMResponse
from useit_ai_run.llm_utils.llm_utils import resize_down_screenshot


class BaseLangChainPlanner(ABC):
    """
    基于 LangChain 的 Planner 基类
    
    提供:
    - 标准化的 LangChain 集成
    - 流式输出支持
    - 统一的日志记录
    - 灵活的模型配置
    """
    
    def __init__(
        self,
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0.0,
        api_keys: Optional[Dict] = None,
        screen_max_side_length: Optional[int] = 1024,
        component_name: str = "BaseLangChainPlanner",
        streaming: bool = True,
    ):
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.api_keys = api_keys or {}
        self.screen_max_side_length = screen_max_side_length
        self.streaming = streaming
        
        # 统计信息
        self.total_token_usage = 0
        self.total_cost = 0.0
        
        # 初始化日志
        self.logger = LoggerUtils(component_name=component_name)
        
        # 初始化统一LLM客户端
        self._setup_llm()
    
    def _setup_llm(self):
        """设置统一LLM客户端"""
        try:
            # 获取API Key
            api_key = (
                self.api_keys.get("OPENAI_API_KEY") or
                self.api_keys.get("openai_api_key") or
                os.getenv("OPENAI_API_KEY")
            )

            # 创建统一客户端
            self.llm_client = UnifiedClient(
                model=self.model,
                api_key=api_key,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                session_id=f"{self.__class__.__name__}_{id(self)}"
            )

            self.logger.logger.info(f"[{self.__class__.__name__}] 初始化统一LLM客户端: {self.model}")

        except Exception as e:
            self.logger.logger.error(f"[{self.__class__.__name__}] LLM 初始化失败: {e}")
            raise
    
    def _prepare_screenshot(self, screenshot_path: str, logging_dir: str) -> str:
        """准备截图（调整大小）"""
        if not screenshot_path or not os.path.exists(screenshot_path):
            raise ValueError(f"截图文件不存在: {screenshot_path}")
        
        if self.screen_max_side_length:
            resized_path = os.path.join(logging_dir, f"resized_screenshot_{int(time.time())}.png")
            resized_path = resize_down_screenshot(
                screenshot_path, resized_path, self.screen_max_side_length
            )
            return resized_path
        else:
            return screenshot_path
    
    def _create_multimodal_message(
        self,
        text_content: str,
        screenshot_path: Optional[str] = None
    ):
        """创建多模态消息（返回 LangChain HumanMessage 对象，content 为 interleave list）"""
        from langchain_core.messages import HumanMessage

        content = []

        if text_content:
            content.append(text_content)

        if screenshot_path:
            try:
                if os.path.exists(screenshot_path):
                    content.append(screenshot_path)
                    self.logger.logger.debug(f"[{self.__class__.__name__}] 添加截图到消息: {screenshot_path}")
                else:
                    self.logger.logger.warning(f"[{self.__class__.__name__}] 截图文件不存在: {screenshot_path}")

            except Exception as e:
                self.logger.logger.error(f"[{self.__class__.__name__}] 处理截图失败: {e}")

        # 返回 LangChain 标准消息对象，content 是 interleave list
        return HumanMessage(content=content)
    
    async def call_llm_streaming(
        self,
        messages: List[Any],
        system_prompt: str,
        log_base_name: str,
        logging_dir: str,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式调用LLM（使用统一接口）
        
        Yields:
            - {"type": "token", "content": "..."}
            - {"type": "reasoning_delta", "content": "..."}  
            - {"type": "complete", "content": {...}}
            - {"type": "error", "content": "..."}
        """
        try:
            # 提取 LangChain 消息的 content (interleave list)
            # 现在所有消息都应该是 LangChain 消息对象，content 字段是 interleave list
            unified_messages = []
            for msg in messages:
                if hasattr(msg, 'content'):
                    # LangChain 消息对象，content 是 interleave list
                    if isinstance(msg.content, list):
                        # 展开 interleave list 中的内容
                        unified_messages.extend(msg.content)
                    else:
                        # 单个字符串
                        unified_messages.append(msg.content)
                else:
                    # 兼容：如果不是 LangChain 消息对象，直接添加
                    unified_messages.append(msg)

            # 记录请求（在转换之后，这样记录的是实际发送的 interleave list）
            request_data = {
                "messages": unified_messages,
                "system_prompt": system_prompt,
                "model": self.model,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature
            }

            self.logger.log_json(
                request_data, f"{log_base_name}_request.json", logging_dir
            )

            # 收集完整响应
            full_content = []
            
            # 使用统一客户端进行流式调用
            async for chunk in self.llm_client.stream(unified_messages, system_prompt):
                if chunk.chunk_type == "text":
                    content = chunk.content
                    full_content.append(content)
                    
                    # 发送流式 reasoning_delta
                    yield {
                        "type": "reasoning_delta", 
                        "content": content
                    }
                elif chunk.chunk_type == "complete":
                    # 完整响应
                    full_response = "".join(full_content)
                    
                    # 记录响应
                    token_usage = chunk.metadata.get("token_usage")
                    response_data = {
                        "response": full_response,
                        "token_count": token_usage.total_tokens if token_usage else 0,
                        "model": self.model
                    }
                    
                    self.logger.log_json(
                        response_data, f"{log_base_name}_response.json", logging_dir
                    )
                    
                    # 更新统计
                    if token_usage:
                        self.total_token_usage += token_usage.total_tokens
                        self.total_cost += token_usage.cost
                    
                    # 解析响应
                    parsed_response = self._parse_response(full_response)
                    
                    # 发送完成事件
                    yield {
                        "type": "complete",
                        "content": {
                            "response": full_response,
                            "parsed": parsed_response,
                            "token_usage": {self.model: token_usage.total_tokens if token_usage else 0},
                            "total_tokens": token_usage.total_tokens if token_usage else 0
                        }
                    }
                elif chunk.chunk_type == "error":
                    yield {
                        "type": "error",
                        "content": chunk.content
                    }
            
        except Exception as e:
            error_msg = f"LLM 流式调用失败: {str(e)}"
            self.logger.logger.error(f"[{self.__class__.__name__}] {error_msg}")
            
            yield {
                "type": "error",
                "content": error_msg
            }
    
    async def call_llm(
        self,
        messages: List[Any],
        system_prompt: str,
        log_base_name: str,
        logging_dir: str,
    ) -> Dict[str, Any]:
        """
        非流式调用LLM（使用统一接口）
        
        Returns:
            包含响应和token统计的字典
        """
        try:
            # 提取 LangChain 消息的 content (interleave list)
            # 现在所有消息都应该是 LangChain 消息对象，content 字段是 interleave list
            unified_messages = []
            for msg in messages:
                if hasattr(msg, 'content'):
                    # LangChain 消息对象，content 是 interleave list
                    if isinstance(msg.content, list):
                        # 展开 interleave list 中的内容
                        unified_messages.extend(msg.content)
                    else:
                        # 单个字符串
                        unified_messages.append(msg.content)
                else:
                    # 兼容：如果不是 LangChain 消息对象，直接添加
                    unified_messages.append(msg)

            # 记录请求（在转换之后，这样记录的是实际发送的 interleave list）
            request_data = {
                "messages": unified_messages,
                "system_prompt": system_prompt,
                "model": self.model
            }

            self.logger.log_json(
                request_data, f"{log_base_name}_request.json", logging_dir
            )

            # 使用统一客户端调用
            response = await self.llm_client.call(unified_messages, system_prompt)
            
            # 记录响应
            response_data = {
                "response": response.content,
                "token_count": response.token_usage.total_tokens,
                "model": self.model
            }
            
            self.logger.log_json(
                response_data, f"{log_base_name}_response.json", logging_dir
            )
            
            # 更新统计
            self.total_token_usage += response.token_usage.total_tokens
            self.total_cost += response.token_usage.cost
            
            # 解析响应
            parsed_response = self._parse_response(response.content)
            
            return {
                "response": response.content,
                "parsed": parsed_response,
                "token_usage": {self.model: response.token_usage.total_tokens},
                "total_tokens": response.token_usage.total_tokens
            }
            
        except Exception as e:
            error_msg = f"LLM 调用失败: {str(e)}"
            self.logger.logger.error(f"[{self.__class__.__name__}] {error_msg}")
            raise RuntimeError(error_msg)
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """
        解析 LLM 响应
        子类应该重写此方法来处理特定的响应格式
        """
        try:
            # 尝试解析 JSON
            if response.strip().startswith("{"):
                return json.loads(response.strip())
            
            # 寻找 JSON 块
            import re
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            
            # 寻找第一个 { 到最后一个 }
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
            
            # 如果无法解析 JSON，返回原始文本
            return {"raw_response": response}
            
        except json.JSONDecodeError as e:
            self.logger.logger.warning(f"[{self.__class__.__name__}] JSON 解析失败: {e}")
            return {"raw_response": response, "parse_error": str(e)}
    
    @abstractmethod
    async def plan_streaming(self, **kwargs) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式规划方法 - 子类必须实现
        
        应该 yield:
        - {"type": "status", "content": "..."}
        - {"type": "reasoning_delta", "content": "..."} 
        - {"type": "plan_complete", "content": {...}}
        """
        pass
    
    @abstractmethod
    async def plan(self, **kwargs) -> Dict[str, Any]:
        """
        同步规划方法 - 子类必须实现
        """
        pass
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        # 从统一客户端获取统计信息
        client_stats = self.llm_client.get_stats() if hasattr(self, 'llm_client') else {}
        
        return {
            "total_token_usage": self.total_token_usage,
            "total_cost": self.total_cost,
            "model": self.model,
            "component": self.__class__.__name__,
            "unified_client_stats": client_stats
        }


class PlannerConfig:
    """Planner 配置管理"""
    
    @staticmethod
    def get_planner_mode() -> str:
        """
        获取 Planner 模式
        
        环境变量 PLANNER_MODE:
        - legacy: 使用原始版本
        - langchain: 使用 LangChain 版本（推荐）
        """
        return os.getenv("PLANNER_MODE", "langchain").lower()
    
    @staticmethod
    def should_use_langchain() -> bool:
        """是否使用 LangChain 版本"""
        return PlannerConfig.get_planner_mode() == "langchain"


if __name__ == "__main__":
    # 测试基类
    import asyncio
    from langchain_core.messages import HumanMessage
    
    class TestPlanner(BaseLangChainPlanner):
        async def plan_streaming(self, query: str = "test") -> AsyncGenerator[Dict[str, Any], None]:
            messages = [HumanMessage(content=query)]
            
            async for event in self.call_llm_streaming(
                messages=messages,
                system_prompt="你是一个测试助手，请简短回答。",
                log_base_name="test_planner",
                logging_dir="./test_logs"
            ):
                yield event
        
        async def plan(self, query: str = "test") -> Dict[str, Any]:
            messages = [HumanMessage(content=query)]
            
            result = await self.call_llm(
                messages=messages,
                system_prompt="你是一个测试助手，请简短回答。",
                log_base_name="test_planner_sync",
                logging_dir="./test_logs"
            )
            
            return result
    
    async def test_base_planner():
        print("=" * 60)
        print("测试基于 LangChain 的 Planner 基类")
        print("=" * 60)
        
        try:
            planner = TestPlanner(
                model="gpt-4o-mini",
                component_name="TestPlanner"
            )
            
            print("1. 测试流式规划...")
            async for event in planner.plan_streaming("什么是人工智能？请用一句话回答。"):
                print(f"  {event['type']}: {event.get('content', '')[:100]}...")
            
            print("\n2. 测试同步规划...")
            result = await planner.plan("什么是机器学习？请用一句话回答。")
            print(f"  结果: {result.get('response', '')[:100]}...")
            
            print(f"\n3. 统计信息: {planner.get_stats()}")
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
    
    # 运行测试
    # asyncio.run(test_base_planner())
    print("BaseLangChainPlanner 已创建，可以运行 python 文件来测试。")