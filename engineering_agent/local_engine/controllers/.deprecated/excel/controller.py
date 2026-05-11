"""
Excel Controller for Local Engine Architecture
Wraps existing Excel functionality into the unified controller pattern
"""

from typing import Dict, Any, List
from pathlib import Path
import asyncio
import logging
import sys
import os

from core import BaseController, ControllerResponse

# Import ExcelTextReader directly to avoid package init issues
# This avoids triggering LangChain dependencies in other excel_executor modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'excel_executor', 'text_based'))
from excel_reader import ExcelTextReader
sys.path.pop(0)

# Import excel_window_manager for active workbook detection
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'excel_executor'))
from excel_window_manager import get_active_workbook_path
sys.path.pop(0)


logger = logging.getLogger(__name__)


class ExcelController(BaseController):
    """
    Excel Controller

    Supported Actions:
    - get_snapshot: Get Excel sheet data snapshot
    - get_sheet_names: List all sheet names in an Excel file
    - get_sheet_summary: Get summary info for a specific sheet
    - execute_code: Execute PowerShell/Python code for Excel operations
    """

    def get_supported_actions(self) -> List[str]:
        """Return list of supported actions"""
        return ["get_snapshot", "get_sheet_names", "get_sheet_summary", "execute_code"]

    async def handle_action(
        self, action: str, params: Dict[str, Any]
    ) -> ControllerResponse:
        """
        Handle Excel actions

        Args:
            action: Action name
            params: Action parameters

        Returns:
            ControllerResponse with data or error
        """
        self.validate_action(action)

        try:
            if action == "get_snapshot":
                data = await self._get_snapshot(params)
            elif action == "get_sheet_names":
                data = await self._get_sheet_names(params)
            elif action == "get_sheet_summary":
                data = await self._get_sheet_summary(params)
            elif action == "execute_code":
                data = await self._execute_code(params)
            else:
                return ControllerResponse.error_response(
                    f"Unknown action: {action}"
                )

            return ControllerResponse.success_response(data)

        except FileNotFoundError as e:
            return ControllerResponse.error_response(f"File not found: {str(e)}")
        except ValueError as e:
            return ControllerResponse.error_response(f"Invalid parameter: {str(e)}")
        except Exception as e:
            logger.error(f"Error in {action}: {e}", exc_info=True)
            return ControllerResponse.error_response(f"Internal error: {str(e)}")

    async def _get_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get Excel sheet snapshot

        Required params:
            - file_path: Path to Excel file (or "ACTIVE_WORKBOOK" for current active workbook)
            - sheet_name: Sheet name to read

        Optional params:
            - include_formulas: Include formulas (default: True)
            - include_formats: Include formatting (default: False)
            - max_rows: Maximum rows to read (default: None = all)
            - max_cols: Maximum columns to read (default: None = all)
            - table_range: Table range like "1:360", "A:F", "A1:F360" (overrides max_rows/max_cols)

        Returns:
            SheetContent as dictionary
        """
        logger.info(f"[ExcelController._get_snapshot] file={params.get('file_path')}, sheet={params.get('sheet_name')}")

        # Validate required parameters
        self.validate_params(params, ["file_path", "sheet_name"])

        file_path = self._resolve_file_path(params["file_path"])
        sheet_name = params["sheet_name"]

        include_formulas = params.get("include_formulas", True)
        include_formats = params.get("include_formats", False)
        max_rows = params.get("max_rows")
        max_cols = params.get("max_cols")
        table_range = params.get("table_range")

        # Execute in thread pool to avoid blocking async event loop
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            self._read_excel_sync,
            file_path,
            sheet_name,
            include_formulas,
            include_formats,
            max_rows,
            max_cols,
            table_range,
        )

        return result

    def _read_excel_sync(
        self,
        file_path: str,
        sheet_name: str,
        include_formulas: bool,
        include_formats: bool,
        max_rows: int,
        max_cols: int,
        table_range: str,
    ) -> Dict[str, Any]:
        """
        Synchronous Excel reading (runs in thread pool)

        Returns:
            SheetContent as dictionary
        """
        with ExcelTextReader(file_path) as reader:
            content = reader.read_sheet_content(
                sheet_name=sheet_name,
                include_formulas=include_formulas,
                include_formats=include_formats,
                max_rows=max_rows,
                max_cols=max_cols,
                table_range=table_range,
            )
            return content.to_dict()

    def _resolve_file_path(self, file_path: str) -> str:
        """
        Resolve file path, handling ACTIVE_WORKBOOK special marker.

        Args:
            file_path: Path to Excel file or "ACTIVE_WORKBOOK"

        Returns:
            Resolved file path

        Raises:
            ValueError: If ACTIVE_WORKBOOK cannot be resolved
        """
        if file_path == "ACTIVE_WORKBOOK":
            logger.info("[ExcelController] Resolving ACTIVE_WORKBOOK...")
            result = get_active_workbook_path()
            if not result["success"]:
                raise ValueError(f"Cannot get active workbook: {result['message']}")
            resolved_path = result["file_path"]
            logger.info(f"[ExcelController] Active workbook path: {resolved_path}")
            return resolved_path
        return file_path

    async def _get_sheet_names(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get all sheet names in an Excel file

        Required params:
            - file_path: Path to Excel file (or "ACTIVE_WORKBOOK")

        Returns:
            {"sheets": ["Sheet1", "Sheet2", ...]}
        """
        # Validate required parameters
        self.validate_params(params, ["file_path"])

        file_path = self._resolve_file_path(params["file_path"])

        # Execute in thread pool
        loop = asyncio.get_running_loop()
        sheets = await loop.run_in_executor(
            None, self._list_sheets_sync, file_path
        )

        return {"sheets": sheets}

    def _list_sheets_sync(self, file_path: str) -> List[str]:
        """
        Synchronous sheet listing (runs in thread pool)

        Returns:
            List of sheet names
        """
        with ExcelTextReader(file_path) as reader:
            return reader.list_sheets()

    async def _get_sheet_summary(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get summary info for a sheet

        Required params:
            - file_path: Path to Excel file (or "ACTIVE_WORKBOOK")
            - sheet_name: Sheet name

        Returns:
            Summary dictionary with max_row, max_col, etc.
        """
        # Validate required parameters
        self.validate_params(params, ["file_path", "sheet_name"])

        file_path = self._resolve_file_path(params["file_path"])
        sheet_name = params["sheet_name"]

        # Execute in thread pool
        loop = asyncio.get_running_loop()
        summary = await loop.run_in_executor(
            None, self._get_summary_sync, file_path, sheet_name
        )

        return summary

    def _get_summary_sync(self, file_path: str, sheet_name: str) -> Dict[str, Any]:
        """
        Synchronous summary retrieval (runs in thread pool)

        Returns:
            Summary dictionary
        """
        with ExcelTextReader(file_path) as reader:
            return reader.get_sheet_summary(sheet_name)

    async def _execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute Excel code (PowerShell/Python)

        Required params:
            - code: Code to execute (PowerShell or Python)

        Optional params:
            - language: "PowerShell" or "Python" (default: "PowerShell")
            - timeout: Execution timeout in seconds (default: 120)

        Returns:
            Execution result dictionary
        """
        logger.info(f"[ExcelController._execute_code] lang={params.get('language', 'PowerShell')}, code_len={len(params.get('code', ''))}")

        # Validate required parameters
        self.validate_params(params, ["code"])

        code = params["code"]
        language = params.get("language", "PowerShell")
        timeout = params.get("timeout", 120)

        # Execute in thread pool
        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(
            None,
            self._execute_code_sync,
            code,
            language,
            timeout
        )

        return result

    def _execute_code_sync(
        self,
        code: str,
        language: str,
        timeout: int
    ) -> Dict[str, Any]:
        """
        Synchronous code execution (runs in thread pool)

        Returns:
            Execution result dictionary
        """
        import subprocess
        import tempfile

        code_file = None

        try:
            # Create temporary file for code
            suffix = ".ps1" if language.lower() == "powershell" else ".py"

            # For PowerShell, use UTF-8 with BOM to avoid encoding issues on Windows
            # For Python, use UTF-8 without BOM (standard)
            if language.lower() == "powershell":
                encoding = 'utf-8-sig'  # UTF-8 with BOM
            else:
                encoding = 'utf-8'

            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix=suffix,
                delete=False,
                encoding=encoding
            ) as f:
                f.write(code)
                code_file = f.name

            logger.info(f"[ExcelController] Code written to: {code_file}")

            # Execute code
            if language.lower() == "powershell":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", code_file]
            else:
                cmd = ["python", code_file]

            logger.info(f"[ExcelController] Executing: {' '.join(cmd)}")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )

            if result.returncode == 0:
                logger.info("[ExcelController] Code execution successful")
                return {
                    "success": True,
                    "output": result.stdout,
                    "error": None,
                    "return_code": result.returncode
                }
            else:
                logger.error(f"[ExcelController] Code execution failed: {result.stderr}")
                return {
                    "success": False,
                    "output": result.stdout,
                    "error": result.stderr,
                    "return_code": result.returncode
                }

        except subprocess.TimeoutExpired:
            logger.error(f"[ExcelController] Code execution timeout after {timeout}s")
            return {
                "success": False,
                "output": "",
                "error": f"Execution timeout after {timeout} seconds",
                "return_code": -1
            }
        except Exception as e:
            logger.error(f"[ExcelController] Code execution error: {e}", exc_info=True)
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "return_code": -1
            }
        finally:
            # Clean up temp file
            if code_file:
                try:
                    Path(code_file).unlink()
                except Exception:
                    pass