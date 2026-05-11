"""
GPT53CodexBenchmarkPlanner

Adapts GPT53CodexAgent to the BenchmarkPlanner / UnifiedAutonomousPlanner interface.
Follows the same structure as Qwen3VLBenchmarkPlanner.

Image handling
--------------
- All screenshots are resized to exactly 1920×1080 before sending to the model.
- No smart-resize; the model always receives 1920×1080 images.

Coordinate system
-----------------
- The model outputs [x, y] in absolute pixel coordinates within the 1920×1080 image.
- screen_x = int(x * screen_w / 1920)
- screen_y = int(y * screen_h / 1080)
- Output CoordinateSystem is always SCREEN_PIXEL.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import struct
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

# ── Model image dimensions (fixed, no smart-resize) ───────────────────────────
_MODEL_IMG_W = 1920
_MODEL_IMG_H = 1080


def _resize_to_model_size(img_bytes: bytes) -> bytes:
    """
    Resize image bytes to 1920×1080 (GPT-5.3-Codex requirement).
    Returns resized PNG bytes, or the original bytes on failure.
    """
    try:
        import io as _io
        from PIL import Image as _PIL_Image
        with _PIL_Image.open(_io.BytesIO(img_bytes)) as _img:
            w, h = _img.size
            if w == _MODEL_IMG_W and h == _MODEL_IMG_H:
                return img_bytes
            _resized = _img.resize((_MODEL_IMG_W, _MODEL_IMG_H), _PIL_Image.LANCZOS)
            _buf = _io.BytesIO()
            _resized.convert("RGB").save(_buf, format="PNG")
            return _buf.getvalue()
    except Exception as exc:
        _logger.warning(f"[GPT53CodexBenchmarkPlanner] Failed to resize image: {exc}")
        return img_bytes


from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    ReasoningDeltaEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    get_screen_resolution,
)
from .gpt_53_codex_agent import GPT53CodexAgent, process_image

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="GPT53CodexBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("GPT53CodexBenchmarkPlanner")

try:
    from useit_ai_run.utils.s3_uploader import get_s3_uploader
    from useit_ai_run.utils.s3_downloader import get_s3_downloader, _get_s3_client as _get_raw_s3_client
    _S3_AVAILABLE = True
except Exception:
    _S3_AVAILABLE = False


# ── Action type mapping ────────────────────────────────────────────────────────

_ACTION_TYPE_MAP: Dict[str, str] = {
    "left_click":       "click",
    "right_click":      "right_click",
    "middle_click":     "middle_click",
    "double_click":     "double_click",
    "triple_click":     "triple_click",
    "mouse_move":       "move",
    "left_click_drag":  "drag",
    "scroll":           "scroll",
    "hscroll":          "scroll",
    "type":             "type",
    "key":              "hotkey",
    "wait":             "wait",
    "terminate":        "stop",
    "answer":           "stop",
}


def _coord_to_screen_px(
    x: float,
    y: float,
    screen_w: int,
    screen_h: int,
) -> Tuple[int, int]:
    """Convert model-space coordinate (absolute, 1920×1080) to screen pixel coordinate."""
    sx = int(x * screen_w / _MODEL_IMG_W) if _MODEL_IMG_W else int(x)
    sy = int(y * screen_h / _MODEL_IMG_H) if _MODEL_IMG_H else int(y)
    return sx, sy


def _extract_tool_call_json(response: str) -> Optional[Dict[str, Any]]:
    """Extract the first <tool_call>...</tool_call> block and parse as JSON."""
    m = re.search(r"<tool_call>(.*?)</tool_call>", response, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1).strip())
        except json.JSONDecodeError:
            pass

    # Fallback: bare JSON line containing "computer_use"
    for line in response.split("\n"):
        line = line.strip()
        if line.startswith("{") and "computer_use" in line:
            try:
                obj = json.loads(line)
                if "name" in obj and "arguments" in obj:
                    return obj
            except json.JSONDecodeError:
                pass

    return None


def _extract_thought(response: Optional[str]) -> str:
    """Extract <think>...</think> block or content before Action:/<tool_call> as thought."""
    if not response:
        return ""
    m = re.search(r"<think>(.*?)</think>", response, re.DOTALL)
    if m:
        return m.group(1).strip()
    for marker in ("Action:", "<tool_call>"):
        idx = response.find(marker)
        if idx > 0:
            return response[:idx].strip()
    return ""


def _build_device_action(
    args: Dict[str, Any],
    screen_w: int,
    screen_h: int,
) -> Dict[str, Any]:
    """Convert tool_call arguments into a DeviceAction-compatible dict."""
    action = args.get("action", "")
    mapped = _ACTION_TYPE_MAP.get(action, action)
    result: Dict[str, Any] = {"action_type": mapped}

    # Coordinates: model outputs absolute pixel in 1920×1080 space
    coord = args.get("coordinate")
    if coord and len(coord) >= 2:
        sx, sy = _coord_to_screen_px(coord[0], coord[1], screen_w, screen_h)
        result["x"] = sx
        result["y"] = sy

    # Scroll
    if action == "scroll":
        pixels = args.get("pixels", 0)
        result["scroll_y"] = int(-pixels) if pixels else -5
    elif action == "hscroll":
        pixels = args.get("pixels", 0)
        result["scroll_x"] = int(pixels) if pixels else 5

    # Text / key
    if action == "type":
        result["text"] = args.get("text", "")
    if action == "key":
        keys = args.get("keys", [])
        if isinstance(keys, list):
            result["keys"] = keys
        else:
            result["keys"] = [str(keys)]

    # Wait duration
    if action == "wait":
        t = args.get("time", 3)
        result["duration_ms"] = int(float(t) * 1000)

    return result


# ── Main adapter class ────────────────────────────────────────────────────────

class GPT53CodexBenchmarkPlanner:
    """
    Wraps GPT53CodexAgent so it exposes the same plan() / plan_streaming() interface
    as BenchmarkPlanner / UnifiedAutonomousPlanner.
    Follows the same structure as Qwen3VLBenchmarkPlanner.
    """

    def __init__(
        self,
        agent: GPT53CodexAgent,
        os_name: str = "Windows",
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
        project_id: Optional[str] = None,
        chat_id: Optional[str] = None,
        workflow_run_id: Optional[str] = None,
    ):
        self.agent = agent
        self.os_name = os_name
        self.node_id = node_id
        self._local_benchmark_dir = local_benchmark_dir
        self._project_id = project_id
        self._chat_id = chat_id
        self._workflow_run_id = workflow_run_id

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def reset(self) -> None:
        self.agent.reset()

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── Local history persistence ─────────────────────────────────────────────

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        def _reset_agent():
            self.agent.thoughts = []
            self.agent.actions = []
            self.agent.observations = []
            self.agent.responses = []
            self.agent.screenshots = []

        json_path = os.path.join(self._local_benchmark_dir, "gpt53codex_history.json")
        if not os.path.exists(json_path):
            _logger.info("[GPT53CodexBenchmarkPlanner] No local history found, starting fresh.")
            _reset_agent()
            return 0

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[GPT53CodexBenchmarkPlanner] Failed to read history JSON: {exc}")
            _reset_agent()
            return 0

        self.agent.thoughts = history.get("thoughts", [])
        self.agent.actions = history.get("actions", [])
        self.agent.observations = history.get("observations", [])
        self.agent.responses = history.get("responses", [])

        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = sorted(
                f for f in os.listdir(images_dir) if f.lower().endswith(".png")
            )
        else:
            image_files = []
        step_count = len(image_files)

        loaded_screenshots: List[str] = []
        for fname in image_files[-self.agent.history_n:]:
            fpath = os.path.join(images_dir, fname)
            try:
                with open(fpath, "rb") as f:
                    img_bytes = f.read()
                processed_b64 = process_image(img_bytes)
                loaded_screenshots.append(processed_b64)
            except Exception as exc:
                _logger.warning(
                    f"[GPT53CodexBenchmarkPlanner] Could not process history image {fname}: {exc}"
                )

        self.agent.screenshots = loaded_screenshots
        _logger.info(
            f"[GPT53CodexBenchmarkPlanner] Loaded local history: step_count={step_count}, "
            f"responses={len(self.agent.responses)}, screenshots={len(loaded_screenshots)}"
        )
        return step_count

    def _save_history_local(self, screenshot_bytes: bytes, step_count: int) -> None:
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        image_dst = os.path.join(images_dir, f"image_{new_step:03d}.png")
        with open(image_dst, "wb") as _f:
            _f.write(screenshot_bytes)

        all_image_keys = [
            os.path.join(images_dir, f"image_{i:03d}.png")
            for i in range(1, new_step + 1)
        ]

        observations_for_json = [
            {"screenshot": None}
            for _ in self.agent.observations
        ]

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "thoughts": self.agent.thoughts,
            "actions": self.agent.actions,
            "observations": observations_for_json,
            "responses": self.agent.responses,
            "history_image_keys": all_image_keys,
        }

        json_path = os.path.join(self._local_benchmark_dir, "gpt53codex_history.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

        _logger.info(
            f"[GPT53CodexBenchmarkPlanner] Saved local history: step_count={new_step}, "
            f"responses={len(self.agent.responses)}, image_keys={len(all_image_keys)}"
        )

    # ── S3 history persistence ────────────────────────────────────────────────

    @property
    def _s3_enabled(self) -> bool:
        return bool(
            _S3_AVAILABLE
            and self._project_id
            and self._chat_id
            and self._workflow_run_id
        )

    def _s3_key_prefix(self) -> str:
        return (
            f"projects/{self._project_id}"
            f"/.cua/{self._chat_id}/{self._workflow_run_id}/benchmark"
        )

    async def _download_s3_file(self, s3_key: str, force: bool = False) -> Optional[str]:
        downloader = get_s3_downloader()
        local_path = os.path.join(downloader.local_cache_dir, s3_key)
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(
            None, downloader._download_file_sync, s3_key, local_path, force,
        )
        return local_path if success else None

    async def _list_s3_image_keys(self) -> List[str]:
        downloader = get_s3_downloader()
        prefix = f"{self._s3_key_prefix()}/images/"

        def _list_sync() -> List[str]:
            client = _get_raw_s3_client()
            if client is None:
                return []
            keys: List[str] = []
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=downloader.bucket_name, Prefix=prefix):
                for obj in page.get("Contents", []):
                    keys.append(obj["Key"])
            return sorted(keys)

        loop = asyncio.get_event_loop()
        try:
            return await loop.run_in_executor(None, _list_sync)
        except Exception as exc:
            _logger.warning(f"[GPT53CodexBenchmarkPlanner] Failed to list S3 images: {exc}")
            return []

    async def _load_history_from_s3(self) -> int:
        def _reset_agent():
            self.agent.thoughts = []
            self.agent.actions = []
            self.agent.observations = []
            self.agent.responses = []
            self.agent.screenshots = []

        json_s3_key = f"{self._s3_key_prefix()}/gpt53codex_history.json"
        local_json = await self._download_s3_file(json_s3_key, force=True)

        if local_json is None or not os.path.exists(local_json):
            _logger.info("[GPT53CodexBenchmarkPlanner] No S3 history found, starting fresh.")
            _reset_agent()
            return 0

        try:
            with open(local_json, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[GPT53CodexBenchmarkPlanner] Failed to read history JSON: {exc}")
            _reset_agent()
            return 0

        self.agent.thoughts = history.get("thoughts", [])
        self.agent.actions = history.get("actions", [])
        self.agent.observations = history.get("observations", [])
        self.agent.responses = history.get("responses", [])

        image_keys = await self._list_s3_image_keys()
        step_count = len(image_keys)

        loaded_screenshots: List[str] = []
        for key in image_keys[-self.agent.history_n:]:
            local_img = await self._download_s3_file(key, force=False)
            if local_img and os.path.exists(local_img):
                with open(local_img, "rb") as f:
                    img_bytes = f.read()
                try:
                    processed_b64 = process_image(img_bytes)
                    loaded_screenshots.append(processed_b64)
                except Exception as exc:
                    _logger.warning(
                        f"[GPT53CodexBenchmarkPlanner] Could not process image {key}: {exc}"
                    )
            else:
                _logger.warning(
                    f"[GPT53CodexBenchmarkPlanner] Could not download history image: {key}"
                )

        self.agent.screenshots = loaded_screenshots
        _logger.info(
            f"[GPT53CodexBenchmarkPlanner] Loaded S3 history: step_count={step_count}, "
            f"responses={len(self.agent.responses)}, screenshots={len(loaded_screenshots)}"
        )
        return step_count

    async def _save_history_to_s3(self, screenshot_path: str, step_count: int) -> None:
        uploader = get_s3_uploader()
        new_step = step_count + 1
        key_prefix = self._s3_key_prefix()

        image_s3_key = f"{key_prefix}/images/image_{new_step:03d}.png"
        await uploader.upload_file_async(local_path=screenshot_path, s3_key=image_s3_key)

        all_image_keys = [
            f"{key_prefix}/images/image_{i:03d}.png"
            for i in range(1, new_step + 1)
        ]

        observations_for_json = [
            {"screenshot": None}
            for _ in self.agent.observations
        ]

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "thoughts": self.agent.thoughts,
            "actions": self.agent.actions,
            "observations": observations_for_json,
            "responses": self.agent.responses,
            "history_image_keys": all_image_keys,
        }

        json_s3_key = f"{key_prefix}/gpt53codex_history.json"
        await uploader.upload_json_async(data=history_dict, s3_key=json_s3_key)

        _logger.info(
            f"[GPT53CodexBenchmarkPlanner] Saved S3 history: step_count={new_step}, "
            f"responses={len(self.agent.responses)}"
        )

    # ── Core plan() ──────────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        if not os.path.exists(screenshot_path):
            raise ValueError(f"[GPT53CodexBenchmarkPlanner] Screenshot not found: {screenshot_path}")

        # LOAD — restore agent history
        if self._local_enabled:
            loop = asyncio.get_event_loop()
            step_count = await loop.run_in_executor(None, self._load_history_local)
        elif self._s3_enabled:
            step_count = await self._load_history_from_s3()
        else:
            step_count = 0

        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        # ── Normalise to PNG, read dimensions, resize to 1920×1080 ────────────
        _PNG_SIG = b'\x89PNG\r\n\x1a\n'
        img_w, img_h = _MODEL_IMG_W, _MODEL_IMG_H  # safe default
        try:
            import io as _io
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
                img_w, img_h = _img.size
                if screenshot_bytes[:8] != _PNG_SIG:
                    _buf = _io.BytesIO()
                    _img.convert("RGB").save(_buf, format="PNG")
                    screenshot_bytes = _buf.getvalue()
            if img_w != _MODEL_IMG_W or img_h != _MODEL_IMG_H:
                screenshot_bytes = _resize_to_model_size(screenshot_bytes)
                _logger.info(
                    f"[Benchmark] Screenshot resized from {img_w}x{img_h} to "
                    f"{_MODEL_IMG_W}x{_MODEL_IMG_H}"
                )
                img_w, img_h = _MODEL_IMG_W, _MODEL_IMG_H
        except ImportError:
            if screenshot_bytes[:8] == _PNG_SIG:
                try:
                    img_w = struct.unpack(">I", screenshot_bytes[16:20])[0]
                    img_h = struct.unpack(">I", screenshot_bytes[20:24])[0]
                except Exception:
                    pass
        except Exception as exc:
            _logger.warning(f"[Benchmark] Failed to process image: {exc}")

        instruction = self._build_instruction(
            task_description, milestone_objective, knowledge_context
        )
        obs = {"screenshot": screenshot_bytes}

        _logger.info(
            f"[GPT53CodexBenchmarkPlanner] predict() — instruction[:80]: {instruction[:80]!r}, "
            f"model_img={_MODEL_IMG_W}x{_MODEL_IMG_H}"
        )

        loop = asyncio.get_event_loop()
        response, pyautogui_code = await loop.run_in_executor(
            None, self.agent.predict, instruction, obs
        )

        # SAVE — persist updated history after each step
        if self._local_enabled:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, self._save_history_local, screenshot_bytes, step_count
                )
            except Exception as exc:
                _logger.warning(f"[GPT53CodexBenchmarkPlanner] Local history save failed: {exc}")
        elif self._s3_enabled:
            try:
                await self._save_history_to_s3(screenshot_path, step_count)
            except Exception as exc:
                _logger.warning(f"[GPT53CodexBenchmarkPlanner] S3 save failed: {exc}")

        return self._to_unified_output(response, pyautogui_code)

    # ── Streaming ─────────────────────────────────────────────────────────────

    async def plan_streaming(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        yield {"type": "status", "content": "GPT-5.3-Codex planning...", "mode": "gpt53codex"}

        output = await self.plan(
            screenshot_path=screenshot_path,
            task_description=task_description,
            milestone_objective=milestone_objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
            knowledge_context=knowledge_context,
            log_dir=log_dir,
            attached_files_content=attached_files_content,
        )

        if output.reasoning:
            yield ReasoningDeltaEvent(content=output.reasoning, source="planner").to_dict()

        yield PlanCompleteEvent(planner_output=output.to_planner_output()).to_dict()
        yield UnifiedCompleteEvent(unified_output=output, token_usage={}).to_dict()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_instruction(
        self,
        task_description: str,
        milestone_objective: str,
        knowledge_context: str,
    ) -> str:
        parts: List[str] = []
        if task_description:
            parts.append(f"Task: {task_description}")
        if milestone_objective:
            parts.append(f"Current Objective: {milestone_objective}")
        if knowledge_context:
            parts.append(f"Knowledge: {knowledge_context}")
        return "\n".join(parts) if parts else "Complete the task."

    def _to_unified_output(
        self,
        response: Optional[str],
        pyautogui_code: List[str],
    ) -> UnifiedPlannerOutput:
        """
        Convert GPT53CodexAgent.predict() return values to UnifiedPlannerOutput.
        Mirrors Qwen3VLBenchmarkPlanner._to_unified_output() structure.
        Coordinates are in 1920×1080 model space; converted to screen pixels here.
        """
        thought = _extract_thought(response)
        screen_w, screen_h = get_screen_resolution()

        # Terminal: DONE
        if pyautogui_code and "DONE" in pyautogui_code:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (response or ""),
                next_action_description="Task completed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # Terminal: WAIT
        if pyautogui_code and "WAIT" in pyautogui_code:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (response or ""),
                next_action_description="Waiting",
                is_milestone_completed=False,
                actions=[{"action_type": "wait", "duration_ms": 3000}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # No actions — check raw response for terminate
        if not pyautogui_code:
            try:
                _raw_tc = _extract_tool_call_json(response or "")
                if (
                    _raw_tc
                    and _raw_tc.get("name") == "computer_use"
                    and _raw_tc.get("arguments", {}).get("action") == "terminate"
                ):
                    _logger.info(
                        "[GPT53CodexBenchmarkPlanner] no pyautogui_code but raw response "
                        "has terminate → milestone complete"
                    )
                    return UnifiedPlannerOutput(
                        observation="",
                        reasoning=thought or (response or ""),
                        next_action_description="Task completed",
                        is_milestone_completed=True,
                        actions=[{"action_type": "stop"}],
                        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
                    )
            except Exception:
                pass
            _logger.warning("[GPT53CodexBenchmarkPlanner] agent returned no actions")
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (response or ""),
                next_action_description="No action",
                is_milestone_completed=False,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # Normal action: re-parse raw response for screen-pixel coordinate conversion
        device_action_dicts: List[Dict[str, Any]] = []
        try:
            tool_call = _extract_tool_call_json(response or "")
            if tool_call and tool_call.get("name") == "computer_use":
                args = tool_call.get("arguments", {})
                action = args.get("action", "")
                if action == "terminate":
                    return UnifiedPlannerOutput(
                        observation="",
                        reasoning=thought or (response or ""),
                        next_action_description="Task completed",
                        is_milestone_completed=True,
                        actions=[{"action_type": "stop"}],
                        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
                    )
                if action == "answer":
                    answer_text = args.get("text", "")
                    return UnifiedPlannerOutput(
                        observation="",
                        reasoning=thought or (response or ""),
                        next_action_description=f"Answer: {answer_text}",
                        is_milestone_completed=True,
                        actions=[{"action_type": "stop"}],
                        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
                    )

                da = _build_device_action(args, screen_w, screen_h)
                device_action_dicts.append(da)
        except Exception as exc:
            _logger.warning(f"[GPT53CodexBenchmarkPlanner] Failed to parse response: {exc}")

        if not device_action_dicts:
            device_action_dicts = [{"action_type": "stop"}]

        action_desc = pyautogui_code[0].splitlines()[0][:120] if pyautogui_code else ""
        _is_stop = any(d.get("action_type") == "stop" for d in device_action_dicts)

        return UnifiedPlannerOutput(
            observation="",
            reasoning=thought or (response or ""),
            next_action_description=action_desc if not _is_stop else "Task completed",
            is_milestone_completed=_is_stop,
            actions=device_action_dicts,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )
