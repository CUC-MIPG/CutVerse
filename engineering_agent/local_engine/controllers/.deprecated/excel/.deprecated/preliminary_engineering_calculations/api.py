from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from fastapi.responses import StreamingResponse

import os
import json
import asyncio
from pathlib import Path

from .iterative_pipeline import IterativeExcelPipeline


router = APIRouter()


class CalculationRequest(BaseModel):
    requirements: str
    file_path: str = "test_space/test.xlsx"


@router.post("/execute_calculation")
async def execute_calculation(request: CalculationRequest):
    """
    Execute Iterative Excel Pipeline (Streaming)
    Supports both absolute paths and relative paths/filenames.
    """
    print(f"Received calculation request: {request.requirements}")
    print(f"File path: {request.file_path}")

    # Determine paths
    base_dir = (
        Path(__file__).parent
    )  # .../controllers/excel/preliminary_engineering_calculations
    workspace_dir = base_dir / "test_space"
    conversation_dir = base_dir / "conv_his"

    # Check if file_path is absolute or relative
    file_path = Path(request.file_path)

    if file_path.is_absolute():
        # Use absolute path directly
        excel_file = file_path
        print(f"Using absolute path: {excel_file}")
    else:
        # Treat as filename or relative path, look in workspace_dir
        excel_file = workspace_dir / os.path.basename(request.file_path)
        print(f"Using relative path in workspace: {excel_file}")

    # Ensure workspace and conversation directories exist
    workspace_dir.mkdir(parents=True, exist_ok=True)
    conversation_dir.mkdir(parents=True, exist_ok=True)

    # Check if file exists
    if not excel_file.exists():
        raise HTTPException(
            status_code=404, detail=f"Excel file not found at {excel_file}"
        )

    async def event_generator():
        try:
            # Initialize Pipeline
            pipeline = IterativeExcelPipeline(
                workspace_dir=workspace_dir, conversation_dir=conversation_dir
            )

            # Best approach for FastAPI sync->async streaming:
            # Run the blocking code in a separate thread, and have it push to an asyncio.Queue.
            q: asyncio.Queue = asyncio.Queue()
            loop = asyncio.get_event_loop()

            def sync_callback(data):
                loop.call_soon_threadsafe(q.put_nowait, data)

            # Run pipeline in a separate thread
            def run_pipeline():
                try:
                    pipeline.run_iterative_pipeline(
                        excel_file_path=excel_file,
                        max_iterations=25,
                        llm_model="gpt-5.1",
                        api_keys=os.environ.get(
                            "OPENAI_API_KEY", {}
                        ),  # Handle string/dict mismatch
                        callback=sync_callback,
                    )
                except Exception as e:
                    sync_callback({"type": "error", "content": str(e)})
                finally:
                    sync_callback(None)  # Signal done

            import threading

            t = threading.Thread(target=run_pipeline)
            t.start()

            while True:
                data = await q.get()
                if data is None:
                    break
                yield json.dumps(data) + "\n"

        except Exception as e:
            error_msg = f"Error executing calculation: {str(e)}"
            print(error_msg)
            yield json.dumps({"type": "error", "content": error_msg}) + "\n"

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")


