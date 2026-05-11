"""
代码执行引擎
在沙箱环境中安全执行生成的代码
"""

import subprocess
import time
import tempfile
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass
import re


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    output: str
    error: str
    generated_files: List[Path]
    execution_time: float
    code_used: str


class CodeExecutor:
    """代码执行器"""

    def __init__(self, workspace_dir: Path, max_timeout: int = 300):
        self.workspace_dir = workspace_dir
        self.max_timeout = max_timeout
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

    def execute(
        self,
        code: str,
        language: str = "PowerShell",
        timeout: int = 60
    ) -> ExecutionResult:
        """执行代码

        Args:
            code: 要执行的代码
            language: 代码语言 (PowerShell 或 Python)
            timeout: 超时时间（秒）

        Returns:
            ExecutionResult: 执行结果
        """
        timeout = min(timeout, self.max_timeout)

        # 验证代码安全性
        if not self._validate_code_safety(code, language):
            return ExecutionResult(
                success=False,
                output="",
                error="代码包含不安全的操作，执行被拒绝",
                generated_files=[],
                execution_time=0.0,
                code_used=code
            )

        files_before = set(self.workspace_dir.glob("*"))
        start_time = time.time()

        if language.lower() == "powershell":
            result = self._execute_powershell(code, timeout)
        elif language.lower() == "python":
            result = self._execute_python(code, timeout)
        else:
            return ExecutionResult(
                success=False,
                output="",
                error=f"不支持的语言: {language}",
                generated_files=[],
                execution_time=0.0,
                code_used=code
            )

        execution_time = time.time() - start_time
        files_after = set(self.workspace_dir.glob("*"))
        generated_files = list(files_after - files_before)

        return ExecutionResult(
            success=result["success"],
            output=result["output"],
            error=result["error"],
            generated_files=generated_files,
            execution_time=round(execution_time, 2),
            code_used=code
        )

    def _execute_powershell(self, code: str, timeout: int) -> dict:
        """执行PowerShell代码"""
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.ps1',
            delete=False,
            encoding='utf-8-sig'
        ) as f:
            f.write(code)
            script_path = f.name

        try:
            result = subprocess.run(
                ["powershell.exe", "-ExecutionPolicy", "Bypass", "-File", script_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace',
                cwd=str(self.workspace_dir)
            )

            return {
                "success": result.returncode == 0,
                "output": result.stdout.strip(),
                "error": result.stderr.strip() if result.returncode != 0 else ""
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": "",
                "error": f"执行超时（{timeout}秒）"
            }
        except Exception as e:
            return {
                "success": False,
                "output": "",
                "error": f"执行失败: {str(e)}"
            }
        finally:
            try:
                Path(script_path).unlink()
            except:
                pass

    def _execute_python(self, code: str, timeout: int) -> dict:
        """执行Python代码"""
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.py',
            delete=False,
            encoding='utf-8'
        ) as f:
            f.write(code)
            script_path = f.name

        try:
            result = subprocess.run(
                ["python", script_path],
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace',
                cwd=str(self.workspace_dir)
            )

            return {
                "success": result.returncode == 0,
                "output": result.stdout.strip(),
                "error": result.stderr.strip() if result.returncode != 0 else ""
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": "",
                "error": f"执行超时（{timeout}秒）"
            }
        except Exception as e:
            return {
                "success": False,
                "output": "",
                "error": f"执行失败: {str(e)}"
            }
        finally:
            try:
                Path(script_path).unlink()
            except:
                pass

    def _validate_code_safety(self, code: str, language: str) -> bool:
        """验证代码安全性"""
        code_lower = code.lower()

        dangerous_patterns = [
            r'\brm\s+-rf\b',
            r'\bformat\b.*\bc:\b',
            r'\bdel\b.*\/[sq]',
            r'\bremove-item\b.*-recurse.*-force',
            r'\binvoke-webrequest\b',
            r'\bwget\b',
            r'\bcurl\b',
            r'\bshutdown\b',
            r'\brestart-computer\b',
        ]

        for pattern in dangerous_patterns:
            if re.search(pattern, code_lower):
                return False

        return True

    def save_code(self, code: str, language: str, filename: str = None) -> Path:
        """保存代码到文件

        Args:
            code: 代码内容
            language: 代码语言
            filename: 文件名（可选）

        Returns:
            保存的文件路径
        """
        ext = "ps1" if language.lower() == "powershell" else "py"

        if filename is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"excel_code_{timestamp}.{ext}"
        elif not filename.endswith(f".{ext}"):
            filename = f"{filename}.{ext}"

        code_file = self.workspace_dir / filename
        encoding = 'utf-8-sig' if language.lower() == "powershell" else 'utf-8'
        code_file.write_text(code, encoding=encoding)

        return code_file
