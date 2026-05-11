"""
AI.Run Offline Test Script

This script comprehensively tests the AI.Run system including:

1. Regular mode (default): Tests /generate_action endpoint
2. Checkpoint mode: Tests /generate_action_from_checkpoint endpoint  
3. Progress tracking: Tests task session progress APIs
4. Cost monitoring: Tests user usage and cost tracking APIs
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
        # test_logger.info(f"Successfully loaded and encoded screenshot from: {image_path}")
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

# --- Helper function to save additional API response ---
def save_api_response(response_data, api_name, task_id, screenshot_idx, test_logs_dir):
    """Saves API response data to a JSON file."""
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{api_name}_{task_id}_screenshot{screenshot_idx}_{timestamp}.json"
        filepath = os.path.join(test_logs_dir, filename)
        
        os.makedirs(test_logs_dir, exist_ok=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(response_data, f, indent=2, ensure_ascii=False)
            
        test_logger.info(f"Saved {api_name} response to: {filepath}")
        return True
    except Exception as e:
        test_logger.error(f"Error saving {api_name} response to file: {e}")
        return False

# --- Helper function to test task session progress ---
def test_task_session_progress(base_url, task_id, workflow_id, test_logs_dir, screenshot_idx):
    """Test the get_task_session_progress endpoint."""
    try:
        url = f"{base_url}/task_progress/get_task_session_progress"
        payload = {
            "workflow_id": workflow_id,
            "task_id": task_id
        }
        
        test_logger.info(f"Testing task session progress API for task_id: {task_id}")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            response_data = response.json()
            test_logger.info(f"Task session progress retrieved successfully")
            test_logger.debug(f"Progress data: {json.dumps(response_data, indent=2)}")
            save_api_response(response_data, "task_session_progress", task_id, screenshot_idx, test_logs_dir)
            return response_data
        elif response.status_code == 404:
            test_logger.info(f"No task session progress found (expected for new tasks)")
            return None
        else:
            test_logger.error(f"Failed to get task session progress. Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        test_logger.error(f"Error testing task session progress: {e}")
        return None

# --- Helper function to test user total usage ---
def test_user_total_usage(base_url, user_id, test_logs_dir, screenshot_idx, task_id):
    """Test the get_user_total_usage endpoint."""
    try:
        url = f"{base_url}/user_usage/get_user_total_usage"
        payload = {
            "user_id": user_id
        }
        
        test_logger.info(f"Testing user total usage API for user_id: {user_id}")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            response_data = response.json()
            test_logger.info(f"User total usage retrieved successfully")
            
            # Log key metrics
            total_cost = response_data.get("total_cost_usd", 0)
            total_input_tokens = response_data.get("total_input_tokens", 0)
            total_output_tokens = response_data.get("total_output_tokens", 0)
            test_logger.info(f"User totals - Cost: ${total_cost:.4f}, Input tokens: {total_input_tokens}, Output tokens: {total_output_tokens}")
            
            save_api_response(response_data, "user_total_usage", task_id, screenshot_idx, test_logs_dir)
            return response_data
        else:
            test_logger.error(f"Failed to get user total usage. Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        test_logger.error(f"Error testing user total usage: {e}")
        return None

# --- Helper function to test user task cost ---
def test_user_task_cost(base_url, user_id, task_id, test_logs_dir, screenshot_idx):
    """Test the get_user_task_cost endpoint."""
    try:
        url = f"{base_url}/user_usage/get_user_task_cost"
        payload = {
            "user_id": user_id,
            "task_id": task_id
        }
        
        test_logger.info(f"Testing user task cost API for user_id: {user_id}, task_id: {task_id}")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            response_data = response.json()
            test_logger.info(f"User task cost retrieved successfully")
            
            # Log key metrics
            task_total_cost = response_data.get("total_cost_usd", 0)
            total_requests = response_data.get("total_requests", 0)
            test_logger.info(f"Task cost - Total: ${task_total_cost:.4f}, Requests: {total_requests}")
            
            save_api_response(response_data, "user_task_cost", task_id, screenshot_idx, test_logs_dir)
            return response_data
        else:
            test_logger.error(f"Failed to get user task cost. Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        test_logger.error(f"Error testing user task cost: {e}")
        return None

# --- Helper function to test available checkpoints ---
def test_list_available_checkpoints(base_url, workflow_id, test_logs_dir, screenshot_idx, task_id):
    """Test the list_available_checkpoints endpoint."""
    try:
        url = f"{base_url}/task_progress/list_available_checkpoints"
        payload = {
            "workflow_id": workflow_id
        }
        
        test_logger.info(f"Testing list available checkpoints API for workflow_id: {workflow_id}")
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            response_data = response.json()
            checkpoint_count = response_data.get("checkpoint_count", 0)
            test_logger.info(f"Found {checkpoint_count} available checkpoints")
            
            if checkpoint_count > 0:
                checkpoints = response_data.get("checkpoints", [])
                test_logger.info(f"Available checkpoints: {[cp.get('node_id') for cp in checkpoints]}")
            
            save_api_response(response_data, "list_checkpoints", task_id, screenshot_idx, test_logs_dir)
            return response_data
        else:
            test_logger.error(f"Failed to list checkpoints. Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        test_logger.error(f"Error testing list checkpoints: {e}")
        return None

# --- Main test function ---
def run_test(workflow_id, screenshots_dir, server_url, test_logs_dir, 
            query = "Start the workflow.",
            actor_model="oai-operator", 
            checkpoint_mode=False, 
            checkpoint_node_id=None, 
            test_progress_and_cost=True):
    endpoint_name = "/generate_action_from_checkpoint" if checkpoint_mode else "/generate_action"
    test_logger.info(f"Starting test for {endpoint_name} endpoint...")
    
    if checkpoint_mode:
        if not checkpoint_node_id:
            test_logger.error("Checkpoint mode enabled but no checkpoint_node_id provided!")
            return
        test_logger.info(f"Checkpoint mode: Starting from node_id = {checkpoint_node_id}")
    else:
        test_logger.info("Regular mode: Starting from beginning of workflow")
    
    # Extract base URL for additional API calls
    base_url = server_url.rsplit('/', 1)[0]  # Remove the endpoint part to get base URL
    test_logger.info(f"Base URL for additional API tests: {base_url}")
    
    if test_progress_and_cost:
        test_logger.info("Progress and cost tracking testing enabled")
    else:
        test_logger.info("Progress and cost tracking testing disabled")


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
    
    # user_id = f"test_user_{uuid_hex8}"
    # user_id = f"test_user_666"
    user_id = f"17fc7587-3c48-433b-96c4-fa9d7292cc87"
    # action_history = {}

    vm_id = "vm1234"
    
    # --- Process each screenshot sequentially ---
    screenshot_idx = 1
    request_count = 0

    # total_screenshots = len(os.listdir(screenshots_dir))
    total_screenshots = 25
    max_requests_per_screenshot = 5  # Prevent infinite loops
    
    while screenshot_idx < total_screenshots:
        screenshot_path = os.path.join(screenshots_dir, f"{screenshot_idx}.png")
        test_logger.info(f"Processing step {screenshot_idx}/{total_screenshots}: (Request #{request_count + 1})")
        
        # Load and encode the current screenshot
        screenshot_base64 = load_and_encode_screenshot(screenshot_path)
        if not screenshot_base64:
            test_logger.error(f"Failed to load screenshot {screenshot_idx}. Stopping test.")
            break
        
        # Prepare payload for this request
        payload = {
            "task_id": task_id,
            "user_id": user_id,
            "workflow_id": workflow_id,
            "uia_data": uia_data_payload,
            "screenshot": screenshot_base64,
            "query": query,
            "mode": "teach",
            "actor_model": actor_model,
            "scaleFactor": "1.0x",
            "vm_id": vm_id,
        }
        
        # Add node_id for checkpoint mode
        if checkpoint_mode and checkpoint_node_id:
            payload["node_id"] = checkpoint_node_id
            test_logger.info(f"Added node_id to payload: {checkpoint_node_id}")
        
        # Send request to server
        response = requests.post(server_url, json=payload, timeout=60)
        request_count += 1
        
        test_logger.info(f"Received response for step {screenshot_idx}. Status Code: {response.status_code}")
        
        response_data = response.json()
        
        status = response_data.get("status", "unknown")
        if status == "success":
            milestone_md = response_data.get("milestone_md", "")

            print("\n\n\n\n\n")
            print("------------------------------------------------------------------------------------------------")
            print(f"Step {screenshot_idx} completed successfully.")
            print("------------------------------------------------------------------------------------------------")
            print(f"Milestone Markdown:\n{milestone_md}")
            print("------------------------------------------------------------------------------------------------")
            print(f"response_data:\n{json.dumps(response_data, indent=4, ensure_ascii=False)}")
            print("------------------------------------------------------------------------------------------------")
            print("\n\n\n\n\n")
        
        else:
            print("\n\n\n\n\n")
            print("------------------------------------------------------------------------------------------------")
            print(f"Step {screenshot_idx} completed with error.")
            print("------------------------------------------------------------------------------------------------")
            print(f"response_data:\n{json.dumps(response_data, indent=4, ensure_ascii=False)}")
            print("------------------------------------------------------------------------------------------------")
            print("\n\n\n\n\n")
            

        # Save response to file with timestamp
        save_response_with_timestamp(response_data, task_id, screenshot_idx, test_logs_dir, checkpoint_mode, checkpoint_node_id)
        
        # Test additional APIs if enabled
        if test_progress_and_cost:
            test_logger.info(f"\n=== Testing Additional APIs for Screenshot {screenshot_idx} ===")
            
            # Test task session progress
            test_task_session_progress(base_url, task_id, workflow_id, test_logs_dir, screenshot_idx)
            
            # Test user total usage
            test_user_total_usage(base_url, user_id, test_logs_dir, screenshot_idx, task_id)
            
            # Test user task cost
            test_user_task_cost(base_url, user_id, task_id, test_logs_dir, screenshot_idx)
            
            # Test list available checkpoints (every few requests to avoid spam)
            if screenshot_idx % 2 == 1:  # Test every 3rd screenshot
                test_list_available_checkpoints(base_url, workflow_id, test_logs_dir, screenshot_idx, task_id)
            
            test_logger.info(f"=== Additional API Testing Complete for Screenshot {screenshot_idx} ===\n")
        
        # Check result_type to decide whether to advance to next screenshot
        node_type = response_data.get("node_type", "")
        completed_flag = response_data.get("complete_flag", False)
        
        if completed_flag:
            test_logger.info(f"Received completed_flag response. Ending test.")
            break
        
        test_logger.info(f"Received response (node_type: {node_type}). Moving to next screenshot.")
        
        # Move to next screenshot
        screenshot_idx += 1
        request_count = 0  # Reset request count for new screenshot
        
    # Print final test summary
    print()
    print()
    print(f"\n{'='*60}")
    print(f"TEST SUMMARY")
    print(f"{'='*60}")
    print(f"Endpoint tested: {endpoint_name}")
    print(f"Task ID: {task_id}")
    print(f"User ID: {user_id}")
    print(f"Workflow ID: {workflow_id}")
    print(f"Screenshots processed: {screenshot_idx - 1}")
    print(f"Total requests sent: {request_count}")
    print(f"Progress/Cost APIs tested: {test_progress_and_cost}")
    if checkpoint_mode:
        print(f"Checkpoint node ID: {checkpoint_node_id}")
    print(f"Test logs saved to: {test_logs_dir}")
    print(f"{'='*60}")
    print(f"Sequential testing for {endpoint_name} endpoint finished.")



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run offline test for AI.Run. Supports both regular /generate_action and checkpoint /generate_action_from_checkpoint endpoints.")
    
    # parser.add_argument('--query', type=str, default="Start the workflow testing. This is a mock test that you are going to follow the workflow to complete all the goals. The input screenshot is mocked screenshot. You can pretend you can see the correct screenshot, which is following the correct the execution of the workflow.", help='Query to send to the action endpoint.')

    # parser.add_argument('--query', type=str, default="Start the workflow testing. Write a Chinese rap script on Alibaba.")
    # parser.add_argument('--workflow_id', default="_airun_test/llm_node", help='Path to the graph directory.')

    parser.add_argument('--query', type=str, default="Start the workflow testing. Force human intervention is needed to involve in this testing.")
    parser.add_argument('--workflow_id', default="_airun_test/human_in_the_loop", help='Path to the graph directory.')


    # parser.add_argument('--workflow_id', default="_airun_test/gui_mcp_loop", help='Path to the graph directory.')
    # parser.add_argument('--workflow_id', default="_airun_test/mcp_example", help='Path to the graph directory.')
    # parser.add_argument('--workflow_id', default="_airun_test/graph_logic_test", help='Path to the graph directory.')


    parser.add_argument('--screenshots_dir', default="/home/ubuntu/workspace/gxw/AI_Run/.cache/test/infinite_screenshots", help='Path to the screenshots directory.')
    
    parser.add_argument('--port', type=int, default=5000, help='Server port for the action endpoint.')
    parser.add_argument('--test_logs_dir', default="/home/ubuntu/workspace/gxw/AI_Run/logs/test_logs", help='Directory to save test logs.')
    
    # Checkpoint-related arguments
    parser.add_argument('--checkpoint', action='store_true', default=False, help='Enable checkpoint mode to test /generate_action_from_checkpoint endpoint.')
    parser.add_argument('--node_id', type=str, help='Node ID to start from in checkpoint mode (e.g., "1754500965251").')
    
    
    parser.add_argument('--actor_model', type=str, default="oai-operator", help='Actor model to use for the action endpoint.')
    
    parser.add_argument('--test-progress-cost', action='store_true', default=False, help='Enable testing of progress tracking and cost monitoring APIs.')
    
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
        workflow_id=args.workflow_id, 
        screenshots_dir=args.screenshots_dir, 
        server_url=server_url, 
        test_logs_dir=args.test_logs_dir,
        query=args.query,
        checkpoint_mode=args.checkpoint,
        checkpoint_node_id=args.node_id,
        actor_model=args.actor_model,
        test_progress_and_cost=args.test_progress_cost
    ) 
    test_end_time = time.time()
    print(f"Test finished in {test_end_time - test_start_time} seconds.")