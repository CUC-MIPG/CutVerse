"""
EvoCUABenchmarkPlanner

Adapts EvoCUAAgent to the BenchmarkPlanner / UnifiedAutonomousPlanner interface so it
can be used as a drop-in replacement inside the benchmark pipeline.

Pre-processing
--------------
- Reads the screenshot file → raw bytes.
- Resizes screenshot to 1920×1080 before passing to EvoCUAAgent.
- EvoCUAAgent then applies its own process_image() (smart_resize) internally.

Post-processing
---------------
- Parses the pyautogui_code list returned by EvoCUAAgent.predict().
- Scales 1920×1080 coordinates to actual screen pixels via get_screen_resolution().
- Maps pyautogui calls to DeviceAction dicts.
- Wraps everything in UnifiedPlannerOutput.

History persistence
-------------------
- agent.screenshots stores process_image()-processed base64 images internally.
- After each step, the processed image (decoded from agent.screenshots[-1]) is saved
  to images/evocua_{n:03d}.png.
- On next step, images are read back, base64-encoded and restored to agent.screenshots.
- Text history (responses, actions) is stored in evocua_history.json.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    ReasoningDeltaEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    get_screen_resolution,
)

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="EvoCUABenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("EvoCUABenchmarkPlanner")


# ── Key alias normalisation ───────────────────────────────────────────────────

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


# ── Image resize helper ───────────────────────────────────────────────────────

_MODEL_W = 1920
_MODEL_H = 1080


def _resize_to_model_size(img_bytes: bytes) -> bytes:
    """
    Resize image bytes to 1920×1080.
    Returns resized PNG bytes, or the original bytes on failure.
    """
    try:
        import io as _io
        from PIL import Image as _PIL_Image
        with _PIL_Image.open(_io.BytesIO(img_bytes)) as _img:
            w, h = _img.size
            if w == _MODEL_W and h == _MODEL_H:
                return img_bytes
            _resized = _img.resize((_MODEL_W, _MODEL_H), _PIL_Image.LANCZOS)
            _buf = _io.BytesIO()
            _resized.convert("RGB").save(_buf, format="PNG")
            return _buf.getvalue()
    except Exception as exc:
        _logger.warning(f"[EvoCUABenchmarkPlanner] Failed to resize image: {exc}")
        return img_bytes


# ── Main adapter class ────────────────────────────────────────────────────────

class EvoCUABenchmarkPlanner:
    """
    Wraps EvoCUAAgent so it exposes the same plan() / plan_streaming() interface
    as BenchmarkPlanner / UnifiedAutonomousPlanner.

    Usage
    -----
    agent = EvoCUAAgent(
        model="EvoCUA-S2",
        max_tokens=32768,
        prompt_style="S2",
        coordinate_type="relative",
        base_url="http://127.0.0.1:9000/v1",
        api_key="dummy",
    )
    planner = EvoCUABenchmarkPlanner(agent=agent)
    output: UnifiedPlannerOutput = await planner.plan(
        screenshot_path="screen.png",
        task_description="Open Chrome",
        milestone_objective="Launch Chrome browser",
    )
    """

    def __init__(
        self,
        agent,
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
        Read evocua_history.json from local benchmark dir and restore agent state.
        Step count is derived from the images/ subfolder (authoritative).
        Returns step_count. On any failure resets agent state and returns 0.
        """
        def _reset_agent():
            self.agent.thoughts = []
            self.agent.actions = []
            self.agent.observations = []
            self.agent.responses = []
            self.agent.screenshots = []
            self.agent.cots = []

        json_path = os.path.join(self._local_benchmark_dir, "evocua_history.json")
        if not os.path.exists(json_path):
            _logger.info("[EvoCUABenchmarkPlanner] No local history found, starting fresh.")
            _reset_agent()
            return 0

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[EvoCUABenchmarkPlanner] Failed to read history JSON: {exc}")
            _reset_agent()
            return 0

        self.agent.actions = history.get("actions", [])
        self.agent.responses = history.get("responses", [])

        # Derive step count from local images/ directory (authoritative)
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = sorted(
                f for f in os.listdir(images_dir)
                if f.startswith("evocua_") and f.lower().endswith(".png")
            )
        else:
            image_files = []
        step_count = len(image_files)

        # Load last max_history_turns processed images into agent.screenshots as base64.
        # Images saved here are already process_image()-processed, so no further resize needed.
        loaded_screenshots: List[str] = []
        for fname in image_files[-self.agent.max_history_turns:]:
            fpath = os.path.join(images_dir, fname)
            try:
                with open(fpath, "rb") as f:
                    img_bytes = f.read()
                loaded_screenshots.append(base64.b64encode(img_bytes).decode("utf-8"))
            except Exception as exc:
                _logger.warning(
                    f"[EvoCUABenchmarkPlanner] Could not read history image {fname}: {exc}"
                )

        self.agent.screenshots = loaded_screenshots
        _logger.info(
            f"[EvoCUABenchmarkPlanner] Loaded local history: step_count={step_count}, "
            f"responses={len(self.agent.responses)}, screenshots={len(loaded_screenshots)}"
        )
        return step_count

    def _save_history_local(self, processed_screenshot_bytes: bytes, step_count: int) -> None:
        """
        Write processed screenshot bytes into benchmark/images/ and overwrite evocua_history.json.
        processed_screenshot_bytes is the process_image() output (decoded from agent.screenshots[-1]).
        step_count is the value returned by _load_history_local (images before this step).
        """
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        image_dst = os.path.join(images_dir, f"evocua_{new_step:03d}.png")
        with open(image_dst, "wb") as f:
            f.write(processed_screenshot_bytes)

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "actions": self.agent.actions,
            "responses": self.agent.responses,
        }

        json_path = os.path.join(self._local_benchmark_dir, "evocua_history.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

        _logger.info(
            f"[EvoCUABenchmarkPlanner] Saved local history: step_count={new_step}, "
            f"responses={len(self.agent.responses)}"
        )

    # ── Core plan() ──────────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,  # kept for interface parity, unused
        history_md: str = "",                         # EvoCUA manages its own history
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        """
        Async wrapper around EvoCUAAgent.predict().

        The synchronous HTTP call is offloaded to a thread-pool executor so the
        event loop is not blocked.
        """
        if not os.path.exists(screenshot_path):
            raise ValueError(f"[EvoCUABenchmarkPlanner] Screenshot not found: {screenshot_path}")

        # LOAD — restore agent history from local benchmark dir before each step
        if self._local_enabled:
            loop = asyncio.get_event_loop()
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        # Read original dimensions and resize to 1920×1080
        try:
            import io as _io
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
                orig_w, orig_h = _img.size
        except Exception:
            orig_w, orig_h = _MODEL_W, _MODEL_H

        if orig_w != _MODEL_W or orig_h != _MODEL_H:
            screenshot_bytes = _resize_to_model_size(screenshot_bytes)
            _logger.info(
                f"[EvoCUABenchmarkPlanner] Resized screenshot from "
                f"{orig_w}x{orig_h} to {_MODEL_W}x{_MODEL_H}"
            )

        img_w, img_h = _MODEL_W, _MODEL_H

        instruction = self._build_instruction(
            task_description, milestone_objective, knowledge_context
        )
        obs = {"screenshot": screenshot_bytes}

        _logger.info(
            f"[EvoCUABenchmarkPlanner] predict() — instruction[:80]: {instruction[:80]!r}, "
            f"img={img_w}x{img_h}"
        )

        loop = asyncio.get_event_loop()
        response, pyautogui_code = await loop.run_in_executor(
            None, self.agent.predict, instruction, obs
        )

        # SAVE — persist updated history to local benchmark dir after each step.
        # agent.screenshots[-1] is the process_image()-processed base64 of the current step.
        if self._local_enabled:
            try:
                if self.agent.screenshots:
                    processed_bytes = base64.b64decode(self.agent.screenshots[-1])
                else:
                    processed_bytes = screenshot_bytes
                await loop.run_in_executor(
                    None, self._save_history_local, processed_bytes, step_count
                )
            except Exception as exc:
                _logger.warning(
                    f"[EvoCUABenchmarkPlanner] Local history save failed: {exc}"
                )

        return self._to_unified_output(response, pyautogui_code, img_w, img_h)

    # ── Streaming interface (EvoCUA doesn't stream; yield result at once) ─────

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
        yield {"type": "status", "content": "EvoCUA planning...", "mode": "evocua"}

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
        img_w: int = _MODEL_W,
        img_h: int = _MODEL_H,
    ) -> UnifiedPlannerOutput:
        """Convert EvoCUAAgent.predict() return values to UnifiedPlannerOutput."""
        thought = self._extract_thought(response)

        # Check for terminal states in the first code element
        first_code = (pyautogui_code[0].strip() if pyautogui_code else "").upper()

        if not pyautogui_code or first_code in ("DONE", "FAIL", ""):
            is_completed = first_code == "DONE"
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (response or ""),
                next_action_description="Task completed" if is_completed else "Agent stopped",
                is_milestone_completed=is_completed,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if first_code == "WAIT":
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought or (response or ""),
                next_action_description="Waiting",
                is_milestone_completed=False,
                actions=[{"action_type": "wait", "duration_ms": 5000}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # Parse normal actions
        device_actions = self._pyautogui_to_device_actions(pyautogui_code, img_w, img_h)
        if not device_actions:
            device_actions = [{"action_type": "stop"}]

        _is_stop = any(d.get("action_type") == "stop" for d in device_actions)
        action_desc = device_actions[0].get("action_type", "")

        return UnifiedPlannerOutput(
            observation="",
            reasoning=thought or (response or ""),
            next_action_description=action_desc if not _is_stop else "Task completed",
            is_milestone_completed=_is_stop,
            actions=device_actions,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )

    @staticmethod
    def _extract_thought(response: Optional[str]) -> str:
        """Extract thought/reasoning text: everything before the first 'Action:' line."""
        if not response:
            return ""
        m = re.search(r"^(.*?)(?=\nAction:)", response, re.DOTALL)
        if m:
            return m.group(1).strip()
        return response.strip()

    def _pyautogui_to_device_actions(
        self,
        pyautogui_code: List[str],
        img_w: int,
        img_h: int,
    ) -> List[Dict[str, Any]]:
        """
        Convert the pyautogui_code list returned by EvoCUAAgent into DeviceAction dicts.

        Each element of pyautogui_code may be:
        - A single pyautogui command: "pyautogui.click(x, y)"
        - A multi-line block of per-character presses (type action)
        - A terminal keyword: "DONE", "FAIL", "WAIT"
        """
        screen_w, screen_h = get_screen_resolution()
        x_scale = screen_w / img_w
        y_scale = screen_h / img_h

        result: List[Dict[str, Any]] = []

        for code_element in pyautogui_code:
            if not code_element:
                continue
            stripped = code_element.strip()
            upper = stripped.upper()

            # Terminal states
            if upper == "DONE":
                result.append({"action_type": "stop"})
                continue
            if upper in ("FAIL", ""):
                result.append({"action_type": "stop"})
                continue
            if upper == "WAIT":
                result.append({"action_type": "wait", "duration_ms": 5000})
                continue

            lines = [l.strip() for l in stripped.splitlines() if l.strip()]

            # Check if this is a multi-line type block:
            # All lines must be single-character press() calls (or 'enter').
            if len(lines) > 1:
                _SINGLE_CHAR_RE = re.compile(r"^pyautogui\.press\((['\"])(.)\1\)$")
                _ENTER_RE = re.compile(r"^pyautogui\.press\(['\"]enter['\"]\)$")
                is_type_block = True
                text_chars: List[str] = []
                for line in lines:
                    if _ENTER_RE.match(line):
                        text_chars.append("\n")
                    elif _SINGLE_CHAR_RE.match(line):
                        m = _SINGLE_CHAR_RE.match(line)
                        text_chars.append(m.group(2))
                    else:
                        is_type_block = False
                        break
                if is_type_block:
                    result.append({"action_type": "type", "text": "".join(text_chars)})
                    continue

            # Parse each line individually
            for line in lines:
                da = self._parse_pyautogui_line(line, x_scale, y_scale, screen_w, screen_h)
                if da:
                    result.append(da)

        return result

    @staticmethod
    def _parse_pyautogui_line(
        line: str,
        x_scale: float,
        y_scale: float,
        screen_w: int,
        screen_h: int,
    ) -> Optional[Dict[str, Any]]:
        """Parse a single pyautogui line into a DeviceAction-compatible dict."""
        line = line.strip()
        if not line:
            return None

        upper = line.upper()
        if upper == "DONE":
            return {"action_type": "stop"}
        if upper in ("FAIL", ""):
            return {"action_type": "stop"}
        if upper == "WAIT":
            return {"action_type": "wait", "duration_ms": 5000}

        # ── Mouse actions ────────────────────────────────────────────────────

        # pyautogui.click(x, y)
        m = re.match(r"pyautogui\.click\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "click", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.doubleClick(x, y)
        m = re.match(r"pyautogui\.doubleClick\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "double_click", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.rightClick(x, y)
        m = re.match(r"pyautogui\.rightClick\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "right_click", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.middleClick(x, y) → downgrade to click (no middle_click action)
        m = re.match(r"pyautogui\.middleClick\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "click", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.tripleClick(x, y) → downgrade to double_click
        m = re.match(r"pyautogui\.tripleClick\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "double_click", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.moveTo(x, y)
        m = re.match(r"pyautogui\.moveTo\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)\)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            return {"action_type": "move", "x": int(x * x_scale), "y": int(y * y_scale)}

        # pyautogui.dragTo(x, y, ...) — evocua doesn't output start coords
        m = re.match(r"pyautogui\.dragTo\((\d+(?:\.\d+)?),\s*(\d+(?:\.\d+)?)", line)
        if m:
            x, y = float(m.group(1)), float(m.group(2))
            px, py = int(x * x_scale), int(y * y_scale)
            return {"action_type": "drag", "x": px, "y": py, "end_x": px, "end_y": py}

        # ── Keyboard actions ─────────────────────────────────────────────────

        # pyautogui.hotkey('a', 'b', ...)
        m = re.match(r"pyautogui\.hotkey\((.+)\)", line)
        if m:
            args_str = m.group(1)
            keys = re.findall(r"['\"]([^'\"]+)['\"]", args_str)
            return {"action_type": "hotkey", "keys": [_normalize_key(k) for k in keys]}

        # pyautogui.press('key') — single key press
        m = re.match(r"pyautogui\.press\(['\"]([^'\"]+)['\"]\)", line)
        if m:
            key = m.group(1)
            return {"action_type": "key", "key": _normalize_key(key)}

        # pyautogui.keyDown('x')
        m = re.match(r"pyautogui\.keyDown\(['\"]([^'\"]+)['\"]\)", line)
        if m:
            return {"action_type": "key_down", "key": _normalize_key(m.group(1))}

        # pyautogui.keyUp('x')
        m = re.match(r"pyautogui\.keyUp\(['\"]([^'\"]+)['\"]\)", line)
        if m:
            return {"action_type": "key_up", "key": _normalize_key(m.group(1))}

        # ── Scroll ───────────────────────────────────────────────────────────

        # pyautogui.scroll(n) — positive n = scroll up in pyautogui → scroll_y negative
        m = re.match(r"pyautogui\.scroll\((-?\d+(?:\.\d+)?)\)", line)
        if m:
            n = float(m.group(1))
            return {
                "action_type": "scroll",
                "x": screen_w // 2,
                "y": screen_h // 2,
                "scroll_y": int(-n),
            }

        _logger.warning(f"[EvoCUABenchmarkPlanner] Unrecognized pyautogui line: {line!r}")
        return None
