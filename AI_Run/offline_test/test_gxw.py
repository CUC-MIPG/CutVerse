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
def save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir):
    """Saves the response data with timestamp to a JSON file."""
    try:
        # Create timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"response_{task_id}_screenshot{screenshot_idx}_{timestamp}.json"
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
def run_test(graph_dir, screenshots_dir, server_url, test_logs_dir):
    test_logger.info("Starting test for /generate_action endpoint...")

    # Total number of screenshots to process
    total_screenshots = len(os.listdir(screenshots_dir))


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
    query = "Set Up Challenge Target."
    action_history = {}
    
    # --- Process each screenshot sequentially ---
    screenshot_idx = 1
    request_count = 0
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
            "workflow_id": graph_dir,
            "uia_data": uia_data_payload,
            "screenshot": screenshot_base64,
            "query": query,
            "mode": "teach",
            "action_history": "", # 可以暂时不传
            "scaleFactor": "1.0x",
        }
        
        # Send request to server
        response = requests.post(server_url, json=payload, timeout=60)
        request_count += 1
        
        test_logger.info(f"Received response for screenshot {screenshot_idx}. Status Code: {response.status_code}")
        
        try:
            response_data = response.json()
            test_logger.info(f"\n\nResponse JSON for screenshot {screenshot_idx}:\n{json.dumps(response_data, indent=2, ensure_ascii=False)}\n\n")
            
            # Save response to file with timestamp
            save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir)
            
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
                    action_history[step_key] = f"{response_data['generated_plan']['action_from_planner']} {response_data['generated_action']}"
                    test_logger.info(f"Updated action history with step {screenshot_idx}")
                
                # Move to next screenshot
                screenshot_idx += 1
                request_count = 0  # Reset request count for new screenshot
            
        except requests.exceptions.JSONDecodeError:
            test_logger.error(f"Could not parse response as JSON for screenshot {screenshot_idx}.")
            test_logger.info(f"Response Text: {response.text}")
            import pdb; pdb.set_trace()

            
        # import pdb; pdb.set_trace()
        
    
    test_logger.info("Sequential testing for /generate_action endpoint finished.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run offline test for AI.Run.")
    parser.add_argument('--graph_dir', default="/mnt/efs/data/useit/test_space/71557517-fa69-4b61-b2c8-907518053671", help='Path to the graph directory.')
    parser.add_argument('--screenshots_dir', default="/mnt/efs/data/useit/test_space/71557517-fa69-4b61-b2c8-907518053671/screenshots", help='Path to the screenshots directory.')
    parser.add_argument('--port', type=int, default=7766, help='Server port for the action endpoint.')
    parser.add_argument('--test_logs_dir', default="/home/ubuntu/workspace/gxw/AI_Run/logs/test_logs", help='Directory to save test logs.')
    args = parser.parse_args()

    server_url = f"http://localhost:{args.port}/generate_action"
    
    test_start_time = time.time()
    run_test(args.graph_dir, args.screenshots_dir, server_url, args.test_logs_dir) 
    test_end_time = time.time()
    test_logger.info(f"Test finished in {test_end_time - test_start_time} seconds.")