"""
UITarsBenchmarkPlanner

Adapts UITarsAgent to the BenchmarkPlanner / UnifiedAutonomousPlanner interface so it
can be used as a drop-in replacement inside the benchmark pipeline.

Pre-processing
--------------
- Reads the screenshot file → raw bytes (UITarsAgent expects bytes or base64).
- Builds a single instruction string from task_description + milestone_objective
  (UITars manages its own multi-turn history internally).

Post-processing
---------------
- Re-uses parse_action_to_structure_output() from uitars15.py to obtain structured,
  relative-coordinate (0–1) action data.
- Scales relative coords to actual screen pixels via get_screen_resolution().
- Maps UITars action-type names to our ActionType names.
- Wraps everything in UnifiedPlannerOutput.

Coordinate note
---------------
UITars / Doubao (Seed1.5-VL) outputs coordinates in 0–1000 normalised space via
<point>x y</point> tokens.  parse_action_to_structure_output with factor=1000 divides
by 1000, yielding relative 0–1 values.

parse_action_to_structure_output receives the *actual screenshot image dimensions*
(width × height of the PNG file sent to the model, which may be smaller than screen
resolution due to compression).  For UITars model_type the image dimensions do not
affect coordinate parsing (coordinates are already 0-1000 normalised), but they are
passed for correctness and future qwen25vl compatibility.

Final output coordinates are scaled to screen pixels:
  x_px = rel_x × screen_w,  y_px = rel_y × screen_h
where (screen_w, screen_h) = get_screen_resolution() (set by handler_v2 from uia_data).
Output CoordinateSystem is SCREEN_PIXEL.
"""

import asyncio
import base64
import json
import os
import re
import struct
from typing import Any, AsyncGenerator, Dict, List, Optional

from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    ReasoningDeltaEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    get_screen_resolution,
)
from .uitars15 import (
    ENV_FAIL_WORD,
    FINISH_WORD,
    WAIT_WORD,
    UITarsAgent,
    parse_action_to_structure_output,
)

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="UITarsBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("UITarsBenchmarkPlanner")


# ── Key alias normalisation (UITars → local engine SPECIAL_KEYS) ─────────────
# local engine keyboard.py recognises: win/windows/cmd, ctrl/control, alt,
# shift, enter/return, esc/escape, tab, space, backspace, delete/del,
# home, end, pageup, pagedown, up, down, left, right, f1-f12, capslock,
# numlock, printscreen, insert.
# UITars (Qwen2.5-VL) may emit "meta"/"super" for the Windows/Cmd key.
_KEY_ALIAS_MAP: Dict[str, str] = {
    "meta":    "win",
    "super":   "win",
    "command": "win",
    "return":  "enter",
    "del":     "delete",
    "esc":     "escape",
    "ctrl_l":  "ctrl",
    "ctrl_r":  "ctrl",
    "alt_l":   "alt",
    "alt_r":   "alt",
    "shift_l": "shift",
    "shift_r": "shift",
}


def _normalize_key(k: str) -> str:
    """Normalise a single key name to what local engine keyboard.py expects."""
    return _KEY_ALIAS_MAP.get(k.lower(), k.lower())


# ── UITars → our action type name mapping ────────────────────────────────────

_UITARS_TYPE_MAP: Dict[str, str] = {
    "click":        "click",
    "left_single":  "click",
    "left_double":  "double_click",
    "right_single": "right_click",
    "hover":        "move",
    "drag":         "drag",
    "select":       "drag",
    "scroll":       "scroll",
    "type":         "type",
    "hotkey":       "hotkey",
    "press":        "key",
    "keydown":      "key_down",
    "release":      "key_up",
    "keyup":        "key_up",
    "finished":     "stop",
    "wait":         "wait",
    ENV_FAIL_WORD:  "stop",
    "call_user":    "stop",
}


def _box_to_screen_px(
    box_str: str, screen_w: int, screen_h: int
) -> Optional[Dict[str, int]]:
    """
    Parse a start_box / end_box string like '[0.5, 0.3, 0.5, 0.3]' (relative 0–1
    coordinates produced by parse_action_to_structure_output) and return the centre
    point as screen pixel coordinates {"x": int, "y": int}.
    """
    try:
        vals = eval(box_str)  # already a safe list of floats produced internally
        if len(vals) == 4:
            x1, y1, x2, y2 = vals
        elif len(vals) == 2:
            x1, y1 = vals
            x2, y2 = x1, y1
        else:
            return None
        return {
            "x": int(((x1 + x2) / 2) * screen_w),
            "y": int(((y1 + y2) / 2) * screen_h),
        }
    except Exception:
        return None


