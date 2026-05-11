import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Generator
import requests

from app.llm.run_gpt import run_gpt
from app.utils.diff_tools import apply_search_replace_blocks

class AutoCADAgent:
    """
    Cloud-based AutoCAD Agent.
    - Runs on the Server (Backend).
    - Handles "Thinking" (LLM) and "Planning" (Template Modification).
    - Outputs: FINAL JSON data for the client to draw.
    """

    def __init__(self, llm_model: str = "o4-mini"):
        self.llm_model = llm_model
        # Templates are loaded from local server storage
        self.templates = self.load_drawing_template()
        
        # Cache for debugging on server
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))) # back to backend root?
        # Actually simpler to use os.getcwd() if running from root, or relative to this file.
        # Let's assume backend root is 4 levels up from app/services/agent/autocad/service.py
        # app/services/agent/autocad -> ...
        
        self._cache_root = os.path.join(project_root, ".cache")
        os.makedirs(self._cache_root, exist_ok=True)
        
        run_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = f"run_{run_ts}_{uuid.uuid4().hex[:6]}"
        self._run_cache_dir = os.path.join(self._cache_root, run_id)
        os.makedirs(self._run_cache_dir, exist_ok=True)
        self._llm_call_index = 0

    def _log_llm_io(self, payload: Dict[str, Any]) -> None:
        try:
            self._llm_call_index += 1
            fname = os.path.join(self._run_cache_dir, f"llm_call_{self._llm_call_index:03d}.json")
            with open(fname, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[Cache Error] {e}")

    def load_drawing_template(self, base_dir: Optional[str] = None) -> Dict[str, str]:
        """Load templates from server storage."""
        if base_dir is None:
            # backend/data/drawing/u_channel_template
            base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "data", "drawing", "u_channel_template")
        
        if not os.path.isdir(base_dir):
            print(f"Template directory not found: {base_dir}")
            return {}

        templates = {}
        for entry in sorted(os.listdir(base_dir)):
            template_dir = os.path.join(base_dir, entry)
            if not os.path.isdir(template_dir): continue
            
            # Merge logic remains same: combine JSONs into one string for LLM
            json_files = sorted(f for f in os.listdir(template_dir) if f.lower().endswith(".json"))
            parts = []
            for fname in json_files:
                fpath = os.path.join(template_dir, fname)
                # We use relative paths for the LLM's context
                rel_path = f"{entry}/{fname}" 
                with open(fpath, "r", encoding="utf-8") as f:
                    parts.append(f"{rel_path}:\n\n```json\n{f.read().strip()}\n```\n")
            
            templates[entry] = "\n\n".join(parts).strip()
        return templates

    def apply_template_diff(self, response_text: str, template_name: str) -> Dict[str, Any]:
        """
        Apply the Diff to the SERVER's copy of the template files.
        """
        # 1. Apply changes to the actual files (or temp copies)
        base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "data", "drawing", "u_channel_template")
        
        # Security: Ensure we only touch files in this dir
        project_root = base_dir 
        
        apply_search_replace_blocks(response_text, project_root=project_root)

        # 2. Read back the modified files to send to Client
        target_dir = os.path.join(base_dir, template_name)
        result_data = {}
        
        if os.path.isdir(target_dir):
            for fname in os.listdir(target_dir):
                if fname.endswith(".json") and fname != "parameters.json":
                    fpath = os.path.join(target_dir, fname)
                    with open(fpath, "r", encoding="utf-8") as f:
                        try:
                            result_data[fname] = json.load(f)
                        except:
                            pass # Ignore broken json
        
        return result_data

    def build_system_prompt(self) -> str:
        # backend/data/prompts/u_channel_design_system_prompt.md
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "data", "prompts", "u_channel_design_system_prompt.md")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def run(self, user_query: str, template_name: str = "excavated_canal") -> Generator[Dict, None, None]:
        """
        Execute the Agent Workflow:
        1. Plan (LLM)
        2. Modify (Server-side Files)
        3. Return Data (For Client-side Drawing)
        """
        
        # 1. Prepare Context
        if template_name not in self.templates:
            yield {"type": "error", "content": "Template not found"}
            return

        system_prompt = self.build_system_prompt()
        user_prompt = f"""用户需求：\n{user_query}\n\n下面是模板文件：\n{self.templates[template_name]}"""

        # 2. Call LLM (Streaming)
        full_text = ""
        try:
            response_stream = run_gpt(
                messages=[user_prompt],
                system=system_prompt,
                llm=self.llm_model,
                stream=True
            )
            
            for chunk in response_stream:
                content = chunk.choices[0].delta.content
                if content:
                    full_text += content
                    yield {"type": "token", "content": content}

            self._log_llm_io({"query": user_query, "response": full_text})

        except Exception as e:
            yield {"type": "error", "content": str(e)}
            return

        # 3. Apply Changes on Server & Prepare Data
        yield {"type": "status", "content": "\n\n正在生成绘图数据..."}
        
        try:
            drawing_data = self.apply_template_diff(full_text, template_name)
            
            yield {
                "type": "command",
                "command": "draw",
                "data": drawing_data
            }
            
            yield {"type": "status", "content": "\n设计已完成，准备在 AutoCAD 中绘制。"}
            
        except Exception as e:
            yield {"type": "error", "content": f"Failed to process design: {e}"}

