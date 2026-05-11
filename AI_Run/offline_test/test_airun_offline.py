"""
AI.Run Offline Test Script

This script tests both regular and checkpoint functionality:

1. Regular mode (default): Tests /generate_action endpoint
   Usage: python test_airun_offline_from_ckpt.py

2. Checkpoint mode: Tests /generate_action_from_checkpoint endpoint  
   Usage: python test_airun_offline_from_ckpt.py --checkpoint --node_id 1754500965251

The checkpoint mode allows testing resumption from a specific node in the workflow,
useful for testing persistent session progress functionality.

Examples:
  # Test regular workflow from beginning
  python test_airun_offline_from_ckpt.py --graph_dir my_workflow

  # Test checkpoint functionality from specific node
  python test_airun_offline_from_ckpt.py --checkpoint --node_id 1754500965251 --graph_dir my_workflow
  
  # Test with custom port and screenshots directory
  python test_airun_offline_from_ckpt.py --checkpoint --node_id 1754500965251 \
    --port 8080 --screenshots_dir /path/to/screenshots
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

# --- Logger for this test script ---
test_logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(name)s - %(message)s')

# --- Helper function to load and encode screenshot ---
def load_and_encode_screenshot(image_path):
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
def save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir, checkpoint_mode=False, checkpoint_node_id=None):
    """Saves the response data with timestamp to a JSON file."""
    try:
        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        mode_prefix = "checkpoint" if checkpoint_mode else "regular"
        checkpoint_suffix = f"_node{checkpoint_node_id}" if checkpoint_mode and checkpoint_node_id else ""
        filename = f"response_{mode_prefix}_{task_id}_screenshot{screenshot_idx}{checkpoint_suffix}_{timestamp}.json"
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

# --- Main test function ---
def run_test(graph_dir, screenshots_dir, server_url, test_logs_dir, checkpoint_mode=False, checkpoint_node_id=None):
    endpoint_name = "/generate_action_from_checkpoint" if checkpoint_mode else "/generate_action"
    test_logger.info(f"Starting test for {endpoint_name} endpoint...")
    
    if checkpoint_mode:
        if not checkpoint_node_id:
            test_logger.error("Checkpoint mode enabled but no checkpoint_node_id provided!")
            return
        test_logger.info(f"Checkpoint mode: Starting from node_id = {checkpoint_node_id}")
    else:
        test_logger.info("Regular mode: Starting from beginning of workflow")


    if not os.path.isdir(screenshots_dir):
        test_logger.error(f"Screenshots directory not found: {screenshots_dir}. Please create it.")
        return

    # Create test logs directory if it doesn't exist
    os.makedirs(test_logs_dir, exist_ok=True)

    # --- Create base UIA data ---
    uia_data_payload = {}

    # --- Initialize variables ---
    # Generate timestamp in format ddmm_hhmmssss

    from datetime import datetime, timezone, timedelta
    utc_plus_8 = timezone(timedelta(hours=8))  # UTC+8 timezone
    now = datetime.now(utc_plus_8)  # utc+8
    timestamp = now.strftime("%m%d_%H%M%S") + f"{now.microsecond//1000:03d}"
    uuid_hex8 = uuid.uuid4().hex[:8]
    task_id = f"test_{timestamp}_{uuid_hex8}"
    user_id = f"test_user_{uuid_hex8}"
    query = "Set Up Challenge Target."
    # action_history = {}
    
    # --- Process each screenshot sequentially ---
    screenshot_idx = 1
    request_count = 0

    # total_screenshots = len(os.listdir(screenshots_dir))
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
        
        # Add node_id for checkpoint mode
        if checkpoint_mode and checkpoint_node_id:
            payload["node_id"] = checkpoint_node_id
            test_logger.info(f"Added node_id to payload: {checkpoint_node_id}")
        
        # Send request to server
        response = requests.post(server_url, json=payload, timeout=60)
        request_count += 1
        
        test_logger.info(f"Received response for screenshot {screenshot_idx}. Status Code: {response.status_code}")
        
        try:
            response_data = response.json()
            test_logger.info(f"\n\nResponse JSON for screenshot {screenshot_idx}:\n{json.dumps(response_data, indent=2, ensure_ascii=False)}\n\n")
            
            # Save response to file with timestamp
            save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir, checkpoint_mode, checkpoint_node_id)
            
            # Check result_type to decide whether to advance to next screenshot
            result_type = response_data.get("node_type", "")
            completed_flag = response_data.get("complete_flag", False)
            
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
                # Update action history with the response for the next request
                if "generated_action" in response_data:
                    # Add the current action to history
                    step_key = f"step_{screenshot_idx}"
                    # action_history[step_key] = f"{response_data['generated_plan']['action_from_planner']} {response_data['generated_action']}"
                    test_logger.info(f"Updated action history with step {screenshot_idx}")
                
                # Move to next screenshot
                screenshot_idx += 1
                request_count = 0  # Reset request count for new screenshot
            
        except requests.exceptions.JSONDecodeError:
            test_logger.error(f"Could not parse response as JSON for screenshot {screenshot_idx}.")
            test_logger.info(f"Response Text: {response.text}")
            import pdb; pdb.set_trace()

            
        # import pdb; pdb.set_trace()
        
            
    endpoint_name = "/generate_action_from_checkpoint" if checkpoint_mode else "/generate_action"
    test_logger.info(f"Sequential testing for {endpoint_name} endpoint finished.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run offline test for AI.Run. Supports both regular /generate_action and checkpoint /generate_action_from_checkpoint endpoints.")
    
    parser.add_argument('--graph_dir', default="2e2929cb-f8c3-4c19-a218-873daeacf9bd", help='Path to the graph directory.')
    # parser.add_argument('--graph_dir', default="graph_logic_test", help='Path to the graph directory.')
    parser.add_argument('--screenshots_dir', default="/home/ubuntu/workspace/gxw/AI_Run/.cache/test/infinite_screenshots", help='Path to the screenshots directory.')
    
    # parser.add_argument('--graph_dir', default="fd78b405-b33d-4192-babc-1188f871cd0f", help='Path to the graph directory.')
    # parser.add_argument('--screenshots_dir', default="/home/ubuntu/workspace/gxw/AI_Run/test_space/fd78b405-b33d-4192-babc-1188f871cd0f/screenshots", help='Path to the screenshots directory.')
    
    parser.add_argument('--port', type=int, default=5000, help='Server port for the action endpoint.')
    parser.add_argument('--test_logs_dir', default="/home/ubuntu/workspace/gxw/AI_Run/logs/test_logs", help='Directory to save test logs.')
    
    # Checkpoint-related arguments
    parser.add_argument('--checkpoint', action='store_true', help='Enable checkpoint mode to test /generate_action_from_checkpoint endpoint.')
    parser.add_argument('--node_id', type=str, help='Node ID to start from in checkpoint mode (e.g., "1754500965251").')
    
    args = parser.parse_args()

    # Determine endpoint URL based on checkpoint mode
    endpoint = "generate_action_from_checkpoint" if args.checkpoint else "generate_action"
    server_url = f"http://localhost:{args.port}/{endpoint}"
    
    # Validate checkpoint mode arguments
    if args.checkpoint and not args.node_id:
        test_logger.error("Checkpoint mode requires --node_id parameter. Example: --node_id 1754500965251")
        sys.exit(1)
    
    test_start_time = time.time()
    run_test(
        graph_dir=args.graph_dir, 
        screenshots_dir=args.screenshots_dir, 
        server_url=server_url, 
        test_logs_dir=args.test_logs_dir,
        checkpoint_mode=args.checkpoint,
        checkpoint_node_id=args.node_id
    ) 
    test_end_time = time.time()
    test_logger.info(f"Test finished in {test_end_time - test_start_time} seconds.")