def _convert_parsed_action(
    action_instance: Dict[str, Any],
    screen_w: int,
    screen_h: int,
) -> Optional[Dict[str, Any]]:
    """
    Convert one entry from parse_action_to_structure_output into a DeviceAction-
    compatible dict with SCREEN_PIXEL coordinates.
    """
    action_type: str = action_instance.get("action_type", "")
    action_inputs: Dict[str, Any] = action_instance.get("action_inputs", {})

    mapped = _UITARS_TYPE_MAP.get(action_type, action_type)
    result: Dict[str, Any] = {"action_type": mapped}

    # ── Coordinates ──────────────────────────────────────────────────────────
    start_box = action_inputs.get("start_box")
    if start_box:
        pt = _box_to_screen_px(str(start_box), screen_w, screen_h)
        if pt:
            result.update(pt)

    end_box = action_inputs.get("end_box")
    if end_box and mapped == "drag":
        pt = _box_to_screen_px(str(end_box), screen_w, screen_h)
        if pt:
            result["end_x"] = pt["x"]
            result["end_y"] = pt["y"]

    # ── Scroll direction ──────────────────────────────────────────────────────
    if mapped == "scroll":
        direction = str(action_inputs.get("direction", "")).lower()
        if "up" in direction:
            result["scroll_y"] = -5
        elif "down" in direction:
            result["scroll_y"] = 5
        elif "left" in direction:
            result["scroll_x"] = -5
        elif "right" in direction:
            result["scroll_x"] = 5

    # ── Text / key fields ────────────────────────────────────────────────────
    if action_type == "type":
        result["text"] = action_inputs.get("content", "")

    if action_type == "hotkey":
        hotkey = action_inputs.get("key", action_inputs.get("hotkey", ""))
        raw_keys = hotkey.split() if hotkey else []
        result["keys"] = [_normalize_key(k) for k in raw_keys]

    if action_type in ("press", "keydown", "release", "keyup"):
        raw_key = action_inputs.get("key", action_inputs.get("press", ""))
        result["key"] = _normalize_key(raw_key) if raw_key else raw_key

    return result


def _extract_thought(prediction: Optional[str]) -> str:
    """Extract the Thought / reasoning text from a UITars raw response."""
    if not prediction:
        return ""
    # Extended <think>...</think> block (thinking mode)
    m = re.search(r"<think>(.*?)</think>", prediction, re.DOTALL)
    if m:
        return m.group(1).strip()
    # Compact Thought: ... line
    m = re.search(r"Thought:\s*(.+?)(?=\nAction:|$)", prediction, re.DOTALL)
    if m:
        return m.group(1).strip()
    return prediction.strip()


# ── Image resize helper ───────────────────────────────────────────────────────

_MODEL_IMG_W = 1920
_MODEL_IMG_H = 1080


