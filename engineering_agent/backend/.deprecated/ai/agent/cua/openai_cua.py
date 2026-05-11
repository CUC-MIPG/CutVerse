"""
OpenAI Computer Use Agent 的具体实现
基于 OpenAI responses API (computer-use-preview)，并以流式方式把关键事件抛给上层。
"""
import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional, AsyncGenerator

from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

# 日志目录 - 优先使用系统临时目录（避免 WSL 跨文件系统 I/O 错误）
def _get_log_dir():
    """获取日志目录，优先使用系统临时目录"""
    import tempfile
    
    # 优先使用环境变量指定的目录
    env_log_dir = os.getenv("CUA_LOG_DIR")
    if env_log_dir:
        try:
            os.makedirs(env_log_dir, exist_ok=True)
            return env_log_dir
        except Exception:
            pass
    
    # 其次尝试使用系统临时目录（WSL 下更稳定）
    try:
        temp_log_dir = os.path.join(tempfile.gettempdir(), "cua_logs")
        os.makedirs(temp_log_dir, exist_ok=True)
        return temp_log_dir
    except Exception:
        pass
    
    # 最后尝试使用当前目录下的 logs
    try:
        local_log_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(local_log_dir, exist_ok=True)
        return local_log_dir
    except Exception:
        return None

LOG_DIR = _get_log_dir()


