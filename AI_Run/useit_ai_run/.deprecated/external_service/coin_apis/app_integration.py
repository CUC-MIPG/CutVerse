from typing import Dict, List, Tuple, Optional, Any
from useit_ai_run.utils import LoggerUtils

from useit_ai_run.external_service.coin_apis.coin_apis import (
    spend_coins
)

app_logger = LoggerUtils(component_name="coins")

# --- coins SYSTEM INTEGRATION ---
def handle_app_coins_spending(user_id: str, task_id: str, step_cost_usd: float, log_folder: str) -> Dict[str, Any]:
    """
    Handle coins system spending for task execution costs.
    
    Args:
        user_id: User identifier
        task_id: Task identifier  
        step_cost_usd: USD cost for this step
        log_folder: Log folder for recording results
        
    Returns:
        Dict containing spend result information
    """
    spend_result = {
        "coins_spend_attempted": False,
        "coins_spend_success": False,
        "coins_spend_error": None,
        "coins_spent": 0,
        "usd_amount": step_cost_usd
    }
    
    # Only attempt spending if there's a cost > 0
    if step_cost_usd <= 0:
        app_logger.logger.info(f"No coins spending needed for task {task_id}: cost is {step_cost_usd}")
        return spend_result
    
    try:
        app_logger.logger.info(f"Attempting coins spend for task {task_id}: ${step_cost_usd}")
        spend_result["coins_spend_attempted"] = True
        
        # Call the coins spending API
        coins_spent, success = spend_coins(
            user_id=user_id,
            agent_id=task_id,
            usd_amount=step_cost_usd
        )
        
        spend_result["coins_spend_success"] = success
        spend_result["coins_spent"] = coins_spent
        
        if success:
            app_logger.logger.info(f"coins spend successful for task {task_id}: {coins_spent} coins spent (${step_cost_usd})")
        else:
            error_msg = f"coins spend failed for task {task_id}: ${step_cost_usd}"
            app_logger.logger.error(error_msg)
            spend_result["coins_spend_error"] = "API returned failure"
            
    except Exception as e:
        error_msg = f"Exception during coins spend for task {task_id}: {str(e)}"
        app_logger.logger.error(error_msg)
        spend_result["coins_spend_error"] = str(e)
    
    # Log the spend result
    app_logger.log_json(spend_result, "app_coins_spend.json", log_folder)
    
    return spend_result
