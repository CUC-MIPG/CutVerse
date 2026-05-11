from langchain_core.tools import tool
from typing import Optional

@tool
def excel_text_executor(
    excel_path: str,
    sheet_name: str,
    requirements: str,
    table_range: Optional[str] = None
) -> dict:
    """
    Generates and executes PowerShell/Python code to modify Excel files based on natural language instructions.
    Use this tool when the user wants to modify Excel files using natural language commands.

    **STREAMING SUPPORT**:
    This tool leverages LangChain ChatOpenAI streaming from Local Engine to provide real-time progress:
    - Step 1: Reading Excel content
    - Step 2: Context management
    - Step 3: Parsing user instructions (with LLM streaming)
    - Step 4: Generating code (with LLM streaming)
    - Step 5: Executing operations

    The user will see real-time LLM thinking process (token-by-token) during Steps 3 and 4.

    **CRITICAL**: You MUST extract these parameters from the user's prompt:

    Args:
        excel_path: Full path to the Excel file.
                   Examples: "d:\\work\\data.xlsx", "test_space/test.xlsx", "C:\\Users\\file.xlsx"
                   If NOT mentioned by user, use default: "test_space/test_real.xlsx"

        sheet_name: Name of the Excel sheet to modify.
                   Examples: "Sheet1", "Sheet2", "干渠", "数据表"
                   Can be in Chinese or English.
                   If NOT mentioned by user, use default: "Sheet3"

        requirements: The actual modification instructions (WITHOUT file path, sheet name, and range).
                     Examples: "将 A 列大于100的值标红", "设置流量为3.0", "删除空行"
                     Extract only the core action, remove file path, sheet name, and range from original prompt.

        table_range: Optional range specification to limit operation scope.
                    Formats:
                    - Row range only: "1:360" (rows 1-360, all columns)
                    - Column range only: "A:F" (columns A-F, all rows)
                    - Full cell range: "A1:F360" (cells from A1 to F360)
                    - If NOT mentioned by user, use None (process entire sheet)

    **Examples of correct parameter extraction**:

    Example 1:
    User: "修改 d:\\work\\project.xlsx 的 Sheet1，将 A 列的值改为 10"
    → excel_path: "d:\\work\\project.xlsx"
    → sheet_name: "Sheet1"
    → requirements: "将 A 列的值改为 10"
    → table_range: None

    Example 2:
    User: "帮我处理 test_space/data.xlsx Sheet3 的第1到360行，将 B 列大于 100 的标红"
    → excel_path: "test_space/data.xlsx"
    → sheet_name: "Sheet3"
    → requirements: "将 B 列大于 100 的标红"
    → table_range: "1:360"

    Example 3:
    User: "处理 data.xlsx 的 A 到 F 列，删除空行"
    → excel_path: "data.xlsx"
    → sheet_name: "Sheet3" (default)
    → requirements: "删除空行"
    → table_range: "A:F"

    Example 4:
    User: "修改 report.xlsx Sheet2 的 A1 到 F100 区域，生成汇总"
    → excel_path: "report.xlsx"
    → sheet_name: "Sheet2"
    → requirements: "生成汇总"
    → table_range: "A1:F100"

    Example 5:
    User: "将所有大于100的值标红"
    → excel_path: "test_space/test_real.xlsx" (default)
    → sheet_name: "Sheet3" (default)
    → requirements: "将所有大于100的值标红"
    → table_range: None

    This tool will:
    1. Return a streaming command marker to general_agent
    2. general_agent detects "execute_excel_text_stream" and calls Local Engine's /execute_excel_text endpoint
    3. Local Engine processes with LangChain streaming:
       - SheetProcessor creates StreamingCallback instances
       - instruction_parser uses run_llm_streaming() with callback
       - com_code_generator uses run_llm_streaming() with callback
       - Real-time tokens are sent via callback → queue → SSE → frontend
    4. Frontend displays real-time LLM thinking in step cards

    **Architecture Note**:
    This tool does NOT implement LangChain streaming itself - it delegates to Local Engine.
    All LLM logic and streaming callbacks are in Local Engine's excel_executor module.
    This follows the "Don't Repeat Yourself" principle and keeps the Backend layer lightweight.

    Returns:
        A dictionary containing the 'command' and 'data' to be sent to the Local Engine.
    """
    print(f"--- Tool: Excel Text Executor ---")
    print(f"  Excel path: {excel_path}")
    print(f"  Sheet name: {sheet_name}")
    print(f"  Table range: {table_range if table_range else 'None (entire sheet)'}")
    print(f"  Requirements: {requirements}")

    # Return command format that frontend will recognize
    data = {
        "requirements": requirements,
        "excel_path": excel_path,
        "sheet_name": sheet_name
    }

    # Add table_range if specified
    if table_range:
        data["table_range"] = table_range

    # 🔥 使用新的流式命令类型，让 general_agent 知道需要流式处理
    return {
        "command": "execute_excel_text_stream",
        "data": data,
        "message": "Excel executor will stream progress..."
    }
