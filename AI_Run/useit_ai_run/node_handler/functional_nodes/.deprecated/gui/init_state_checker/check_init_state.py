import ast
import json

from ..llm.run_llm import run_llm
from ..llm.llm_utils import extract_data
from ..prompt_templates.renderer import render_template
from useit_ai_run.utils.logger_utils import LoggerUtils


class InitStateChecker:
    def __init__(
        self,
        model: str = "gpt-4o",
        max_tokens: int = 1024,
        api_keys: dict = None,
        logging_dir: str = "./cache",
        ):
        
        self.model = model
        self.max_tokens = max_tokens
        self.api_keys = api_keys
        self.logging_dir = logging_dir
        
        # Initialize logger
        self.logger = LoggerUtils(component_name="init_state_checker")
        
    def __call__(
        self,
        uia_data,
        screenshot_path,
        logging_dir: str = "./cache",
        init_user_id: str = "official",
    ):
    
        available_trace_description = """
        "game_state_init_login": Ensure the game is ready to play. You might start from 'inactive' state in game, unlogined waiting page in browser, or loading state. The final target is to ensure the game is started, and the game character is loaded in the middle of the screen.
        "game_state_return_home": Ensure the game is ready to play. You might start from any state in game, e.g. some task panel, combat scene, etc. The final target is to ensure the game is started, and the game character is loaded in the middle of the screen in a third-person view.
        """
        
        user_messages = [
            {"role": "user", "content": [
                f"{screenshot_path}",
                render_template(
                    "init_state_check/user_prompt.txt",
                    available_trace_description=available_trace_description,
                ),
            ]}
        ]
        
        # Generate response and token usage
        response, token_usage = run_llm(
            messages=user_messages,
            system=render_template("init_state_check/system_prompt.txt"),
            llm=self.model,
            max_tokens=self.max_tokens,
            temperature=0,
            api_keys=self.api_keys,
        )
        
        # Log the raw response
        self.logger.log_text(response, "check_init_state_response.log", logging_dir)
        
        try:
            response_json = extract_data(response, data_type="json")  # Extract data
            parsed_dict = json.loads(response_json)
            init_status = ast.literal_eval(parsed_dict["init_status"])
            selected_trace_name = parsed_dict["selected_trace_name"]
            
            # Log the parsed result
            self.logger.log_json(
                {"init_status": init_status, "selected_trace_name": selected_trace_name},
                "check_init_state_result.json",
                logging_dir
            )
            
        except Exception as e:
            error_msg = f"Error extracting data from init_state_check response: {e}, response: {response}"
            self.logger.logger.error(error_msg)
            self.logger.log_error(e, {"response": response}, target_dir=logging_dir)
            
            # Handle error gracefully instead of using pdb
            init_status = False
            selected_trace_name = None
            self.logger.logger.error("Failed to parse init state check response, defaulting to init_status=False")
        
        return init_status, init_user_id, selected_trace_name  
        # init_status, uid, tid
        
