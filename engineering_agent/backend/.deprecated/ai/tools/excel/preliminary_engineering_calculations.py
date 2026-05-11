import json
import re
import os
from langchain_core.tools import tool

@tool
def preliminary_calculation(requirements: str) -> dict:
    """
    Analyzes engineering calculation requirements and triggers an iterative Excel calculation pipeline.
    Use this tool when the user asks for engineering calculations, Excel analysis, or trial-and-error computations.

    Args:
        requirements: The specific calculation requirements or goal extracted from user input.
                    e.g., "Adjust parameters until column J is between -0.5 and 2.0" or "Calculate beam stress".
                    Can include filename like "对 Final_test_1.xlsx 进行试算" or absolute path like "D:\\data\\test.xlsx".

    Returns:
        A dictionary containing the 'command' and 'data' to be sent to the Local Engine.
    """
    print(f"--- Tool: Preliminary Calculation for '{requirements}' ---")

    # Extract Excel file path from requirements if present
    file_path = "test_space/test.xlsx"  # Default

    # Try to find absolute path first (Windows: D:\..., Linux: /...)
    # Pattern for absolute paths: D:\path\file.xlsx or /path/file.xlsx
    abs_path_pattern = r'([A-Z]:\\(?:[^\\/:*?"<>|\r\n]+\\)*[^\\/:*?"<>|\r\n]+\.xlsx?|/(?:[^/\0]+/)*[^/\0]+\.xlsx?)'
    abs_match = re.search(abs_path_pattern, requirements, re.IGNORECASE)

    if abs_match:
        file_path = abs_match.group(1)
        # Normalize path separators
        file_path = os.path.normpath(file_path)
        print(f"--- Extracted absolute path: {file_path} ---")
    else:
        # Try to find just filename (.xlsx or .xls)
        filename_pattern = r'([A-Za-z0-9_\u4e00-\u9fa5\-]+\.xlsx?)'
        filename_match = re.search(filename_pattern, requirements)

        if filename_match:
            filename = filename_match.group(1)
            file_path = filename
            print(f"--- Extracted filename: {filename} ---")
        else:
            print(f"--- No file path found, using default: {file_path} ---")

    # We define a standard command format that the frontend will recognize
    return {
        "command": "calculate_excel",
        "data": {
            "requirements": requirements,
            "file_path": file_path
        },
        "message": "Calculation pipeline triggered."
    }






