import json
from ...llm.llm_utils import extract_data
from ...llm.run_llm import run_llm
from ...prompt_templates.renderer import render_template


class UIAOCRLLMAgent:
    def __init__(self, llm_model, api_keys, logger=None):
        self.llm_model = llm_model
        self.api_keys = api_keys
        self.logger = logger
    
    def execute(self, instruction, formatted_gui, system_prompt, logging_dir):
        """Execute UIA-OCR-LLM agent action"""
        
        continous_hint = render_template("actor_llm/continous_action_prompt.txt")
        prompted_message = render_template(
            "actor_llm/uia_ocr_prompt.txt",
            formatted_gui=formatted_gui,
            instruction=instruction,
            continous_action_prompt=continous_hint,
        )
        
        if self.logger:
            self.logger.log_text(system_prompt + "\n" + prompted_message, "actor_llm_request.log", logging_dir)
        
        try:
            # Call llm to get the next action
            response, token_usage_dict = run_llm(
                system=system_prompt,
                messages=prompted_message,
                llm=self.llm_model,
                api_keys=self.api_keys,
            )
            
            # Log the response
            if self.logger:
                self.logger.log_text(response, "actor_llm_raw_response.log", logging_dir)
            
            action_json = self._parse_response(response)
            
            # Check if the action is STOP
            complete_flag = isinstance(action_json, dict) and action_json.get("action") == "STOP"
            
            return action_json, complete_flag, token_usage_dict
            
        except Exception as e:
            error_msg = f"Error processing uia-ocr-llm response: {e}"
            if self.logger:
                self.logger.logger.error(error_msg)
                self.logger.log_error(e, {"response": response}, target_dir=logging_dir)
            
            return {"action": "ERROR", "value": str(e), "position": [0, 0]}, False, {}
    
    def _parse_response(self, response):
        """Parse UIA-OCR-LLM response into standardized action format"""
        
        try:
            # First try to parse directly as JSON (for clean responses)
            action_json = json.loads(response.strip())
            
            if not isinstance(action_json, dict) or "action" not in action_json:
                raise ValueError("Response is not a JSON object or missing 'action' key")
            
            if "value" not in action_json:
                action_json["value"] = None
            if "position" not in action_json:
                action_json["position"] = None
                
            return action_json
            
        except json.JSONDecodeError:
            # Fallback: try to extract JSON from code blocks or other formatting
            try:
                response_json = extract_data(response, data_type='json')  # extract json as str
                action_json = json.loads(response_json)  # convert str to dict
                
                if not isinstance(action_json, dict) or "action" not in action_json:
                    raise ValueError("Response is not a JSON object or missing 'action' key")
                if "value" not in action_json:
                    action_json["value"] = None
                if "position" not in action_json:
                    action_json["position"] = None
                    
                return action_json
                
            except Exception as e:
                error_msg = f"Error parsing actor response with fallback method: {e}"
                if self.logger:
                    self.logger.logger.error(error_msg)
                return {"action": "ERROR", "value": str(e), "position": [0, 0]}
            
        except Exception as e:
            error_msg = f"Error parsing actor response: {e}"
            if self.logger:
                self.logger.logger.error(error_msg)
            return {"action": "ERROR", "value": str(e), "position": [0, 0]} 
