"""
AI.Run Async Streaming Server Offline Test Script

This script tests both streaming and non-streaming endpoints of app_async.py:

1. Streaming mode: Tests /generate_action_stream endpoint (Server-Sent Events)
   Usage: python test_app_async_offline.py --streaming

2. Non-streaming mode: Tests /generate_action endpoint (backward compatibility)
   Usage: python test_app_async_offline.py --non-streaming

3. Both modes: Tests both endpoints for comparison
   Usage: python test_app_async_offline.py (default)

The streaming mode parses Server-Sent Events (SSE) data in real-time,
while the non-streaming mode collects all events and returns final result.

Examples:
  # Test both endpoints
  python test_app_async_offline.py --graph_dir my_workflow

  # Test only streaming endpoint
  python test_app_async_offline.py --streaming --graph_dir my_workflow
  
  # Test only non-streaming endpoint  
  python test_app_async_offline.py --non-streaming --graph_dir my_workflow

  # Test with custom port and screenshots directory
  python test_app_async_offline.py --port 8000 --screenshots_dir /path/to/screenshots
"""

import os
import sys
import json
import base64
import uuid
import logging
from pathlib import Path
import requests
from datetime import datetime, timezone, timedelta
import time
import argparse
from typing import Dict, Any, List, Iterator

# --- Logger for this test script ---
test_logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

# --- Helper function to load and encode screenshot ---
def load_and_encode_screenshot(image_path: str) -> str:
    """Loads an image from path and returns its base64 encoded string."""
    try:
        with open(image_path, "rb") as image_file:
            encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
        test_logger.info(f"Successfully loaded and encoded screenshot from: {image_path}")
        return encoded_string
    except FileNotFoundError:
        test_logger.error(f"Screenshot file not found at: {image_path}")
        return None
    except Exception as e:
        test_logger.error(f"Error loading or encoding screenshot from {image_path}: {e}")
        return None

# --- Helper function to save response ---
def save_response_with_timestamp(response_data: Dict[str, Any], task_id: str, screenshot_idx: int, test_logs_dir: str, mode: str = "async"):
    """Saves the response data with timestamp to a JSON file."""
    try:
        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"response_{mode}_{task_id}_screenshot{screenshot_idx}_{timestamp}.json"
        filepath = os.path.join(test_logs_dir, filename)
        
        # Ensure directory exists
        os.makedirs(test_logs_dir, exist_ok=True)
        
        # Save response to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(response_data, f, indent=2, ensure_ascii=False)
            
        test_logger.info(f"Saved response to: {filepath}")
        return True
    except Exception as e:
        test_logger.error(f"Error saving response to file: {e}")
        return False

# --- Helper function to parse SSE events ---
def parse_sse_event(line: str) -> Dict[str, Any]:
    """Parses a single SSE event line."""
    if line.startswith("data: "):
        try:
            data_str = line[6:]  # Remove "data: " prefix
            return json.loads(data_str)
        except json.JSONDecodeError as e:
            test_logger.warning(f"Failed to parse SSE data: {data_str}, error: {e}")
            return None
    return None

