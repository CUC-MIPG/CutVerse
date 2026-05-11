import json
from typing import AsyncGenerator, Dict, Any
from openai import OpenAI, AsyncOpenAI
from ...llm.llm_utils import encode_image
from ...prompt_templates.renderer import render_template


class OAIOperatorAgent:
    def __init__(self, api_key, local_cua_model_url="", logger=None):
        self.client = OpenAI(api_key=api_key)
        self.async_client = AsyncOpenAI(api_key=api_key)  # For streaming
        self.logger = logger
        
        # Action type conversion mapping
        self.action_type_convert = {
            "click": "CLICK",
            "double_click": "DOUBLE_CLICK", 
            "move": "MOVE",
            "scroll": "SCROLL",
            "wait": "WAIT",
            # "type": "TYPE",
            "type": "INPUT",
            "drag": "DRAG",
            "keypress": "KEY",
            "screenshot": "SCREENSHOT",
        }
    
    def execute(self, instruction, screenshot_path, system_prompt, logging_dir):
        """Execute OAI Operator agent action"""
        
        # Configuration
        DISPLAY_WIDTH = 1920
        DISPLAY_HEIGHT = 1080
        ENVIRONMENT = "windows"
        
        screenshot_base64 = encode_image(screenshot_path)
        prompted_message = render_template("actor_cua_openai/prompt.txt", instruction=instruction)
        
        if self.logger:
            self.logger.log_text(system_prompt + "\n" + prompted_message, "actor_oai_operator_request.log", logging_dir)
        
        try:
            response = self.client.responses.create(
                model="computer-use-preview",
                tools=[{
                    "type": "computer_use_preview",
                    "display_width": DISPLAY_WIDTH,
                    "display_height": DISPLAY_HEIGHT,
                    "environment": ENVIRONMENT
                }],
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": [
                        {"type": "input_text", "text": prompted_message},
                        {"type": "input_image", "image_url": f"data:image/png;base64,{screenshot_base64}"}
                    ]},
                ],
                reasoning={"generate_summary": "concise"},
                truncation="auto", 
                temperature=0.0
            )


            action_json = self._parse_response(response, prompted_message, logging_dir)
            complete_flag = action_json.get("action") == "STOP"

            # Log raw response, parsed action
            if self.logger:
                self.logger.log_json({"response": str(response)}, "actor_oai_operator_raw_response.json", logging_dir)

            # dev: faster response to skip llm calling
            if False:
                action_json = {
                    "action": "CLICK",
                    "value": "",
                    "position": [1, 1]
                }
                complete_flag = True
                # No actual LLM call, so no token usage
                token_usage = {}

            total_tokens = response.usage.total_tokens
            model = response.model

            if total_tokens:
                token_usage = {model: total_tokens}
            else:
                token_usage = {}

            return action_json, complete_flag, token_usage
            
        except Exception as e:
            error_msg = f"Error processing oai-operator response: {e}"
            if self.logger:
                self.logger.logger.error(error_msg)
                self.logger.log_error(e, {"mode": "oai-operator"}, target_dir=logging_dir)
            
            return {"action": "ERROR", "value": str(e), "position": [0, 0]}, False, {}

    async def stream_execute(
        self,
        instruction: str,
        screenshot_path: str,
        system_prompt: str,
        logging_dir: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        异步流式执行 OAI Operator agent

        Yields:
            流式事件:
            - {"type": "reasoning_delta", "content": "..."}
            - {"type": "reasoning_summary", "content": "..."}
            - {"type": "action", "action": {...}}  # AI_Run 格式
            - {"type": "metadata", "content": {...}}
            - {"type": "complete", "content": {...}}
            - {"type": "error", "content": "..."}
        """
        import os
        from datetime import datetime
        
        # Configuration
        DISPLAY_WIDTH = 1920
        DISPLAY_HEIGHT = 1080
        ENVIRONMENT = "windows"

        screenshot_base64 = encode_image(screenshot_path)
        prompted_message = render_template("actor_cua_openai/prompt.txt", instruction=instruction)

        if self.logger:
            self.logger.log_text(system_prompt + "\n" + prompted_message, "actor_oai_operator_request_stream.log", logging_dir)

        # ========== DEBUG: 落盘 AI 调用的原始输入 ==========
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            debug_input_file = os.path.join(logging_dir, f"ai_call_input_{timestamp}.json")
            
            # 截断 base64（只保留前后各 100 字符）
            screenshot_truncated = f"{screenshot_base64[:100]}...TRUNCATED({len(screenshot_base64)} chars)...{screenshot_base64[-100:]}" if len(screenshot_base64) > 250 else screenshot_base64
            
            debug_input = {
                "timestamp": timestamp,
                "model": "computer-use-preview",
                "display_width": DISPLAY_WIDTH,
                "display_height": DISPLAY_HEIGHT,
                "environment": ENVIRONMENT,
                "instruction": instruction,
                "prompted_message": prompted_message,
                "system_prompt": system_prompt,
                "screenshot_path": screenshot_path,
                "screenshot_base64_length": len(screenshot_base64),
                "screenshot_base64_truncated": screenshot_truncated,
                "input_messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": [
                        {"type": "input_text", "text": prompted_message},
                        {"type": "input_image", "image_url": f"data:image/png;base64,{screenshot_truncated}"}
                    ]},
                ]
            }
            
            with open(debug_input_file, "w", encoding="utf-8") as f:
                json.dump(debug_input, f, ensure_ascii=False, indent=2)
            
            print(f"\n{'='*60}")
            print(f"[OAI OPERATOR DEBUG] AI 调用输入已落盘: {debug_input_file}")
            print(f"[OAI OPERATOR DEBUG] instruction: {instruction[:200]}...")
            print(f"[OAI OPERATOR DEBUG] screenshot_path: {screenshot_path}")
            print(f"[OAI OPERATOR DEBUG] screenshot_base64 长度: {len(screenshot_base64)}")
            print(f"[OAI OPERATOR DEBUG] display_size: {DISPLAY_WIDTH}x{DISPLAY_HEIGHT}")
            print(f"{'='*60}\n")
            
        except Exception as e:
            print(f"[OAI OPERATOR DEBUG] 落盘输入失败: {e}")
        # ========== END DEBUG ==========

        try:
            if self.logger:
                self.logger.logger.info(f"[OAIOperatorAgent] Starting stream_execute with instruction: {instruction[:100]}...")
            
            # Create streaming response
            stream = await self.async_client.responses.create(
                model="computer-use-preview",
                tools=[{
                    "type": "computer_use_preview",
                    "display_width": DISPLAY_WIDTH,
                    "display_height": DISPLAY_HEIGHT,
                    "environment": ENVIRONMENT
                }],
                input=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": [
                        {"type": "input_text", "text": prompted_message},
                        {"type": "input_image", "image_url": f"data:image/png;base64,{screenshot_base64}"}
                    ]},
                ],
                reasoning={"generate_summary": "concise"},
                truncation="auto",
                temperature=0.0,
                stream=True  # Enable streaming
            )

            # Track state across events
            reasoning_summary = ""
            action_json = None
            total_tokens = 0
            model_name = "computer-use-preview"
            event_count = 0

            if self.logger:
                self.logger.logger.info(f"[OAIOperatorAgent] Stream created, starting to process events...")

            # Process stream events
            async for event in stream:
                event_count += 1
                event_type = event.type
                
                # if self.logger:
                #     self.logger.logger.info(f"[OAIOperatorAgent] Event #{event_count}: {event_type}")

                # Reasoning delta (思考过程增量)
                if event_type == "response.output_item.added":
                    item = event.item
                    if hasattr(item, 'type') and item.type == 'message':
                        # Message started
                        pass

                elif event_type == "response.content_part.added":
                    part = event.part
                    if hasattr(part, 'type'):
                        if part.type == 'reasoning':
                            # Reasoning started
                            pass

                elif event_type == "response.content_part.delta":
                    delta = event.delta
                    if hasattr(delta, 'type'):
                        if delta.type == 'reasoning':
                            # Reasoning content delta
                            if hasattr(delta, 'text') and delta.text:
                                yield {
                                    "type": "reasoning_delta",
                                    "content": delta.text
                                }

                elif event_type == "response.content_part.done":
                    part = event.part
                    if hasattr(part, 'type'):
                        if part.type == 'reasoning':
                            # Reasoning completed, get summary
                            if hasattr(part, 'summary') and part.summary:
                                reasoning_summary = part.summary
                                yield {
                                    "type": "reasoning_summary",
                                    "content": reasoning_summary
                                }

                        elif part.type == 'computer_call':
                            # Computer action completed
                            action_json = self._parse_computer_call(part, prompted_message, logging_dir)

                            if action_json:
                                yield {
                                    "type": "action",
                                    "action": action_json
                                }

                elif event_type in ["response.done", "response.completed"]:
                    # Final event with complete response (OpenAI uses "response.completed", not "response.done")
                    response = event.response
                    
                    if self.logger:
                        self.logger.logger.info(f"[OAIOperatorAgent] Received {event_type} event")

                    # Get token usage
                    if hasattr(response, 'usage') and response.usage:
                        total_tokens = response.usage.total_tokens
                        model_name = response.model
                        if self.logger:
                            self.logger.logger.info(f"[OAIOperatorAgent] Token usage: {total_tokens} tokens")

                    # If we haven't found an action yet, parse the full response
                    if action_json is None:
                        if self.logger:
                            self.logger.logger.info(f"[OAIOperatorAgent] No action found in stream, parsing full response")
                        action_json = self._parse_response(response, prompted_message, logging_dir)

                    # Determine complete flag
                    complete_flag = action_json.get("action") == "STOP" if action_json else False
                    
                    if self.logger:
                        self.logger.logger.info(f"[OAIOperatorAgent] Final action: {action_json}, complete_flag: {complete_flag}")

                    # Token usage metadata
                    token_usage = {model_name: total_tokens} if total_tokens else {}

                    # ========== DEBUG: 落盘 AI 调用的原始输出 ==========
                    try:
                        debug_output_file = os.path.join(logging_dir, f"ai_call_output_{timestamp}.json")
                        
                        debug_output = {
                            "timestamp": timestamp,
                            "event_type": event_type,
                            "event_count": event_count,
                            "action_json": action_json,
                            "complete_flag": complete_flag,
                            "reasoning_summary": reasoning_summary,
                            "token_usage": token_usage,
                            "model_name": model_name,
                            "total_tokens": total_tokens,
                            "raw_response_str": str(response)[:2000] + "..." if len(str(response)) > 2000 else str(response),
                        }
                        
                        with open(debug_output_file, "w", encoding="utf-8") as f:
                            json.dump(debug_output, f, ensure_ascii=False, indent=2)
                        
                        print(f"\n{'='*60}")
                        print(f"[OAI OPERATOR DEBUG] AI 调用输出已落盘: {debug_output_file}")
                        print(f"[OAI OPERATOR DEBUG] action_json: {action_json}")
                        print(f"[OAI OPERATOR DEBUG] complete_flag: {complete_flag}")
                        print(f"[OAI OPERATOR DEBUG] reasoning_summary: {reasoning_summary[:200] if reasoning_summary else 'None'}...")
                        print(f"[OAI OPERATOR DEBUG] total_tokens: {total_tokens}")
                        print(f"{'='*60}\n")
                        
                    except Exception as e:
                        print(f"[OAI OPERATOR DEBUG] 落盘输出失败: {e}")
                    # ========== END DEBUG ==========

                    yield {
                        "type": "metadata",
                        "content": {
                            "token_usage": token_usage,
                            "complete_flag": complete_flag,
                            "reasoning_summary": reasoning_summary
                        }
                    }

                    # Complete event
                    yield {
                        "type": "complete",
                        "content": {
                            "action": action_json,
                            "complete_flag": complete_flag,
                            "token_usage": token_usage,
                            "reasoning_summary": reasoning_summary
                        }
                    }
                    
                    if self.logger:
                        self.logger.logger.info(f"[OAIOperatorAgent] Stream completed successfully with {event_count} events")

                    # Log final response
                    if self.logger:
                        self.logger.log_json(
                            {"response": str(response), "action": action_json},
                            "actor_oai_operator_stream_final.json",
                            logging_dir
                        )
                    
                    # Important: Break after completion event to ensure we exit the loop
                    break

        except Exception as e:
            error_msg = f"Error in stream_execute: {e}"
            if self.logger:
                self.logger.logger.error(error_msg)
                self.logger.log_error(e, {"mode": "oai-operator-stream"}, target_dir=logging_dir)

            yield {
                "type": "error",
                "content": str(e)
            }

    def _parse_computer_call(self, computer_call_part, prompted_message, logging_dir):
        """Parse a computer_call part from streaming response"""
        try:
            action = computer_call_part.action
            action_type = action.type

            if action_type in self.action_type_convert:
                if action_type in ['click', 'move', 'double_click']:
                    return {
                        "action": self.action_type_convert[action_type],
                        "value": "",
                        "position": [action.x, action.y]
                    }
                elif action_type == 'keypress':
                    return {
                        "action": self.action_type_convert[action_type],
                        "value": action.keys,
                        "position": ""
                    }
                elif action_type == 'scroll':
                    direction = "down" if action.scroll_y > 0 else "up"
                    return {
                        "action": self.action_type_convert[action_type],
                        "value": [action.scroll_x, action.scroll_y],
                        "position": [action.x, action.y],
                        "direction": direction,
                    }
                elif action_type == 'wait':
                    return {
                        "action": self.action_type_convert[action_type],
                        "value": action.ms,
                        "position": ""
                    }
                elif action_type == 'type':
                    return {
                        "action": self.action_type_convert[action_type],
                        "value": action.text,
                        "position": ""
                    }
                else:
                    err_msg = f"not supported action type yet: {action_type}"
                    if self.logger:
                        self.logger.log_text(err_msg, "actor_oai_operator_stream_not_supported.log", logging_dir)
                    return {"action": "ERROR", "value": err_msg, "position": [0, 0]}
            else:
                return {"action": "ERROR", "value": f"Unknown action type: {action_type}", "position": [0, 0]}

        except Exception as e:
            err_msg = f"Error parsing computer_call: {e}"
            if self.logger:
                self.logger.logger.error(err_msg)
            return {"action": "ERROR", "value": str(e), "position": [0, 0]}

    def _parse_response(self, response, prompted_message, logging_dir):
        """Parse OAI operator response into standardized action format"""
        
        action_json = {}
        cua_output_item = response.output
        computer_call_found = False
        
        for item in cua_output_item:
            if item.type == 'computer_call':
                computer_call_found = True
                action = item.action
                action_type = action.type
                
                if action_type in self.action_type_convert:
                    if action_type in ['click', 'move', 'double_click']:
                        action_json = {
                            "action": self.action_type_convert[action_type],
                            "value": "",
                            "position": [action.x, action.y]
                        }
                    elif action_type == 'keypress':
                        action_json = {
                            "action": self.action_type_convert[action_type],
                            "value": action.keys,
                            "position": ""
                        }
                    elif action_type == 'scroll':
                        direction = "down" if action.scroll_y > 0 else "up"
                        action_json = {
                            "action": self.action_type_convert[action_type],
                            "value": [action.scroll_x, action.scroll_y],
                            "position": [action.x, action.y],
                            "direction": direction,
                        }
                    elif action_type == 'wait':
                        action_json = {
                            "action": self.action_type_convert[action_type],
                            "value": action.ms,
                            "position": ""
                        }
                    elif action_type == 'type':
                        action_json = {
                            "action": self.action_type_convert[action_type],
                            "value": action.text,
                            "position": ""
                        }
                    else:
                        err_msg = f"not supported action type yet: {action_type}. action: {action}"
                        print(err_msg)
                        if self.logger:
                            self.logger.log_text(err_msg, "actor_oai_operator_not_supported_action.log", logging_dir)
                        
            elif item.type == 'output_text':
                print(f"operator responded in type output_text: {item.text}. Check the planner prompt: {prompted_message}")
                action_json = {"action": "ERROR", "value": item.text, "position": [0, 0]}
                
            elif item.type == 'reasoning':
                if self.logger:
                    self.logger.log_text(f"reasoning: {item}", "actor_oai_operator_reasoning.log", logging_dir)
                pass
        
        if not computer_call_found:
            print("No computer_call found in output.")
            print(f"prompted_message: {prompted_message}")
            print(f"response: {response}")
            action_json = {"action": "ERROR", "value": "No computer_call found in output", "position": [0, 0]}
            import pdb; pdb.set_trace()
        
        return action_json



"""
class Computer(Protocol):

    def get_environment(self) -> Literal["windows", "mac", "linux", "browser"]: ...

    def get_dimensions(self) -> tuple[int, int]: ...

    def screenshot(self) -> str: ...

    def click(self, x: int, y: int, button: str = "left") -> None: ...

    def double_click(self, x: int, y: int) -> None: ...

    def scroll(self, x: int, y: int, scroll_x: int, scroll_y: int) -> None: ...

    def type(self, text: str) -> None: ...

    def wait(self, ms: int = 1000) -> None: ...

    def move(self, x: int, y: int) -> None: ...

    def keypress(self, keys: List[str]) -> None: ...

    def drag(self, path: List[Dict[str, int]]) -> None: ...

    def get_current_url() -> str: ...
"""

"""
{
  "id": "resp_67ccd2bed1ec8190b14f964abc0542670bb6a6b452d3795b",
  "object": "response",
  "created_at": 1741476542,
  "status": "completed",
  "error": null,
  "incomplete_details": null,
  "instructions": null,
  "max_output_tokens": null,
  "model": "gpt-4.1-2025-04-14",
  "output": [
    {
      "type": "message",
      "id": "msg_67ccd2bf17f0819081ff3bb2cf6508e60bb6a6b452d3795b",
      "status": "completed",
      "role": "assistant",
      "content": [
        {
          "type": "output_text",
          "text": "In a peaceful grove beneath a silver moon, a unicorn named Lumina discovered a hidden pool that reflected the stars. As she dipped her horn into the water, the pool began to shimmer, revealing a pathway to a magical realm of endless night skies. Filled with wonder, Lumina whispered a wish for all who dream to find their own hidden magic, and as she glanced back, her hoofprints sparkled like stardust.",
          "annotations": []
        }
      ]
    }
  ],
  "parallel_tool_calls": true,
  "previous_response_id": null,
  "reasoning": {
    "effort": null,
    "summary": null
  },
  "store": true,
  "temperature": 1.0,
  "text": {
    "format": {
      "type": "text"
    }
  },
  "tool_choice": "auto",
  "tools": [],
  "top_p": 1.0,
  "truncation": "disabled",
  "usage": {
    "input_tokens": 36,
    "input_tokens_details": {
      "cached_tokens": 0
    },
    "output_tokens": 87,
    "output_tokens_details": {
      "reasoning_tokens": 0
    },
    "total_tokens": 123
  },
  "user": null,
  "metadata": {}
}
"""