def _resize_to_model_size(img_bytes: bytes) -> bytes:
    """
    Resize image bytes to 1920×1080 (UITars model requirement).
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
        _logger.warning(f"[UITarsBenchmarkPlanner] Failed to resize image: {exc}")
        return img_bytes


# ── Main adapter class ────────────────────────────────────────────────────────

class UITarsBenchmarkPlanner:
    """
    Wraps UITarsAgent so it exposes the same plan() / plan_streaming() interface
    as BenchmarkPlanner / UnifiedAutonomousPlanner.

    Usage
    -----
    agent = UITarsAgent(
        model="doubao-1-5-thinking-vision-pro-250428",
        model_type="qwen25vl",
        max_tokens=2048,
        top_p=0.9,
        temperature=0.0,
        max_trajectory_length=None,
        max_image_history_length=5,
        use_thinking=True,
    )
    planner = UITarsBenchmarkPlanner(agent=agent)
    output: UnifiedPlannerOutput = await planner.plan(
        screenshot_path="screen.png",
        task_description="Open Chrome",
        milestone_objective="Launch Chrome browser",
    )
    """

    def __init__(
        self,
        agent: UITarsAgent,
        os_name: str = "Windows",
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
    ):
        self.agent = agent
        self.os_name = os_name
        self.node_id = node_id
        self._local_benchmark_dir = local_benchmark_dir

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def reset(self) -> None:
        """Reset the agent's internal history (call between tasks)."""
        self.agent.reset()

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── Local history persistence ─────────────────────────────────────────────

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """
        Read uitars_history.json from local benchmark dir and restore agent state.
        Step count is derived from the images/ subfolder (authoritative).
        Returns step_count. On any failure resets agent state and returns 0.
        """
        def _reset_agent():
            self.agent.thoughts = []
            self.agent.actions = []
            self.agent.observations = []
            self.agent.history_images = []
            self.agent.history_responses = []

        json_path = os.path.join(self._local_benchmark_dir, "uitars_history.json")
        if not os.path.exists(json_path):
            _logger.info("[UITarsBenchmarkPlanner] No local history found, starting fresh.")
            _reset_agent()
            return 0

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[UITarsBenchmarkPlanner] Failed to read history JSON: {exc}")
            _reset_agent()
            return 0

        self.agent.thoughts = history.get("thoughts", [])
        self.agent.actions = history.get("actions", [])
        self.agent.observations = history.get("observations", [])
        self.agent.history_responses = history.get("history_responses", [])

        # Derive step count from local images/ directory (authoritative)
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = sorted(
                f for f in os.listdir(images_dir) if f.lower().endswith(".png")
            )
        else:
            image_files = []
        step_count = len(image_files)

        # Load last history_n images into agent (resize to 1920×1080 for UITars)
        loaded_images: List[str] = []
        for fname in image_files[-self.agent.history_n:]:
            fpath = os.path.join(images_dir, fname)
            try:
                with open(fpath, "rb") as f:
                    img_bytes = f.read()
                img_bytes = _resize_to_model_size(img_bytes)
                loaded_images.append(base64.b64encode(img_bytes).decode("utf-8"))
            except Exception as exc:
                _logger.warning(
                    f"[UITarsBenchmarkPlanner] Could not read history image {fname}: {exc}"
                )

        self.agent.history_images = loaded_images
        _logger.info(
            f"[UITarsBenchmarkPlanner] Loaded local history: step_count={step_count}, "
            f"responses={len(self.agent.history_responses)}, images={len(loaded_images)}"
        )
        return step_count

    def _save_history_local(self, screenshot_bytes: bytes, step_count: int) -> None:
        """
        Write current screenshot (PNG bytes) into benchmark/images/ and overwrite uitars_history.json.
        screenshot_bytes must already be PNG format (converted by plan() before calling).
        step_count is the value returned by _load_history_local (images before this step).
        """
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        image_dst = os.path.join(images_dir, f"image_{new_step:03d}.png")
        with open(image_dst, "wb") as _f:
            _f.write(screenshot_bytes)

        # Reconstruct full ordered key list from step count (no re-scan needed)
        all_image_keys = [
            os.path.join(images_dir, f"image_{i:03d}.png")
            for i in range(1, new_step + 1)
        ]

        # Strip screenshot bytes from observations before serialising
        observations_for_json = [
            {"screenshot": None, "accessibility_tree": None}
            for _ in self.agent.observations
        ]

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "thoughts": self.agent.thoughts,
            "actions": self.agent.actions,
            "observations": observations_for_json,
            "history_responses": self.agent.history_responses,
            "history_image_keys": all_image_keys,
        }

        json_path = os.path.join(self._local_benchmark_dir, "uitars_history.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

        _logger.info(
            f"[UITarsBenchmarkPlanner] Saved local history: step_count={new_step}, "
            f"responses={len(self.agent.history_responses)}, "
            f"image_keys={len(all_image_keys)}"
        )

    # ── Core plan() ──────────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,  # kept for interface parity, unused
        history_md: str = "",                         # UITars manages its own history
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        """
        Async wrapper around UITarsAgent.predict().

        The synchronous HTTP call is offloaded to a thread-pool executor so the
        event loop is not blocked.
        """
        if not os.path.exists(screenshot_path):
            raise ValueError(f"[UITarsBenchmarkPlanner] Screenshot not found: {screenshot_path}")

        # LOAD — restore agent history from local benchmark dir before each step
        if self._local_enabled:
            loop = asyncio.get_event_loop()
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        # ── Read dimensions and normalise to PNG ──────────────────────────────
        # PIL (Pillow) handles any image format; fall back to manual PNG header
        # reading if PIL is unavailable; last resort is screen resolution.
        _PNG_SIG = b'\x89PNG\r\n\x1a\n'
        img_w, img_h = 1920, 1080  # safe default
        try:
            import io as _io
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
                img_w, img_h = _img.size
                if screenshot_bytes[:8] != _PNG_SIG:
                    _buf = _io.BytesIO()
                    _img.convert("RGB").save(_buf, format="PNG")
                    screenshot_bytes = _buf.getvalue()
                    _logger.info(
                        f"[Benchmark] Screenshot converted to PNG ({img_w}x{img_h})"
                    )
            # Resize to 1920×1080 as required by UITars model
            if img_w != _MODEL_IMG_W or img_h != _MODEL_IMG_H:
                screenshot_bytes = _resize_to_model_size(screenshot_bytes)
                _logger.info(
                    f"[Benchmark] Screenshot resized from {img_w}x{img_h} to {_MODEL_IMG_W}x{_MODEL_IMG_H}"
                )
                img_w, img_h = _MODEL_IMG_W, _MODEL_IMG_H
        except ImportError:
            # PIL not installed — try manual PNG header, then fall back to screen res
            if screenshot_bytes[:8] == _PNG_SIG:
                try:
                    img_w = struct.unpack(">I", screenshot_bytes[16:20])[0]
                    img_h = struct.unpack(">I", screenshot_bytes[20:24])[0]
                except Exception:
                    pass
            else:
                img_w, img_h = get_screen_resolution()
                _logger.warning(
                    f"[Benchmark] PIL not available and screenshot is not PNG; "
                    f"using screen resolution ({img_w}x{img_h}) as image dimensions"
                )
        except Exception as exc:
            _logger.warning(f"[Benchmark] Failed to detect image dimensions: {exc}")

        instruction = self._build_instruction(
            task_description, milestone_objective, knowledge_context
        )
        obs = {"screenshot": screenshot_bytes}

        _logger.info(
            f"[UITarsBenchmarkPlanner] predict() — instruction[:80]: {instruction[:80]!r}, "
            f"img={img_w}x{img_h}"
        )

        loop = asyncio.get_event_loop()
        prediction, actions = await loop.run_in_executor(
            None, self.agent.predict, instruction, obs
        )

        # SAVE — persist updated history (PNG bytes) to local benchmark dir after each step
        if self._local_enabled:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, self._save_history_local, screenshot_bytes, step_count
                )
            except Exception as exc:
                _logger.warning(f"[UITarsBenchmarkPlanner] Local history save failed: {exc}")

        return self._to_unified_output(prediction, actions, img_w, img_h)

    # ── Streaming interface (UITars doesn't stream; yield result at once) ─────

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
        yield {"type": "status", "content": "UITars planning...", "mode": "uitars"}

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
        prediction: Optional[str],
        actions: List[str],
        img_w: int = 1920,
        img_h: int = 1080,
    ) -> UnifiedPlannerOutput:
        """
        Convert UITarsAgent.predict() return values to UnifiedPlannerOutput.

        img_w / img_h  — actual pixel dimensions of the screenshot sent to the model
                         (used as origin_resized_width/height in parse_action_to_structure_output)
        screen_w/h     — read from get_screen_resolution(); used to scale 0-1 relative
                         coords to final screen pixel coordinates (SCREEN_PIXEL output)
        """
        thought = _extract_thought(prediction)
        screen_w, screen_h = get_screen_resolution()
        _logger.info(
            f"[Benchmark] Test Coodinate: screen=({screen_w}x{screen_h})  img=({img_w}x{img_h})"
        )

        # ── Special terminal / error states ──────────────────────────────────
        if not actions or actions == ["FAIL"]:
            _logger.warning("[UITarsBenchmarkPlanner] agent returned FAIL")
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (prediction or ""),
                next_action_description="Agent failed",
                is_milestone_completed=False,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if actions == ["DONE"]:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (prediction or ""),
                next_action_description="Task completed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if actions == ["WAIT"]:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (prediction or ""),
                next_action_description="Waiting",
                is_milestone_completed=False,
                actions=[{"action_type": "wait", "duration_ms": 5000}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # ── Normal action: re-parse prediction for structured output ──────────
        device_action_dicts: List[Dict[str, Any]] = []
        try:
            parsed_list = parse_action_to_structure_output(
                prediction,
                self.agent.action_parse_res_factor,   # 1000  → 0-1 relative output
                img_h,                                 # actual screenshot image height
                img_w,                                 # actual screenshot image width
                self.agent.model_type,
            )
            for pa in parsed_list:
                d = _convert_parsed_action(pa, screen_w, screen_h)
                if d:
                    device_action_dicts.append(d)
        except Exception as exc:
            _logger.warning(
                f"[UITarsBenchmarkPlanner] Failed to parse structured output: {exc}"
            )

        if not device_action_dicts:
            device_action_dicts = [{"action_type": "stop"}]

        action_desc = actions[0] if isinstance(actions[0], str) else ""
        # Trim the pyautogui snippet to a human-readable summary
        action_desc = action_desc.splitlines()[0][:120] if action_desc else ""

        # stop 类动作（finished / env_fail / fallback stop）→ milestone 完成
        _is_stop = any(d.get("action_type") == "stop" for d in device_action_dicts)

        return UnifiedPlannerOutput(
            observation="",
            reasoning=thought or (prediction or ""),
            next_action_description=action_desc if not _is_stop else "Task completed",
            is_milestone_completed=_is_stop,
            actions=device_action_dicts,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )
