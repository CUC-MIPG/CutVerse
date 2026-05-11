"""
OAI Operator Agent - LangChain + LangGraph 版本
使用现代化的 LangChain 架构实现 Computer Use 功能
"""

import json
import base64
from typing import Dict, Any, AsyncGenerator, List, Optional, Type
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import SystemMessage, HumanMessage, AIMessageChunk, ToolMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from ...llm.llm_utils import encode_image
from ...prompt_templates.renderer import render_template


class ComputerUseInput(BaseModel):
    """Computer Use 工具输入模型"""
    action: str = Field(description="操作类型: click, double_click, type, key, scroll, move, screenshot, wait")
    x: Optional[int] = Field(default=None, description="X坐标")
    y: Optional[int] = Field(default=None, description="Y坐标")
    text: Optional[str] = Field(default=None, description="要输入的文本")
    key: Optional[str] = Field(default=None, description="按键名称")
    scroll_x: Optional[int] = Field(default=0, description="水平滚动距离")
    scroll_y: Optional[int] = Field(default=0, description="垂直滚动距离")
    ms: Optional[int] = Field(default=1000, description="等待时间（毫秒）")


class ComputerUseTool(BaseTool):
    """Computer Use 工具 - LangChain 封装"""
    
    name: str = "computer_use"
    description: str = """
    控制计算机界面的工具。可以执行以下操作：
    - click: 点击指定坐标 (需要 x, y)
    - double_click: 双击指定坐标 (需要 x, y)  
    - type: 输入文本 (需要 text)
    - key: 按键 (需要 key，如 'Enter', 'Tab', 'Ctrl+C')
    - scroll: 滚动 (需要 x, y, scroll_x, scroll_y)
    - move: 移动鼠标 (需要 x, y)
    - screenshot: 截图 (无需参数)
    - wait: 等待 (需要 ms)
    """
    args_schema: Type[BaseModel] = ComputerUseInput
    agent: Any = Field(default=None, description="Agent instance reference")
    
    class Config:
        arbitrary_types_allowed = True
    
    def __init__(self, agent_instance):
        super().__init__()
        self.agent = agent_instance
    
    def _run(self, **kwargs) -> str:
        """同步运行（暂不实现）"""
        raise NotImplementedError("请使用 async 版本")
    
    async def _arun(self, **kwargs) -> str:
        """异步执行 Computer Use 操作"""
        try:
            action = kwargs.get("action")
            
            # 构造 AI_Run 格式的 action
            if action == "click":
                result_action = {
                    "action": "CLICK",
                    "value": "",
                    "position": [kwargs.get("x", 0), kwargs.get("y", 0)]
                }
            elif action == "double_click":
                result_action = {
                    "action": "DOUBLE_CLICK", 
                    "value": "",
                    "position": [kwargs.get("x", 0), kwargs.get("y", 0)]
                }
            elif action == "type":
                result_action = {
                    "action": "INPUT",
                    "value": kwargs.get("text", ""),
                    "position": ""
                }
            elif action == "key":
                result_action = {
                    "action": "KEY",
                    "value": kwargs.get("key", ""),
                    "position": ""
                }
            elif action == "scroll":
                scroll_y = kwargs.get("scroll_y", 0)
                direction = "down" if scroll_y > 0 else "up"
                result_action = {
                    "action": "SCROLL",
                    "value": [kwargs.get("scroll_x", 0), scroll_y],
                    "position": [kwargs.get("x", 0), kwargs.get("y", 0)],
                    "direction": direction
                }
            elif action == "move":
                result_action = {
                    "action": "MOVE",
                    "value": "",
                    "position": [kwargs.get("x", 0), kwargs.get("y", 0)]
                }
            elif action == "wait":
                result_action = {
                    "action": "WAIT",
                    "value": kwargs.get("ms", 1000),
                    "position": ""
                }
            elif action == "screenshot":
                result_action = {
                    "action": "SCREENSHOT",
                    "value": "",
                    "position": ""
                }
            else:
                result_action = {
                    "action": "ERROR",
                    "value": f"未知操作类型: {action}",
                    "position": [0, 0]
                }
            
            # 保存结果供后续使用
            self.agent._last_action = result_action
            
            # 返回操作描述
            if action == "click":
                return f"点击坐标 ({kwargs.get('x')}, {kwargs.get('y')})"
            elif action == "type":
                return f"输入文本: {kwargs.get('text', '')[:50]}"
            elif action == "key":
                return f"按键: {kwargs.get('key')}"
            elif action == "scroll":
                return f"滚动 ({kwargs.get('scroll_x', 0)}, {kwargs.get('scroll_y', 0)})"
            else:
                return f"执行操作: {action}"
                
        except Exception as e:
            # 错误处理
            self.agent._last_action = {
                "action": "ERROR",
                "value": str(e),
                "position": [0, 0]
            }
            return f"执行操作失败: {str(e)}"