class OpenAICUA:
    """OpenAI Computer Use Agent 的实现类 (使用 responses API, stream=True)"""

    def __init__(
        self,
        model: str = "computer-use-preview",
        api_key: Optional[str] = None,
        api_base: Optional[str] = None,
    ):
        """
        初始化 OpenAI CUA

        Args:
            model: 使用的模型名称，默认 "computer-use-preview"
            api_key: OpenAI API key
            api_base: API base URL
        """
        self.model_name = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is required.")

        client_kwargs = {"api_key": self.api_key}
        if api_base:
            client_kwargs["base_url"] = api_base

        # 使用异步客户端，支持 stream
        self.client = AsyncOpenAI(**client_kwargs)

    def _prepare_input(
        self, messages: List[Dict[str, Any]], system: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        准备输入格式，转换为 responses API 需要的 input 格式

        Args:
            messages: 消息列表
            system: 系统提示词

        Returns:
            格式化后的输入列表
        """
        formatted_input: List[Dict[str, Any]] = []

        # 如果有系统提示词，作为第一条消息
        if system:
            formatted_input.append(
                {
                    "role": "system",
                    "content": [{"type": "input_text", "text": system}],
                }
            )

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            content_items: List[Dict[str, Any]] = []
            
            # 根据角色选择正确的文本类型
            # user/system 用 input_text，assistant 用 output_text
            text_type = "output_text" if role == "assistant" else "input_text"

            if isinstance(content, str):
                content_items.append({"type": text_type, "text": content})
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, str):
                        content_items.append({"type": text_type, "text": item})
                    elif isinstance(item, dict):
                        # 兼容多种 content item 格式
                        if item.get("type") == "text":
                            content_items.append(
                                {
                                    "type": text_type,
                                    "text": item.get("text", ""),
                                }
                            )
                        elif item.get("type") == "image_url":
                            # 提取 url (只有 user 消息可以有图片)
                            if role != "assistant":
                                url = item.get("image_url", "")
                                if isinstance(url, dict):
                                    url = url.get("url", "")
                                if url:
                                    content_items.append(
                                        {
                                            "type": "input_image",
                                            "image_url": url,
                                        }
                                    )
                        elif item.get("type") in ("input_text", "input_image", "output_text"):
                            # 已经是正确格式，但需要检查角色匹配
                            if item.get("type") == "input_text" and role == "assistant":
                                # 修正：assistant 应该用 output_text
                                content_items.append({"type": "output_text", "text": item.get("text", "")})
                            elif item.get("type") == "output_text" and role != "assistant":
                                # 修正：非 assistant 应该用 input_text
                                content_items.append({"type": "input_text", "text": item.get("text", "")})
                            else:
                                content_items.append(item)

            formatted_input.append(
                {
                    "role": role,
                    "content": content_items,
                }
            )

        return formatted_input

    async def generate_action(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        display_width: int = 1024,
        display_height: int = 768,
        environment: str = "windows",
        task_id: Optional[str] = None,
        project_manager: Optional[Any] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        生成 action，使用 OpenAI responses API（流式），并把事件流式返回给上层。

        Args:
            task_id: 可选的任务 ID，如果提供则日志会保存到 {LOG_DIR}/{task_id}/ 子目录
            project_manager: 可选的 ProjectManager 实例，如果提供则使用它保存日志

        Yields（典型几类）：
            - {"type": "reasoning_delta", "content": str}
            - {"type": "reasoning_summary", "content": str}
            - {"type": "tool_call", "action": {"action_type", "button", "x", "y"}}
            - {"type": "final", "output": {...}}  # 全量结果摘要
            - {"type": "status", "content": "Done"} / {"type": "error", "content": "..."}
        """
        # 准备 input
        inputs = self._prepare_input(messages, system)

        # 准备工具配置
        tools_config = [
            {
                "type": "computer_use_preview",
                "display_width": display_width,
                "display_height": display_height,
                "environment": environment,
            }
        ]

        # ========== 落盘日志：记录发给 OpenAI 的输入 ==========
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        # 优先使用 ProjectManager，其次使用 LOG_DIR
        use_project_manager = project_manager is not None
        if use_project_manager:
            log_file = None  # 稍后通过 project_manager 保存
        elif LOG_DIR:
            if task_id:
                log_dir = os.path.join(LOG_DIR, task_id)
                os.makedirs(log_dir, exist_ok=True)
            else:
                log_dir = LOG_DIR
            log_file = os.path.join(log_dir, f"cua_{timestamp}.json")
        else:
            log_file = None
        
        # 为了日志可读，把 image base64 截断显示
        def truncate_images(obj):
            if isinstance(obj, dict):
                result = {}
                for k, v in obj.items():
                    if k in ("image_url", "image_base64") and isinstance(v, str) and len(v) > 200:
                        result[k] = f"{v[:100]}...[truncated, total {len(v)} chars]"
                    else:
                        result[k] = truncate_images(v)
                return result
            elif isinstance(obj, list):
                return [truncate_images(item) for item in obj]
            else:
                return obj
        
        log_data = {
            "timestamp": timestamp,
            "model": self.model_name,
            "tools_config": tools_config,
            "display_width": display_width,
            "display_height": display_height,
            "environment": environment,
            "input_messages_count": len(messages),
            "system_prompt": system[:500] + "..." if system and len(system) > 500 else system,
            "formatted_input": truncate_images(inputs),
            "events": [],
            "final_output": None,
            "error": None,
        }
        
        print(f"[DEBUG] OpenAICUA.generate_action: model={self.model_name}")
        print(f"[DEBUG] OpenAICUA.generate_action: display_width={display_width}, display_height={display_height}, environment={environment}")
        print(f"[DEBUG] OpenAICUA.generate_action: input has {len(inputs)} messages")
        for i, inp in enumerate(inputs):
            role = inp.get("role", "?")
            content = inp.get("content", [])
            content_types = [c.get("type", "?") for c in content] if isinstance(content, list) else ["string"]
            print(f"[DEBUG] OpenAICUA.generate_action: input[{i}] role={role}, content_types={content_types}")
        print(f"[DEBUG] OpenAICUA.generate_action: log file={log_file or 'disabled'}")

        try:
            # 调用 responses API，开启 stream
            stream = await self.client.responses.create(
                model=self.model_name,
                tools=tools_config,
                input=inputs,
                reasoning={"summary": "concise"},
                truncation="auto",
                stream=True,
                **kwargs,
            )

            async for event in stream:
                # 安全兜底
                event_type = getattr(event, "type", None)
                if not event_type:
                    continue

                # 记录所有事件到日志
                log_data["events"].append({"event_type": event_type})

                # 1. reasoning 流式增量
                if event_type == "response.reasoning_summary_text.delta":
                    delta = getattr(event, "delta", None)
                    if isinstance(delta, str) and delta:
                        print(f"[DEBUG] OpenAICUA: reasoning_delta: {delta[:100]}...")
                        yield {
                            "type": "reasoning_delta",
                            "content": delta,
                        }

                # 2. reasoning 最终 summary
                elif event_type == "response.reasoning_summary_text.done":
                    text = getattr(event, "text", None)
                    if text:
                        print(f"[DEBUG] OpenAICUA: reasoning_summary: {text[:200]}...")
                        yield {
                            "type": "reasoning_summary",
                            "content": text,
                        }

                # 3. computer_call 的结果
                # 注意：只在 "response.output_item.done" 时 yield，避免重复执行
                # "response.output_item.added" 会先触发一次，但此时 status 可能还不是 completed
                elif event_type == "response.output_item.done":
                    item = getattr(event, "item", None)
                    if (
                        item is not None
                        and getattr(item, "type", None) == "computer_call"
                        and getattr(item, "status", None) == "completed"
                    ):
                        action = getattr(item, "action", None)
                        if action is not None:
                            action_type = getattr(action, "type", None)
                            button = getattr(action, "button", None)
                            x = getattr(action, "x", None)
                            y = getattr(action, "y", None)
                            tool_call_data = {
                                "action_type": action_type,
                                "button": button,
                                "x": x,
                                "y": y,
                            }
                            print(f"[DEBUG] OpenAICUA: tool_call (done): {tool_call_data}")
                            log_data["events"][-1]["tool_call"] = tool_call_data
                            yield {
                                "type": "tool_call",
                                "action": tool_call_data,
                            }

                # 4. 整体 completed，汇总一次 final 结果
                elif event_type == "response.completed":
                    response = getattr(event, "response", None)
                    final_output: Dict[str, Any] = {"summaries": [], "tool_calls": []}

                    if response is not None:
                        output = getattr(response, "output", []) or []
                        for item in output:
                            if getattr(item, "type", None) == "reasoning":
                                summaries = getattr(item, "summary", []) or []
                                for s in summaries:
                                    text = getattr(s, "text", None)
                                    if text:
                                        final_output["summaries"].append(text)
                            elif getattr(item, "type", None) == "computer_call":
                                action = getattr(item, "action", None)
                                if action is not None:
                                    final_output["tool_calls"].append(
                                        {
                                            "action_type": getattr(action, "type", None),
                                            "button": getattr(action, "button", None),
                                            "x": getattr(action, "x", None),
                                            "y": getattr(action, "y", None),
                                        }
                                    )

                    print(f"[DEBUG] OpenAICUA: final_output: summaries={len(final_output['summaries'])}, tool_calls={len(final_output['tool_calls'])}")
                    print(f"[DEBUG] OpenAICUA: final_output details: {json.dumps(final_output, ensure_ascii=False, indent=2)}")
                    log_data["final_output"] = final_output
                    
                    yield {
                        "type": "final",
                        "output": final_output,
                    }

                # 5. 其他事件可以按需转发（这里简单透传类型，方便前端调试）
                else:
                    yield {
                        "type": "event",
                        "event_type": event_type,
                    }

            # 全部结束
            print(f"[DEBUG] OpenAICUA: stream completed, total events={len(log_data['events'])}")
            yield {"type": "status", "content": "Done"}

        except Exception as e:
            print(f"[DEBUG] OpenAICUA: EXCEPTION: {e}")
            log_data["error"] = str(e)
            yield {
                "type": "error",
                "content": str(e),
            }
        finally:
            # 写入日志文件（非阻塞，失败不影响主流程）
            try:
                if use_project_manager and project_manager:
                    # 使用 ProjectManager 保存日志
                    saved_path = project_manager.write_cua_node_log(log_data)
                    print(f"[DEBUG] OpenAICUA: log saved via ProjectManager to {saved_path}")
                elif log_file:
                    # 使用传统方式保存日志
                    with open(log_file, "w", encoding="utf-8") as f:
                        json.dump(log_data, f, ensure_ascii=False, indent=2)
                    print(f"[DEBUG] OpenAICUA: log saved to {log_file}")
            except OSError as e:
                # 捕获 I/O 错误（如 [Errno 5] 跨文件系统问题）
                print(f"[DEBUG] OpenAICUA: failed to save log (I/O error): {e}")
            except Exception as e:
                print(f"[DEBUG] OpenAICUA: failed to save log: {e}")