# --- Streaming test function ---
def test_streaming_endpoint(payload: Dict[str, Any], server_url: str, task_id: str, screenshot_idx: int, test_logs_dir: str) -> Dict[str, Any]:
    """Test the streaming /generate_action_stream endpoint with detailed SSE logging."""
    test_logger.info(f"Testing STREAMING endpoint: {server_url}")
    
    # Collect all events
    all_events = []
    reasoning_text = ""
    final_action = None
    final_metadata = None
    final_result = None
    token_usage = {}
    
    try:
        # Send streaming request
        with requests.post(server_url, json=payload, stream=True, timeout=300) as response:
            test_logger.info(f"Streaming request sent. Status Code: {response.status_code}")
            
            if response.status_code != 200:
                test_logger.error(f"Streaming request failed with status {response.status_code}: {response.text}")
                return {"error": f"HTTP {response.status_code}: {response.text}"}
            
            # Parse SSE events with detailed logging
            for line in response.iter_lines(decode_unicode=True):
                if line.strip():
                    event_data = parse_sse_event(line)
                    if event_data:
                        all_events.append(event_data)
                        event_type = event_data.get("type", "")
                        
                        # Detailed event logging to see planner -> actor flow
                        if event_type == "status":
                            test_logger.info(f"📋 STATUS: {event_data.get('content', '')}")
                        elif event_type == "node_start":
                            node_info = event_data.get("content", {})
                            test_logger.info(f"🚀 NODE START: {node_info.get('node_type', '')} ({node_info.get('node_id', '')})")
                        elif event_type == "reasoning_delta":
                            content = event_data.get("content", "")
                            reasoning_text += content
                            test_logger.info(f"💭 PLANNER THINKING: {content[:100]}...")
                        elif event_type == "reasoning_summary":
                            content = event_data.get("content", "")
                            reasoning_text += "\n\nSummary: " + content
                            test_logger.info(f"📝 PLANNER SUMMARY: {content[:100]}...")
                        elif event_type == "tool_call":
                            final_action = event_data.get("action")
                            action_type = final_action.get("type", "") if final_action else "unknown"
                            test_logger.info(f"🎯 ACTOR ACTION: {action_type}")
                        elif event_type == "metadata":
                            final_metadata = event_data.get("content", {})
                            token_usage = final_metadata.get("token_usage", {})
                            cost = final_metadata.get("cost_usd", 0)
                            test_logger.info(f"📊 METADATA: Cost=${cost:.4f}, Tokens={token_usage}")
                        elif event_type == "node_complete":
                            node_info = event_data.get("content", {})
                            test_logger.info(f"✅ NODE COMPLETE: {node_info.get('node_type', '')} -> {node_info.get('next_node_id', 'END')}")
                        elif event_type == "final_result":
                            final_result = event_data.get("content", {})
                            test_logger.info(f"🏁 FINAL RESULT: Step completed with progress update")
                        elif event_type == "done":
                            test_logger.info("🎉 STREAMING COMPLETED")
                            break
                        elif event_type == "error":
                            test_logger.error(f"❌ ERROR: {event_data.get('content')}")
                            break
                        elif event_type == "workflow_complete":
                            test_logger.info("🏆 WORKFLOW COMPLETED")
                            break
                        else:
                            test_logger.info(f"📦 {event_type.upper()}: {str(event_data)[:100]}...")
        
        # Construct streaming response summary
        streaming_result = {
            "status": "success",
            "mode": "streaming",
            "events_received": len(all_events),
            "final_action": final_action,
            "reasoning_process": reasoning_text,
            "token_usage": token_usage,
            "cost_usd": final_metadata.get("cost_usd", 0.0) if final_metadata else 0.0,
            "action_summary": final_metadata.get("action_summary", "") if final_metadata else "",
            "all_events": all_events,
            "final_result": final_result,
            "complete_flag": any(e.get("type") == "workflow_complete" for e in all_events)
        }
        
        # Save streaming result
        save_response_with_timestamp(streaming_result, task_id, screenshot_idx, test_logs_dir, "streaming")
        
        return streaming_result
        
    except requests.exceptions.Timeout:
        test_logger.error("Streaming request timed out")
        return {"error": "Request timed out"}
    except requests.exceptions.ConnectionError:
        test_logger.error("Connection error during streaming")
        return {"error": "Connection error"}
    except Exception as e:
        test_logger.error(f"Unexpected error in streaming test: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}

# --- Non-streaming test function ---
def test_non_streaming_endpoint(payload: Dict[str, Any], server_url: str, task_id: str, screenshot_idx: int, test_logs_dir: str) -> Dict[str, Any]:
    """Test the non-streaming /generate_action endpoint."""
    test_logger.info(f"Testing NON-STREAMING endpoint: {server_url}")
    
    try:
        # Send non-streaming request
        response = requests.post(server_url, json=payload, timeout=300)
        test_logger.info(f"Non-streaming request sent. Status Code: {response.status_code}")
        
        if response.status_code != 200:
            test_logger.error(f"Non-streaming request failed with status {response.status_code}: {response.text}")
            return {"error": f"HTTP {response.status_code}: {response.text}"}
        
        # Parse response
        response_data = response.json()
        response_data["mode"] = "non-streaming"
        
        # Save non-streaming result
        save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir, "non-streaming")
        
        test_logger.info(f"Non-streaming response received successfully")
        return response_data
        
    except requests.exceptions.Timeout:
        test_logger.error("Non-streaming request timed out")
        return {"error": "Request timed out"}
    except requests.exceptions.ConnectionError:
        test_logger.error("Connection error during non-streaming")
        return {"error": "Connection error"}
    except requests.exceptions.JSONDecodeError:
        test_logger.error("Failed to parse non-streaming response as JSON")
        return {"error": "Invalid JSON response"}
    except Exception as e:
        test_logger.error(f"Unexpected error in non-streaming test: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}

# --- Main test function ---
def run_async_test(graph_dir: str, screenshots_dir: str, base_server_url: str, test_logs_dir: str, 
                  test_streaming: bool = True, test_non_streaming: bool = True):
    """Run tests for app_async.py endpoints."""
    test_logger.info(f"Starting async server test...")
    test_logger.info(f"Test streaming: {test_streaming}, Test non-streaming: {test_non_streaming}")

    if not os.path.isdir(screenshots_dir):
        test_logger.error(f"Screenshots directory not found: {screenshots_dir}. Please create it.")
        return

    # Create test logs directory if it doesn't exist
    os.makedirs(test_logs_dir, exist_ok=True)

    # --- Create base UIA data ---
    uia_data_payload = {}

    # --- Initialize variables ---
    # Generate timestamp in format ddmm_hhmmssss
    utc_plus_8 = timezone(timedelta(hours=8))  # UTC+8 timezone
    now = datetime.now(utc_plus_8)  # utc+8
    timestamp = now.strftime("%m%d_%H%M%S") + f"{now.microsecond//1000:03d}"
    uuid_hex8 = uuid.uuid4().hex[:8]
    task_id = f"async_test_{timestamp}_{uuid_hex8}"
    user_id = f"test_user_{uuid_hex8}"
    query = "Set Up Challenge Target."
    
    # --- Process each screenshot sequentially ---
    screenshot_idx = 1
    request_count = 0

    total_screenshots = 5
    max_requests_per_screenshot = 5  # Prevent infinite loops
    
    while screenshot_idx < total_screenshots:
        screenshot_path = os.path.join(screenshots_dir, f"{screenshot_idx}.png")
        test_logger.info(f"Processing screenshot {screenshot_idx}/{total_screenshots}: {screenshot_path} (Request #{request_count + 1})")
        
        # Load and encode the current screenshot
        screenshot_base64 = load_and_encode_screenshot(screenshot_path)
        if not screenshot_base64:
            test_logger.error(f"Failed to load screenshot {screenshot_idx}. Stopping test.")
            break
        
        # Prepare payload for this request
        payload = {
            "task_id": task_id,
            "user_id": user_id,
            "workflow_id": graph_dir,
            "uia_data": uia_data_payload,
            "screenshot": screenshot_base64,
            "query": query,
            "mode": "teach",
            "scaleFactor": "1.0x",
        }
        
        # Test results storage
        streaming_result = None
        non_streaming_result = None
        
        # Test streaming endpoint
        if test_streaming:
            streaming_url = f"{base_server_url}/generate_action_stream"
            streaming_result = test_streaming_endpoint(
                payload, streaming_url, task_id, screenshot_idx, test_logs_dir
            )
            
            if "error" in streaming_result:
                test_logger.error(f"Streaming test failed: {streaming_result['error']}")
            else:
                test_logger.info(f"Streaming test completed. Events received: {streaming_result.get('events_received', 0)}")
        
        # Test non-streaming endpoint
        if test_non_streaming:
            non_streaming_url = f"{base_server_url}/generate_action"
            non_streaming_result = test_non_streaming_endpoint(
                payload, non_streaming_url, task_id, screenshot_idx, test_logs_dir
            )
            
            if "error" in non_streaming_result:
                test_logger.error(f"Non-streaming test failed: {non_streaming_result['error']}")
            else:
                test_logger.info(f"Non-streaming test completed successfully")
        
        # Determine which result to use for flow control (prefer non-streaming for consistency)
        control_result = non_streaming_result or streaming_result
        
        if not control_result or "error" in control_result:
            test_logger.error(f"Both tests failed for screenshot {screenshot_idx}. Stopping.")
            break
        
        # Compare results if both tests were run
        if test_streaming and test_non_streaming and streaming_result and non_streaming_result:
            compare_results(streaming_result, non_streaming_result, screenshot_idx)
        
        request_count += 1
        
        # Check result to decide whether to advance to next screenshot (following test_airun_offline.py logic)
        # For streaming results, check final_result content, for non-streaming check direct fields
        if control_result.get("mode") == "streaming":
            final_result = control_result.get("final_result", {})
            result_type = final_result.get("node_type", "") if final_result else ""
            completed_flag = control_result.get("complete_flag", False)
        else:
            result_type = control_result.get("node_type", "")
            completed_flag = control_result.get("complete_flag", False)
        
        if completed_flag:
            test_logger.info(f"Received completed_flag response. Ending test.")
            break
        
        if result_type == "flow-control-node":
            test_logger.info(f"Received flow-control-node response. Resending same screenshot {screenshot_idx}.")
            # Don't increment screenshot_idx, but check for infinite loop protection
            if request_count % max_requests_per_screenshot == 0:
                test_logger.warning(f"Sent {request_count} requests for screenshot {screenshot_idx}. Continuing...")
        else:
            test_logger.info(f"Received non-flow-control-node response (result_type: {result_type}). Moving to next screenshot.")
            # Move to next screenshot
            screenshot_idx += 1
            request_count = 0  # Reset request count for new screenshot
        
    test_logger.info(f"Async server testing finished.")

# --- Helper function to compare results ---
def compare_results(streaming_result: Dict[str, Any], non_streaming_result: Dict[str, Any], screenshot_idx: int):
    """Compare streaming vs non-streaming results."""
    test_logger.info(f"\n--- COMPARISON for Screenshot {screenshot_idx} ---")
    
    # Compare final actions
    streaming_action = streaming_result.get("final_action")
    non_streaming_action = non_streaming_result.get("generated_action")
    
    if streaming_action == non_streaming_action:
        test_logger.info("✅ Actions match between streaming and non-streaming")
    else:
        test_logger.warning("⚠️  Actions differ between streaming and non-streaming")
        test_logger.warning(f"Streaming action: {streaming_action}")
        test_logger.warning(f"Non-streaming action: {non_streaming_action}")
    
    # Compare token usage
    streaming_tokens = streaming_result.get("token_usage", {})
    non_streaming_tokens = non_streaming_result.get("token_usage", {})
    
    if streaming_tokens == non_streaming_tokens:
        test_logger.info("✅ Token usage matches")
    else:
        test_logger.info(f"📊 Token usage - Streaming: {streaming_tokens}, Non-streaming: {non_streaming_tokens}")
    
    # Compare costs
    streaming_cost = streaming_result.get("cost_usd", 0)
    non_streaming_cost = non_streaming_result.get("cost_usd", 0)
    
    if abs(streaming_cost - non_streaming_cost) < 0.001:  # Allow small floating point differences
        test_logger.info("✅ Costs match")
    else:
        test_logger.info(f"💰 Cost difference - Streaming: ${streaming_cost:.4f}, Non-streaming: ${non_streaming_cost:.4f}")

    test_logger.info("--- END COMPARISON ---\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run offline test for AI.Run Async Streaming Server. Tests both streaming and non-streaming endpoints.")
    
    parser.add_argument('--graph_dir', default="2e2929cb-f8c3-4c19-a218-873daeacf9bd", help='Path to the graph directory.')
    parser.add_argument('--screenshots_dir', default="/home/ubuntu/workspace/gxw/useit-new/AI_Run/offline_test/graph_logic_test/screenshots", help='Path to the screenshots directory.')
    parser.add_argument('--port', type=int, default=8000, help='Server port (default: 8000 for app_async.py).')
    parser.add_argument('--test_logs_dir', default="/home/ubuntu/workspace/gxw/useit-new/AI_Run/logs/async_test_logs", help='Directory to save test logs.')
    
    # Mode selection arguments
    parser.add_argument('--streaming', action='store_true', help='Test only streaming endpoint (/generate_action_stream).')
    parser.add_argument('--non-streaming', action='store_true', help='Test only non-streaming endpoint (/generate_action).')
    
    args = parser.parse_args()

    # Determine which tests to run
    if args.streaming and args.non_streaming:
        test_streaming = True
        test_non_streaming = True
    elif args.streaming:
        test_streaming = True
        test_non_streaming = False
    elif args.non_streaming:
        test_streaming = False
        test_non_streaming = True
    else:
        # Default: test both
        test_streaming = True
        test_non_streaming = True

    # Convert relative path to absolute path if needed
    if not os.path.isabs(args.screenshots_dir):
        args.screenshots_dir = os.path.join(os.path.dirname(__file__), args.screenshots_dir)
    
    base_server_url = f"http://localhost:{args.port}"
    
    test_start_time = time.time()
    run_async_test(
        graph_dir=args.graph_dir,
        screenshots_dir=args.screenshots_dir,
        base_server_url=base_server_url,
        test_logs_dir=args.test_logs_dir,
        test_streaming=test_streaming,
        test_non_streaming=test_non_streaming
    )
    test_end_time = time.time()
    test_logger.info(f"Async test finished in {test_end_time - test_start_time:.2f} seconds.")