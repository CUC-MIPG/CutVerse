"""
Stage 1: Text Analyzer
Analyzes Excel text context and generates modification JSON
"""

import sys
from pathlib import Path
from typing import Union, Optional

sys.path.insert(0, str(Path(__file__).parent))

from llm.run_llm import run_llm


class PromptGenerator:
    """
    Stage 1: Generate modification JSON from Excel Text Context
    
    Input: Text Context (from Pipeline) + Template
    Output: action_json_{N}.json
    """

    def __init__(self, workspace_dir: Path = None):
        if workspace_dir is None:
            workspace_dir = Path(__file__).parent / "test_space"
        self.workspace_dir = workspace_dir
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

    def generate_prompt_with_conversation(
        self,
        excel_app: object,
        workbook: object,
        conversation_manager: object = None,  # Kept for API compatibility
        round_number: int = 1,
        llm_model: str = "gpt-5.1",
        api_keys: dict = None,
        save_screenshot: bool = False, # Parameter kept for compatibility, but ignored
        text_context_override: str = None, # [NEW] Critical parameter
        first_invalid_row: int = None, # [NEW] First invalid row number
        template_path_override: Path = None # [NEW] Custom template path
    ) -> dict:
        """
        Generate JSON-based action from Text Context

        Args:
            excel_app: Excel COM object
            workbook: Workbook object
            round_number: Current round number
            llm_model: LLM model name
            api_keys: API keys
            text_context_override: The text representation of Excel data passed from Pipeline
            first_invalid_row: The first invalid row number detected by the validator

        Returns:
            {
                "success": bool,
                "json_response": str,
                "saved_to": str,
                "round_number": int,
                "token_usage": dict,
                "error": str
            }
        """

        print(f"\n{'=' * 80}")
        print(f"STAGE 1 (Round {round_number}): Text-Based Analysis")
        print(f"{'=' * 80}")

        # 1. Validate Input
        if not text_context_override:
            return {
                "success": False,
                "error": "Missing 'text_context_override'. This analyzer now requires text input, not screenshots.",
                "round_number": round_number
            }

        # 2. Load Template
        try:
            print(f"\n[1/3] Loading template for Round {round_number}...")

            # Use custom template if provided, otherwise use default
            if template_path_override and template_path_override.exists():
                template_path = template_path_override
            else:
                template_path = Path(__file__).parent / "prompt_template_neat2.md"

            if not template_path.exists():
                return {
                    "success": False,
                    "error": f"Template not found: {template_path}",
                    "round_number": round_number
                }

            template_content = template_path.read_text(encoding="utf-8")
            print(f"✓ Template loaded: {template_path.name}")

            # Inject iteration round number
            template_content = template_content.replace("{N}", str(round_number))

            # Inject first_invalid_row
            if first_invalid_row is not None:
                template_content = template_content.replace("{first_invalid_row}", str(first_invalid_row))
            else:
                template_content = template_content.replace("{first_invalid_row}", "Unknown")

            # Inject Total Rows (Optional, purely informative)
            try:
                # 简单获取总行数，用于给LLM一个全局概念
                from excel_validator import ExcelDataValidator
                validator = ExcelDataValidator()
                # 只读一下大概的行数，不需要太精确的校验
                sheet = workbook.Worksheets(1)
                total_rows = sheet.Cells(sheet.Rows.Count, "C").End(-4162).Row
                template_content = template_content.replace("{total_rows}", str(total_rows))
            except:
                template_content = template_content.replace("{total_rows}", "Unknown")

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to prepare template: {str(e)}",
                "round_number": round_number
            }

        # 3. Combine Template and Context
        print(f"\n[2/3] Preparing Prompt...")

        # Replace the {text_context_override} placeholder in template with actual data
        if text_context_override:
            full_user_message = template_content.replace("{text_context_override}", text_context_override)
        else:
            full_user_message = template_content.replace("{text_context_override}", "(No context data provided)")
        # print(f"--- Prompt Preview ---\n{full_user_message[:500]}...\n----------------------")

        # 4. Call LLM (Text Mode)
        try:
            print(f"\n[3/3] Calling LLM: {llm_model}")
            
            messages = [{
                "role": "user",
                "content": full_user_message
            }]

            # System prompt enforcing JSON
            system_prompt = """You are an Excel automation expert. 
Your task is to analyze the provided Excel text data and generate a PowerShell script (wrapped in JSON) to fix invalid data.

CRITICAL OUTPUT RULES:
1. You must output ONLY a valid JSON object.
2. The JSON must follow the schema defined in the template.
3. Do NOT include markdown formatting (like ```json ... ```) or conversational text.
4. Just the raw JSON string."""

            response_text, token_usage = run_llm(
                messages=messages,
                system=system_prompt,
                llm=llm_model,
                max_tokens=4096,
                temperature=0,
                api_keys=api_keys
            )

            # Clean up potential markdown code blocks if LLM ignores instructions
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            response_text = response_text.strip()

            print(f"✓ LLM response received (Length: {len(response_text)})")

        except Exception as e:
            return {
                "success": False,
                "error": f"LLM call failed: {str(e)}",
                "round_number": round_number
            }

        # 5. Save and Return
        try:
            output_path = self.workspace_dir / f"action_json_{round_number}.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(response_text, encoding="utf-8")
            print(f"✓ JSON saved to: {output_path}")

        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to save JSON file: {str(e)}",
                "round_number": round_number
            }

        print(f"\n{'=' * 80}")
        print(f"STAGE 1 (Round {round_number}) COMPLETED")
        print(f"{'=' * 80}")

        return {
            "success": True,
            "json_response": response_text,
            "saved_to": str(output_path),
            "round_number": round_number,
            "token_usage": token_usage
        }


def main():
    """Demo usage (Mocking the pipeline call)"""
    print("Stage 1 Text Analyzer Demo")
    
    workspace = Path(__file__).parent / "test_space"
    
    # Mock data
    mock_context = """
    ## 附加信息：截图可见行的J列数据详情（文本格式）
    **截图显示范围**: 第 10 行 到 第 20 行
    | Row | A | J |
    |---|---|---|
    | 10 | 100 | -1.5 |
    | 11 | 102 | 0.5 |
    """
    
    api_keys = {"openai": "sk-placeholder"} # 需替换为真实key测试
    
    analyzer = PromptGenerator(workspace_dir=workspace)
    
    # 注意：这需要真实的 Excel 对象才能完全运行，或者修改代码 mock excel_app
    print("This module is designed to be called by the Pipeline with an active Excel instance.")
    print("See 'run_iterative_pipeline' for integration.")

if __name__ == "__main__":
    main()