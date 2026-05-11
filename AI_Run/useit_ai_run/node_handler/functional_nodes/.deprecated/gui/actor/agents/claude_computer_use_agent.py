from typing import Any

import anthropic
from anthropic.types.beta import BetaTextBlock, BetaToolUseBlock


from ...llm.llm_utils import encode_image, resize_image
from ...prompt_templates.renderer import render_template


INPUT_SCREENSHOT_WIDTH = 1920
INPUT_SCREENSHOT_HEIGHT = 1080

class ClaudeComputerUseAgent:
    def __init__(self, api_key, logger=None):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.logger = logger
        
        # Configuration
        self.DISPLAY_WIDTH = 1280
        self.DISPLAY_HEIGHT = 800
        
        # Action type conversion mapping
        self.action_type_convert = {
            "left_click": "CLICK",
            "double_click": "DOUBLE_CLICK",
            "triple_click": "TRIPLE_CLICK", 
            "mouse_move": "MOVE",
            "scroll": "SCROLL",
            "wait": "WAIT",
            "key": "KEY",
            "type": "TYPE",
            "left_click_drag": "DRAG",
            "keypress": "KEY",
        }
    
    def execute(self, instruction, screenshot_path, system_prompt, logging_dir):
        """Execute Claude Computer Use agent action"""
        
        # Resize screenshot to fit tool DISPLAY
        resized_screenshot_path = resize_image(
            screenshot_path, 
            self.DISPLAY_WIDTH, 
            self.DISPLAY_HEIGHT
        )
        
        screenshot_base64 = encode_image(resized_screenshot_path)
        action_space = render_template("actor_cua_claude/action_space.txt")
        prompted_message = render_template(
            "actor_cua_claude/prompt.txt", action_space=action_space, instruction=instruction
        )
        
        if self.logger:
            self.logger.log_text(system_prompt + "\n" + prompted_message, "actor_claude_computer_use_request.log", logging_dir)
            
        try:
            response = self.client.beta.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=512,
                tools=[{
                    "type": "computer_20250124",
                    "name": "computer",
                    "display_width_px": self.DISPLAY_WIDTH,
                    "display_height_px": self.DISPLAY_HEIGHT,
                    "display_number": 1,
                }],
                system=system_prompt,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "text", 
                            "text": prompted_message,
                        },
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": screenshot_base64,
                            },
                        },
                    ]
                }],
                betas=["computer-use-2025-01-24"]
            )
            
            # Log raw response
            if self.logger:
                self.logger.log_json({"response": str(response)},
                    "actor_claude_computer_use_raw_response.json", logging_dir
                )
            
            action_json: dict[str, Any] = self._parse_response(response)
            complete_flag = action_json.get("action") == "STOP"
            
            total_tokens = response.usage.input_tokens + response.usage.output_tokens
            model = response.model
            if total_tokens:
                token_usage = {model: total_tokens}
            else:
                token_usage = {}

            return action_json, complete_flag, token_usage
            
        except Exception as e:
            error_msg = f"Error processing claude-computer-use response: {e}"
            if self.logger:
                self.logger.logger.error(error_msg)
                self.logger.log_error(e, {"mode": "claude-computer-use"}, target_dir=logging_dir)
            
            return {"action": "ERROR", "value": str(e), "position": [0, 0]}, False, {}
    
    def _parse_response(self, response):
        """Parse Claude Computer Use response into standardized action format"""
        
        action_json = {}
        cua_output_item = response.content
        computer_call_found = False
        
        for item in cua_output_item:
            if isinstance(item, BetaTextBlock):
                claude_cua_reasoning = item.text
                print("Claude Computer Use reasoning:", claude_cua_reasoning)

            elif isinstance(item, BetaToolUseBlock):
                action = item.input
                action_type = action.get("action", "")
                
                if action_type in self.action_type_convert and \
                    action_type in ["left_click", "double_click", "triple_click", "mouse_move", "left_click_drag"]:
                        
                    computer_call_found = True
                    coord = action['coordinate']
                    print(f"coord: {coord}")
                    
                    # Resolution re-scaling to 1920x1080
                    coord[0] = int(coord[0] / self.DISPLAY_WIDTH * INPUT_SCREENSHOT_WIDTH)
                    coord[1] = int(coord[1] / self.DISPLAY_HEIGHT * INPUT_SCREENSHOT_HEIGHT)
                    
                    print(f"scaled coord: {coord}")
                    
                    action_json = {
                        "action": self.action_type_convert[action_type],
                        "value": "",
                        "position": [coord[0], coord[1]],
                    }
                else:
                    print(f"not supported action type yet: {action_type}")
        
        if not computer_call_found:
            action_json = {"action": "ERROR", "value": "No valid computer action found", "position": [0, 0]}
        
        return action_json


"""
{
  "content": [
    {
      "text": "Hi! My name is Claude.",
      "type": "text"
    }
  ],
  "id": "msg_013Zva2CMHLNnXjNJJKqJ2EF",
  "model": "claude-sonnet-4-20250514",
  "role": "assistant",
  "stop_reason": "end_turn",
  "stop_sequence": null,
  "type": "message",
  "usage": {
    "input_tokens": 2095,
    "output_tokens": 503
  }
}
"""
