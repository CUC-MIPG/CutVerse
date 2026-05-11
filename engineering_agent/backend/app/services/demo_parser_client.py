import os
import requests
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

class DemoParserClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def analyze(
        self, 
        app_id: str, 
        video_url: str, 
        task_description: str,
        efs_domain: str = "test_space",
        prompt_software_name: str = "default",
        debug: bool = False
    ) -> Dict[str, Any]:
        """
        Start analysis on the remote Demo Parser service.
        
        Args:
            app_id: Unique identifier for the analysis task (usually workflow ID)
            video_url: URL to the video file (can be S3 presigned URL or CloudFront URL)
            task_description: Description of the task being demonstrated
            efs_domain: EFS domain for output storage
            prompt_software_name: Software name for prompt selection
            debug: Enable debug mode
            
        Returns:
            Response containing status, task_id, and efs_output_dir
        """
        url = f"{self.base_url}/analyze"
        payload = {
            "app_id": app_id,
            "video_url": video_url,
            "task_description": task_description,
            "efs_domain": efs_domain,
            "prompt_software_name": prompt_software_name,
            "debug": debug
        }
        
        try:
            resp = requests.post(url, json=payload, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to call Demo Parser /analyze: {e}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response: {e.response.text}")
            raise

    def get_progress(self, app_id: str) -> Dict[str, Any]:
        """
        Get analysis progress from the remote Demo Parser service.
        
        Args:
            app_id: Task identifier
            
        Returns:
            Progress info: current_stepId, total_action_num, running status, etc.
        """
        url = f"{self.base_url}/progress"
        payload = {"app_id": app_id}
        
        try:
            resp = requests.post(url, json=payload, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to call Demo Parser /get_progress: {e}")
            raise

    def get_trace(
        self, 
        app_id: str, 
        domain: str = "test_space",
        output_format: str = "reactflow",
        video_url_external: Optional[str] = None,
        cover_img_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get the final trace result from the remote Demo Parser service.
        
        Args:
            app_id: Task identifier
            domain: EFS domain
            output_format: "raw" for original trajectory, "reactflow" for ReactFlow Graph format
            video_url_external: External video URL (e.g., CloudFront URL) for trace_info
            cover_img_url: Cover image URL for trace_info
            
        Returns:
            When output_format="reactflow":
                { status, graph: { nodes, edges, viewport }, trace_data }
            When output_format="raw":
                { status, trace_data }
        """
        url = f"{self.base_url}/trace"
        payload = {
            "app_id": app_id,
            "domain": domain,
            "output_format": output_format,
            "video_url_external": video_url_external,
            "cover_img_url": cover_img_url
        }
        
        try:
            resp = requests.post(url, json=payload, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to call Demo Parser /get_trace: {e}")
            raise