class OAIOperatorAgentLangChain:
    """
    OAI Operator Agent - LangChain + LangGraph 版本
    
    使用现代化的 LangChain 架构实现 Computer Use 功能
    提供更清晰的流式输出和更好的可扩展性
    """
    
    def __init__(self, api_key, local_cua_model_url="", logger=None):
        self.api_key = api_key
        self.logger = logger
        self._last_action = None
        
        # Action type conversion mapping (保持向后兼容)
        self.action_type_convert = {
            "click": "CLICK",
            "double_click": "DOUBLE_CLICK", 
            "move": "MOVE",
            "scroll": "SCROLL",
            "wait": "WAIT",
            "type": "INPUT",
            "drag": "DRAG",
            "keypress": "KEY",
            "screenshot": "SCREENSHOT",
        }
        
        # 初始化 LangChain 组件
        self._setup_langchain()
    
    def _setup_langchain(self):
        """设置 LangChain 组件"""
        # 初始化 LLM
        self.llm = ChatOpenAI(
            model="gpt-4o",  # 使用支持视觉的模型
            api_key=self.api_key,
            temperature=0.0,
            streaming=True,
            max_tokens=2048
        )
        
        # 创建 Computer Use 工具
        self.computer_tool = ComputerUseTool(agent_instance=self)
        self.tools = [self.computer_tool]
        
        # 创建 ReAct Agent
        self.agent = create_react_agent(self.llm, tools=self.tools)
    
    def execute(self, instruction, screenshot_path, system_prompt, logging_dir):
        """同步执行方法（保持向后兼容）"""
        # 这里可以实现同步包装，或者抛出错误要求使用异步版本
        raise NotImplementedError("请使用 stream_execute 方法进行异步调用")
    
    async def stream_execute(
        self,
        instruction: str,
        screenshot_path: str,
        system_prompt: str,
        logging_dir: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        异步流式执行 Computer Use 操作
        
        Args:
            instruction: 用户指令
            screenshot_path: 截图路径
            system_prompt: 系统提示词
            logging_dir: 日志目录
            
        Yields:
            流式事件:
            - {"type": "reasoning_delta", "content": "..."}
            - {"type": "reasoning_summary", "content": "..."}
            - {"type": "action", "action": {...}}  # AI_Run 格式
            - {"type": "metadata", "content": {...}}
            - {"type": "complete", "content": {...}}
            - {"type": "error", "content": "..."}
        """
        try:
            if self.logger:
                self.logger.logger.info(f"[OAIOperatorAgentLC] 开始流式执行: {instruction[:100]}...")
            
            # 编码截图
            screenshot_base64 = encode_image(screenshot_path)
            
            # 渲染提示词
            prompted_message = render_template(
                "actor_cua_openai/prompt.txt", 
                instruction=instruction
            )
            
            # 记录请求
            if self.logger:
                self.logger.log_text(
                    system_prompt + "\n" + prompted_message, 
                    "actor_oai_operator_langchain_request.log", 
                    logging_dir
                )
            
            # 构建多模态消息
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=[
                    {"type": "text", "text": prompted_message},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/png;base64,{screenshot_base64}"
                    }}
                ])
            ]
            
            # 追踪状态
            reasoning_content = ""
            action_json = None
            complete_flag = False
            reasoning_summary = ""
            
            # 流式执行
            config = {"metadata": {"logging_dir": logging_dir}}
            
            async for message_chunk, metadata in self.agent.astream(
                {"messages": messages},
                stream_mode="messages",
                config=config
            ):
                event_type = getattr(message_chunk, 'type', 'unknown')
                
                if self.logger:
                    self.logger.logger.debug(f"[OAIOperatorAgentLC] 收到事件: {event_type}")
                
                # 1. 处理 AI 推理过程 (AIMessageChunk)
                if isinstance(message_chunk, AIMessageChunk) and message_chunk.content:
                    content = message_chunk.content
                    reasoning_content += content
                    
                    yield {
                        "type": "reasoning_delta",
                        "content": content
                    }
                
                # 2. 处理工具调用结果 (ToolMessage)
                elif isinstance(message_chunk, ToolMessage):
                    # 工具执行完成，获取生成的 action
                    if hasattr(self, '_last_action') and self._last_action:
                        action_json = self._last_action
                        
                        # 发送 action 事件
                        yield {
                            "type": "action",
                            "action": action_json
                        }
                        
                        # 检查是否是停止指令
                        if action_json.get("action") == "STOP":
                            complete_flag = True
                    
                    # 工具调用的输出作为推理摘要
                    if message_chunk.content:
                        reasoning_summary = message_chunk.content[:200]
            
            # 构建最终结果
            if not action_json:
                # 如果没有工具调用，可能是纯文本回复
                action_json = {
                    "action": "ERROR",
                    "value": "No action generated",
                    "position": [0, 0]
                }
            
            # Token 使用情况（模拟）
            token_usage = {"gpt-4o": 100}  # 实际应该从 LangChain 获取
            
            # 发送推理摘要
            if reasoning_content and not reasoning_summary:
                reasoning_summary = reasoning_content[:200] + "..."
            
            if reasoning_summary:
                yield {
                    "type": "reasoning_summary", 
                    "content": reasoning_summary
                }
            
            # 发送元数据
            yield {
                "type": "metadata",
                "content": {
                    "token_usage": token_usage,
                    "complete_flag": complete_flag,
                    "reasoning_summary": reasoning_summary
                }
            }
            
            # 发送完成事件
            yield {
                "type": "complete",
                "content": {
                    "action": action_json,
                    "complete_flag": complete_flag,
                    "token_usage": token_usage,
                    "reasoning_summary": reasoning_summary
                }
            }
            
            # 记录最终结果
            if self.logger:
                self.logger.log_json(
                    {
                        "action": action_json,
                        "reasoning": reasoning_content,
                        "complete_flag": complete_flag
                    },
                    "actor_oai_operator_langchain_result.json",
                    logging_dir
                )
                
        except Exception as e:
            error_msg = f"LangChain OAI Operator 执行失败: {str(e)}"
            if self.logger:
                self.logger.logger.error(error_msg)
                self.logger.log_error(e, {"mode": "oai-operator-langchain"}, target_dir=logging_dir)
            
            yield {
                "type": "error",
                "content": error_msg
            }
    
    def _parse_response(self, response, prompted_message, logging_dir):
        """保持向后兼容的响应解析方法"""
        # 在新架构中，这个方法主要用于兼容性
        if hasattr(self, '_last_action') and self._last_action:
            return self._last_action
        
        return {
            "action": "ERROR",
            "value": "No action parsed",
            "position": [0, 0]
        }
    
    def _parse_computer_call(self, computer_call_part, prompted_message, logging_dir):
        """保持向后兼容的计算机调用解析方法"""
        # 在新架构中，工具调用由 LangChain 处理
        return self._last_action or {
            "action": "ERROR", 
            "value": "No computer call parsed",
            "position": [0, 0]
        }


# 向后兼容：创建别名
OAIOperatorAgent = OAIOperatorAgentLangChain


# 测试代码
if __name__ == "__main__":
    import asyncio
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    async def test_langchain_agent():
        """测试 LangChain 版本的 OAI Operator Agent"""
        
        # 创建模拟的 logger
        class MockLogger:
            def __init__(self):
                pass
            def log_text(self, text, filename, directory):
                print(f"LOG: {filename} -> {text[:100]}...")
            def log_json(self, data, filename, directory):  
                print(f"LOG JSON: {filename} -> {json.dumps(data, ensure_ascii=False)[:100]}...")
            def log_error(self, error, context, target_dir):
                print(f"LOG ERROR: {error}")
            
            @property
            def logger(self):
                return self
                
            def info(self, msg):
                print(f"INFO: {msg}")
            def debug(self, msg):
                print(f"DEBUG: {msg}")
            def error(self, msg):
                print(f"ERROR: {msg}")
        
        # 初始化 Agent
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("请设置 OPENAI_API_KEY 环境变量")
            return
        
        agent = OAIOperatorAgentLangChain(
            api_key=api_key,
            logger=MockLogger()
        )
        
        print("=" * 60)
        print("测试 LangChain + LangGraph 版本的 OAI Operator Agent")
        print("=" * 60)
        
        # 创建测试截图文件（1x1 像素的 PNG）
        test_screenshot = "test_screenshot.png"
        with open(test_screenshot, "wb") as f:
            # 1x1 透明 PNG
            f.write(base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
            ))
        
        # 测试指令
        instruction = "点击屏幕中央的提交按钮"
        system_prompt = "你是一个计算机操作专家，能够理解屏幕内容并执行相应操作。"
        
        print(f"指令: {instruction}")
        print("开始流式执行...")
        print("-" * 40)
        
        try:
            async for event in agent.stream_execute(
                instruction=instruction,
                screenshot_path=test_screenshot,
                system_prompt=system_prompt,
                logging_dir="./test_logs"
            ):
                event_type = event.get("type")
                content = event.get("content", "")
                
                if event_type == "reasoning_delta":
                    print(f"💭 思考: {content}", end="", flush=True)
                elif event_type == "reasoning_summary":
                    print(f"\n📝 摘要: {content}")
                elif event_type == "action":
                    action = event.get("action", {})
                    print(f"🎯 操作: {action}")
                elif event_type == "metadata":
                    metadata = content
                    print(f"📊 元数据: {metadata}")
                elif event_type == "complete":
                    result = content
                    print(f"✅ 完成: {result}")
                elif event_type == "error":
                    print(f"❌ 错误: {content}")
                else:
                    print(f"📦 事件[{event_type}]: {content}")
        
        except Exception as e:
            print(f"❌ 测试失败: {e}")
        
        finally:
            # 清理测试文件
            if os.path.exists(test_screenshot):
                os.remove(test_screenshot)
        
        print("\n" + "=" * 60)
        print("测试完成")
    
    # 运行测试
    asyncio.run(test_langchain_agent())