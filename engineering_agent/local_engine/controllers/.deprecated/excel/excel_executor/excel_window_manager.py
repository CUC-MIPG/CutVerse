"""
Excel Window Manager - 管理 Excel 窗口的打开和激活
"""

import subprocess
import os
from pathlib import Path
from typing import Optional


def open_or_activate_excel(excel_path: str) -> dict:
    """
    打开或激活 Excel 文件窗口

    Args:
        excel_path: Excel 文件的完整路径

    Returns:
        dict: 包含操作结果的字典 {"success": bool, "message": str, "action": str}
    """
    excel_path = str(Path(excel_path).absolute())

    if not os.path.exists(excel_path):
        return {
            "success": False,
            "message": f"Excel file not found: {excel_path}",
            "action": "error"
        }

    # PowerShell 脚本来打开或激活 Excel
    powershell_script = f"""
$excelPath = "{excel_path}"

# 规范化路径以确保准确比较
$excelPath = [System.IO.Path]::GetFullPath($excelPath)

# 尝试获取已运行的 Excel 实例
try {{
    $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
    $fileOpen = $false
    $targetWorkbook = $null

    # 检查文件是否已经在某个工作簿中打开（规范化路径进行比较）
    foreach ($wb in $excel.Workbooks) {{
        $wbPath = [System.IO.Path]::GetFullPath($wb.FullName)
        if ($wbPath -eq $excelPath) {{
            $fileOpen = $true
            $targetWorkbook = $wb
            break
        }}
    }}

    if ($fileOpen) {{
        # 文件已打开，只激活窗口，不要重新打开
        $targetWorkbook.Activate()
        $excel.Visible = $true
        $excel.WindowState = 1  # xlNormal

        # 激活 Excel 窗口
        try {{
            $null = [Microsoft.VisualBasic.Interaction]::AppActivate($excel.Caption)
        }} catch {{
            # 如果 AppActivate 失败，尝试使用窗口句柄
            Add-Type @"
                using System;
                using System.Runtime.InteropServices;
                public class Win32 {{
                    [DllImport("user32.dll")]
                    public static extern bool SetForegroundWindow(IntPtr hWnd);
                }}
"@
            $hwnd = $excel.Hwnd
            [Win32]::SetForegroundWindow($hwnd)
        }}

        Write-Output "ACTIVATED"
    }} else {{
        # 文件未打开，在当前 Excel 实例中打开
        $wb = $excel.Workbooks.Open($excelPath, [Type]::Missing, $false)  # ReadOnly = $false
        $excel.Visible = $true
        $wb.Activate()

        try {{
            $null = [Microsoft.VisualBasic.Interaction]::AppActivate($excel.Caption)
        }} catch {{}}

        Write-Output "OPENED_IN_EXISTING"
    }}
}} catch {{
    # 没有运行的 Excel 实例，创建新的
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $true
    $wb = $excel.Workbooks.Open($excelPath, [Type]::Missing, $false)  # ReadOnly = $false
    $wb.Activate()
    Write-Output "OPENED_NEW"
}}
"""

    try:
        result = subprocess.run(
            ["powershell", "-Command", powershell_script],
            capture_output=True,
            text=True,
            timeout=10
        )

        output = result.stdout.strip()

        if result.returncode == 0:
            action_messages = {
                "ACTIVATED": "Excel window activated (file was already open)",
                "OPENED_IN_EXISTING": "Excel file opened in existing Excel instance",
                "OPENED_NEW": "Excel file opened in new Excel instance"
            }

            action = output if output in action_messages else "OPENED"
            message = action_messages.get(output, "Excel window opened/activated")

            return {
                "success": True,
                "message": message,
                "action": action
            }
        else:
            return {
                "success": False,
                "message": f"Failed to open/activate Excel: {result.stderr}",
                "action": "error"
            }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "message": "Timeout while opening/activating Excel",
            "action": "error"
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Error opening/activating Excel: {str(e)}",
            "action": "error"
        }


def get_active_workbook_path() -> dict:
    """
    获取当前活动的 Excel 工作簿文件路径

    Returns:
        dict: {"success": bool, "file_path": str or None, "message": str}
    """
    # PowerShell 脚本来获取活动工作簿路径
    powershell_script = """
try {
    $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")

    if ($excel.Workbooks.Count -eq 0) {
        Write-Output "NO_WORKBOOKS"
    } else {
        $activeWorkbook = $excel.ActiveWorkbook
        if ($activeWorkbook -ne $null) {
            $fullPath = [System.IO.Path]::GetFullPath($activeWorkbook.FullName)
            Write-Output $fullPath
        } else {
            Write-Output "NO_ACTIVE_WORKBOOK"
        }
    }
} catch {
    Write-Output "NO_EXCEL_INSTANCE"
}
"""

    try:
        result = subprocess.run(
            ["powershell", "-Command", powershell_script],
            capture_output=True,
            text=True,
            timeout=5
        )

        output = result.stdout.strip()

        if result.returncode == 0:
            if output == "NO_EXCEL_INSTANCE":
                return {
                    "success": False,
                    "file_path": None,
                    "message": "No Excel instance is running"
                }
            elif output == "NO_WORKBOOKS":
                return {
                    "success": False,
                    "file_path": None,
                    "message": "Excel is running but no workbooks are open"
                }
            elif output == "NO_ACTIVE_WORKBOOK":
                return {
                    "success": False,
                    "file_path": None,
                    "message": "No active workbook found"
                }
            elif output and os.path.exists(output):
                return {
                    "success": True,
                    "file_path": output,
                    "message": f"Active workbook path: {output}"
                }
            else:
                return {
                    "success": False,
                    "file_path": None,
                    "message": f"Invalid workbook path: {output}"
                }
        else:
            return {
                "success": False,
                "file_path": None,
                "message": f"PowerShell error: {result.stderr}"
            }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "file_path": None,
            "message": "Timeout while getting active workbook path"
        }
    except Exception as e:
        return {
            "success": False,
            "file_path": None,
            "message": f"Error getting active workbook path: {str(e)}"
        }


if __name__ == "__main__":
    # 测试代码
    import sys
    if len(sys.argv) > 1:
        test_path = sys.argv[1]
        result = open_or_activate_excel(test_path)
        print(f"Result: {result}")
    else:
        # 测试获取活动工作簿
        print("Testing get_active_workbook_path:")
        result = get_active_workbook_path()
        print(f"Result: {result}")
        print("\nUsage: python excel_window_manager.py <excel_file_path>")
