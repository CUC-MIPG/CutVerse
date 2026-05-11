import requests
import json
import os
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="file_list")

DEFAULT_MCP_CLIENT_URL = "http://localhost:8080"


def call_file_list_tool(vm_id: str, session_id: str, mcp_client_url: str = DEFAULT_MCP_CLIENT_URL) -> Tuple[bool, str]:
    """Call the file listing tool and return (success, summary_text)."""
    try:
        # 直接调用工具 - 需要将参数包装在req字段中
        tool_request = {
            "vm_id": vm_id,
            "session_id": session_id,
            "tool_name": "list_all_paths",
            "arguments": {},
            "server_name": "filesystem"
        }
        
        response = requests.post(
            f"{mcp_client_url}/filesystem/list-all-paths",
            json=tool_request, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            logger.logger.debug(f"Response JSON: {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            if result.get("success"):
                data = result.get("data", {})
                paths = data.get("paths", [])
                summary_lines = []
                summary_lines.append(f"Fetched {len(paths)} paths for session {vm_id}/{session_id}")
                
                # 提取实际的路径字符串
                actual_paths = []
                for p in paths:
                    if isinstance(p, str):
                        actual_paths.append(p)
                    elif isinstance(p, dict) and 'path' in p:
                        actual_paths.append(p['path'])
                    else:
                        actual_paths.append(str(p))
                
                try:
                    dirs = sum(1 for p in actual_paths if Path(p).is_dir())
                    files = sum(1 for p in actual_paths if Path(p).is_file())
                    summary_lines.append(f"Stats: directories={dirs}, files={files}")
                except Exception as e:
                    summary_lines.append(f"Stats unavailable; total paths counted={len(actual_paths)} (error: {e})")
                
                # 显示前10个路径作为示例
                samples = []
                for i, path in enumerate(actual_paths[:10]):
                    try:
                        is_dir = Path(path).is_dir()
                        tag = "dir" if is_dir else "file"
                        samples.append(f"{i+1}. [{tag}] {path}")
                    except Exception:
                        samples.append(f"{i+1}. {path}")
                if samples:
                    summary_lines.append("Sample paths (first 5):")
                    summary_lines.extend([f"  {line}" for line in samples])
                if len(actual_paths) > 10:
                    summary_lines.append(f"... and {len(actual_paths) - 10} more")
                
                return True, "\n".join(summary_lines)
            else:
                message = result.get('message', 'Unknown error')
                logger.logger.error(f"list_all_paths failed: {message}")
                return False, f"Error: {message}"
        else:
            logger.logger.error(f"HTTP error {response.status_code}: {response.text}")
            return False, f"HTTP {response.status_code}: {response.text}"
            
    except Exception as e:
        logger.logger.exception(f"Exception in file list call: {e}")
        return False, f"Exception: {e}"
