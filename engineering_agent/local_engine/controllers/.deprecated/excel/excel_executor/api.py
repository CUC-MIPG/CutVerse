from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from fastapi.responses import StreamingResponse
from typing import Optional

import os
import json
import asyncio
from pathlib import Path

# Import the SheetProcessor using relative import
from .text_based import SheetProcessor
from .core import load_api_keys
from .excel_window_manager import open_or_activate_excel


router = APIRouter()


class ExcelExecutorRequest(BaseModel):
    requirements: str
    excel_path: str = "test_space/test_real.xlsx"
    sheet_name: str = "Sheet3"
    table_range: Optional[str] = None  # e.g., "1:360", "A:F", "A1:F360"


@router.post("/execute_excel_text")
async def execute_excel_text(request: ExcelExecutorRequest):
    """
    Execute Excel Text-Based Executor (Streaming)
    Generates and executes PowerShell/Python code to modify Excel based on natural language.
    """
    print(f"Received Excel executor request: {request.requirements}")

    # Determine paths
    base_dir = Path(__file__).parent  # .../controllers/excel/excel_executor
    workspace_dir = base_dir / "examples" / "test_output"

    # Resolve excel path - try both relative and absolute
    if Path(request.excel_path).is_absolute():
        excel_file = Path(request.excel_path)
    else:
        # Try relative to base_dir parent (controllers/excel/)
        excel_file = base_dir.parent / request.excel_path

    # Ensure workspace exists
    workspace_dir.mkdir(parents=True, exist_ok=True)

    if not excel_file.exists():
        raise HTTPException(
            status_code=404, detail=f"Excel file not found at {excel_file}"
        )

    async def event_generator():
        try:
            # Load API keys
            api_keys = load_api_keys()

            # Best approach for FastAPI sync->async streaming:
            # Run the blocking code in a separate thread, and have it push to an asyncio.Queue.
            q: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_event_loop()

            def sync_callback(data):
                """Callback to send events from sync code to async generator"""
                loop.call_soon_threadsafe(q.put_nowait, data)

            # Run processor in a separate thread
            def run_processor():
                try:
                    # Send initial status
                    sync_callback({"type": "status", "content": "Opening/activating Excel window..."})

                    # Open or activate Excel window first
                    excel_result = open_or_activate_excel(str(excel_file))
                    if excel_result["success"]:
                        sync_callback({
                            "type": "status",
                            "content": f"✓ {excel_result['message']}"
                        })
                    else:
                        sync_callback({
                            "type": "warning",
                            "content": f"⚠ Could not open Excel window: {excel_result['message']}"
                        })

                    # Start processing
                    sync_callback({"type": "status", "content": "Starting Excel text processor..."})

                    # Initialize Processor with progress callback
                    processor = SheetProcessor(
                        workspace_dir=workspace_dir,
                        progress_callback=sync_callback  # 🔥 传递回调函数
                    )

                    result = processor.process_sheet(
                        excel_path=str(excel_file),
                        sheet_name=request.sheet_name,
                        user_instruction=request.requirements,
                        language="PowerShell",
                        llm_model="gpt-5.1",
                        api_keys=api_keys,
                        execute_immediately=True,
                        max_rows=None,  # Process all rows (unless table_range specified)
                        table_range=request.table_range
                    )

                    # Send result
                    if result.success:
                        sync_callback({
                            "type": "status",
                            "content": f"Code generated: {result.code_file_path}"
                        })

                        if result.execution_result and result.execution_result.get('success'):
                            sync_callback({
                                "type": "status",
                                "content": "Code executed successfully!"
                            })
                            sync_callback({
                                "type": "finished",
                                "content": {
                                    "success": True,
                                    "code_file": result.code_file_path,
                                    "output": result.execution_result.get('output', '')
                                }
                            })
                        else:
                            error_msg = result.execution_result.get('error', 'Unknown error') if result.execution_result else 'No execution result'
                            sync_callback({
                                "type": "error",
                                "content": f"Execution failed: {error_msg}"
                            })
                    else:
                        sync_callback({
                            "type": "error",
                            "content": f"Processing failed: {result.error}"
                        })

                except Exception as e:
                    sync_callback({"type": "error", "content": str(e)})
                finally:
                    sync_callback(None)  # Signal done

            import threading

            t = threading.Thread(target=run_processor)
            t.start()

            # Stream events from queue
            while True:
                data = await q.get()
                if data is None:
                    break
                yield json.dumps(data) + "\n"

        except Exception as e:
            error_msg = f"Error executing Excel text processor: {str(e)}"
            print(error_msg)
            yield json.dumps({"type": "error", "content": error_msg}) + "\n"

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")
