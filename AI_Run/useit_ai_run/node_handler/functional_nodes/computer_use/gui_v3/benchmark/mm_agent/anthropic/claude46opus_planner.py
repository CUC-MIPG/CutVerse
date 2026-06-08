"""
Claude4OpusBenchmarkPlanner (JSON-output mode)

Root cause of the previous bug
-------------------------------
The old implementation wrapped AnthropicAgent, which uses the computer-use beta
API with tool_use blocks.  When Claude reasons in text without emitting a
tool_use block the agent hit `if len(actions) == 0: → DONE` and incorrectly
marked every step as task-completed.

Fix
---
Bypass AnthropicAgent entirely.  Call Claude's standard messages API with a
system prompt that demands a single JSON object as output — exactly the same
pattern as uitars15_planner.py.  The JSON is then converted to DeviceAction
dicts by the planner; the localengine executes the actual operations.

Pre-processing
--------------
- Reads screenshot bytes, converts to PNG, resizes to 1280×720.
- Restores messages from anthropic_history.json between benchmark steps.

Post-processing
---------------
- Parses Claude's JSON text response (handles bare JSON or markdown fences).
- Scales coordinates: x_px = int(x * screen_w / 1280), y_px = int(y * screen_h / 720).
- Maps action names to DeviceAction types.
- Wraps in UnifiedPlannerOutput with CoordinateSystem.SCREEN_PIXEL.
"""

import asyncio
import base64
import io
import json
import os
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

import anthropic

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
    _logger = LoggerUtils(component_name="Claude4OpusBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("Claude4OpusBenchmarkPlanner")


_CLAUDE_IMG_W, _CLAUDE_IMG_H = 1280, 720

# ---------------------------------------------------------------------------
# System prompt: forces Claude to output ONLY a JSON action object.
# ---------------------------------------------------------------------------
_SYSTEM_PROMPT = """\
You are a computer automation agent.  You will be shown a screenshot of a
computer screen together with a task description.  Your job is to decide the
single best next action to take toward completing the task.

You MUST respond with ONLY a valid JSON object — no markdown, no code fences,
no surrounding text of any kind.

JSON format:
{
  "Observation": "Brief description of the current screen state",
  "Reasoning": "Step-by-step reasoning that leads to the chosen action",
  "Action": "<action_name>",
  "Coordinate": [x, y],
  "Text": "text or key combination",
  "ScrollDirection": "up|down|left|right",
  "ScrollAmount": 3,
  "StartCoordinate": [x, y],
  "MilestoneCompleted": false
}

Valid actions and their required fields:
  left_click    — Coordinate=[x,y]
  right_click   — Coordinate=[x,y]
  double_click  — Coordinate=[x,y]
  drag          — StartCoordinate=[x,y], Coordinate=[x,y] (end position)
  type          — Text="string to type"
  key           — Text="key or combo"  (e.g. "enter", "ctrl+c", "win+d", "alt+f4")
  scroll        — Coordinate=[x,y], ScrollDirection, ScrollAmount
  wait          — (no extra fields needed)
  done          — set MilestoneCompleted=true  (ONLY when the full task is complete)
  fail          — task cannot be completed

Coordinates are in a 1280×720 pixel space.
Omit fields that are not needed for the chosen action.
Respond with ONLY the JSON object.\
"""

_KEY_ALIAS_MAP: Dict[str, str] = {
    "meta": "win", "super": "win", "super_l": "win", "command": "win",
    "return": "enter", "del": "delete", "escape": "escape", "esc": "escape",
    "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt_l": "alt", "alt_r": "alt",
    "shift_l": "shift", "shift_r": "shift",
    "page_down": "pagedown", "page_up": "pageup",
}


class Claude4OpusBenchmarkPlanner:
    """
    Calls Claude's standard messages API and asks for a JSON action.
    Exposes the same plan() / plan_streaming() interface as other benchmark
    planners so it can be used as a drop-in replacement.
    """

    def __init__(
        self,
        model: str = "claude-opus-4-5",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        os_name: str = "Windows",
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
        max_tokens: int = 4096,
        only_n_most_recent_images: int = 10,
    ):
        self._model = model
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self._base_url = base_url  # Optional OpenAI-compatible endpoint
        self.os_name = os_name
        self.node_id = node_id
        self._local_benchmark_dir = local_benchmark_dir
        self._max_tokens = max_tokens
        self._only_n_most_recent_images = only_n_most_recent_images
        # Conversation history (JSON-serialisable, same schema as AnthropicAgent)
        self.messages: List[Dict[str, Any]] = []

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def reset(self) -> None:
        """Reset conversation history (call between tasks)."""
        self.messages = []

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── Local history persistence ──────────────────────────────────────────────

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """
        Restore self.messages from anthropic_history.json.
        Returns the step count derived from the images/ directory (authoritative).
        """
        json_path = os.path.join(self._local_benchmark_dir, "anthropic_history.json")
        if not os.path.exists(json_path):
            _logger.info("[Claude4OpusBenchmarkPlanner] No local history, starting fresh.")
            self.messages = []
            return 0
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[Claude4OpusBenchmarkPlanner] Failed to read history JSON: {exc}")
            self.messages = []
            return 0

        self.messages = history.get("messages", [])
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = [f for f in os.listdir(images_dir) if f.lower().endswith(".png")]
        else:
            image_files = []
        step_count = len(image_files)
        _logger.info(
            f"[Claude4OpusBenchmarkPlanner] Loaded history: step={step_count}, "
            f"msgs={len(self.messages)}"
        )
        return step_count

    def _save_history_local(self, screenshot_bytes: bytes, step_count: int) -> None:
        """
        Write current screenshot into images/ and persist messages to JSON.
        screenshot_bytes must already be PNG (converted before calling).
        """
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)
        new_step = step_count + 1
        with open(os.path.join(images_dir, f"image_{new_step:03d}.png"), "wb") as f:
            f.write(screenshot_bytes)
        with open(
            os.path.join(self._local_benchmark_dir, "anthropic_history.json"),
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(
                {"step_count": new_step, "messages": self.messages},
                f,
                ensure_ascii=False,
                indent=2,
            )
        _logger.info(f"[Claude4OpusBenchmarkPlanner] Saved history: step={new_step}")

    # ── Screenshot helpers ─────────────────────────────────────────────────────

    def _resize_screenshot(self, screenshot_bytes: bytes) -> bytes:
        """Convert to PNG and resize to 1280×720 if needed."""
        _PNG_SIG = b'\x89PNG\r\n\x1a\n'
        try:
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(io.BytesIO(screenshot_bytes)) as img:
                if img.size != (_CLAUDE_IMG_W, _CLAUDE_IMG_H) or screenshot_bytes[:8] != _PNG_SIG:
                    img = img.resize((_CLAUDE_IMG_W, _CLAUDE_IMG_H), _PIL_Image.LANCZOS)
                    buf = io.BytesIO()
                    img.convert("RGB").save(buf, format="PNG")
                    return buf.getvalue()
        except ImportError:
            _logger.warning("[Claude4OpusBenchmarkPlanner] PIL not available; using screenshot as-is.")
        except Exception as exc:
            _logger.warning(f"[Claude4OpusBenchmarkPlanner] Failed to resize screenshot: {exc}")
        return screenshot_bytes

    # ── Instruction builder ────────────────────────────────────────────────────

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

    # ── API call ───────────────────────────────────────────────────────────────

    def _get_api_messages(self) -> List[Dict[str, Any]]:
        """
        Build the message list to send to the API.
        Strips image data from messages older than the N most recent to avoid
        hitting context / size limits while keeping the text history intact.
        """
        if self._only_n_most_recent_images <= 0:
            return self.messages

        # Walk newest-first, counting images; strip data from old ones.
        image_seen = 0
        result: List[Dict[str, Any]] = []
        for msg in reversed(self.messages):
            content = msg.get("content", [])
            if not isinstance(content, list):
                result.append(msg)
                continue
            new_content: List[Dict[str, Any]] = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "image":
                    image_seen += 1
                    if image_seen <= self._only_n_most_recent_images:
                        new_content.append(block)
                    else:
                        # Replace with a text note so the turn is not empty
                        new_content.append({"type": "text", "text": "[previous screenshot]"})
                else:
                    new_content.append(block)
            result.append({**msg, "content": new_content})
        return list(reversed(result))

    def _call_api(self, screenshot_bytes: bytes, instruction: str) -> Dict[str, Any]:
        """
        Send screenshot + instruction to Claude; return parsed JSON action dict.
        Updates self.messages with the new user turn and assistant response.
        When base_url is set, uses the OpenAI-compatible client instead.
        """
        if self._base_url:
            return self._call_api_openai_compat(screenshot_bytes, instruction)

        client = anthropic.Anthropic(api_key=self._api_key)
        screenshot_b64 = base64.b64encode(screenshot_bytes).decode("utf-8")

        image_block: Dict[str, Any] = {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": screenshot_b64,
            },
        }

        if not self.messages:
            # First step: start a fresh conversation
            self.messages.append({
                "role": "user",
                "content": [
                    image_block,
                    {"type": "text", "text": instruction},
                ],
            })
        else:
            # Subsequent steps: tell Claude the previous action was executed
            self.messages.append({
                "role": "user",
                "content": [
                    image_block,
                    {
                        "type": "text",
                        "text": (
                            "The previous action has been executed. "
                            "Here is the current screen state.\n" + instruction
                        ),
                    },
                ],
            })

        api_messages = self._get_api_messages()

        _logger.info(
            f"[Claude4OpusBenchmarkPlanner] Calling {self._model} — "
            f"history_msgs={len(self.messages)}, api_msgs={len(api_messages)}, "
            f"instruction[:80]={instruction[:80]!r}"
        )

        response = client.messages.create(
            model=self._model,
            max_tokens=self._max_tokens,
            system=_SYSTEM_PROMPT,
            messages=api_messages,
        )

        text_content = "".join(
            block.text for block in response.content if hasattr(block, "text")
        )
        _logger.info(f"[Claude4OpusBenchmarkPlanner] Raw response: {text_content[:400]!r}")

        # Append assistant turn to history
        self.messages.append({
            "role": "assistant",
            "content": [{"type": "text", "text": text_content}],
        })

        return self._parse_json_response(text_content)

    def _call_api_openai_compat(self, screenshot_bytes: bytes, instruction: str) -> Dict[str, Any]:
        """
        Same as _call_api but uses the OpenAI SDK for base_url-routed endpoints
        (e.g. xi-ai proxy).  Same JSON system prompt, same message history format.
        """
        import openai  # optional dep; only needed when base_url is set

        client = openai.OpenAI(api_key=self._api_key or "sk-placeholder", base_url=self._base_url)
        screenshot_b64 = base64.b64encode(screenshot_bytes).decode("utf-8")

        image_block: Dict[str, Any] = {
            "type": "image_url",
            "image_url": {"url": f"data:image/png;base64,{screenshot_b64}"},
        }

        if not self.messages:
            self.messages.append({
                "role": "user",
                "content": [
                    image_block,
                    {"type": "text", "text": instruction},
                ],
            })
        else:
            self.messages.append({
                "role": "user",
                "content": [
                    image_block,
                    {
                        "type": "text",
                        "text": (
                            "The previous action has been executed. "
                            "Here is the current screen state.\n" + instruction
                        ),
                    },
                ],
            })

        # Build API messages (strip old images)
        api_messages = [{"role": "system", "content": _SYSTEM_PROMPT}] + self._get_api_messages()

        _logger.info(
            f"[Claude4OpusBenchmarkPlanner][openai-compat] Calling {self._model} via {self._base_url}"
        )

        response = client.chat.completions.create(
            model=self._model,
            max_tokens=self._max_tokens,
            messages=api_messages,
        )

        text_content = response.choices[0].message.content or ""
        _logger.info(f"[Claude4OpusBenchmarkPlanner][openai-compat] Raw response: {text_content[:400]!r}")

        self.messages.append({
            "role": "assistant",
            "content": [{"type": "text", "text": text_content}],
        })

        return self._parse_json_response(text_content)

    # ── JSON parsing ───────────────────────────────────────────────────────────

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """Extract and parse the JSON object from Claude's raw response."""
        text = text.strip()

        # Try direct parse first (ideal case: Claude returns clean JSON)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Strip markdown code fences  ``` or ```json
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass

        # Fallback: find first complete {...} block
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass

        _logger.error(
            f"[Claude4OpusBenchmarkPlanner] Could not parse JSON from response: {text[:400]!r}"
        )
        return {
            "Observation": "",
            "Reasoning": f"Failed to parse model response: {text[:200]}",
            "Action": "fail",
            "MilestoneCompleted": False,
        }

    # ── Output conversion ──────────────────────────────────────────────────────

    def _to_unified_output(self, parsed: Dict[str, Any]) -> UnifiedPlannerOutput:
        screen_w, screen_h = get_screen_resolution()

        def _scale(coord):
            return (
                int(coord[0] * screen_w / _CLAUDE_IMG_W),
                int(coord[1] * screen_h / _CLAUDE_IMG_H),
            )

        observation = parsed.get("Observation", "")
        reasoning = parsed.get("Reasoning", "")
        action_name = (parsed.get("Action") or "fail").strip().lower()
        is_done = bool(parsed.get("MilestoneCompleted", False))

        if action_name == "done" or is_done:
            _logger.info("[Claude4OpusBenchmarkPlanner] DONE")
            return UnifiedPlannerOutput(
                observation=observation,
                reasoning=reasoning,
                next_action_description="Task completed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if action_name == "fail":
            _logger.warning("[Claude4OpusBenchmarkPlanner] FAIL")
            return UnifiedPlannerOutput(
                observation=observation,
                reasoning=reasoning,
                next_action_description="Agent failed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        action_dict = self._build_action_dict(parsed, action_name, _scale)
        if action_dict is None:
            _logger.warning(
                f"[Claude4OpusBenchmarkPlanner] Unrecognised / incomplete action: {parsed}"
            )
            action_dict = {"action_type": "stop"}

        _logger.info(f"[Claude4OpusBenchmarkPlanner] action={action_dict}")
        return UnifiedPlannerOutput(
            observation=observation,
            reasoning=reasoning,
            next_action_description="",
            is_milestone_completed=False,
            actions=[action_dict],
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )

    def _build_action_dict(
        self, parsed: Dict[str, Any], action_name: str, _scale
    ) -> Optional[Dict[str, Any]]:
        """Convert one parsed JSON action to a DeviceAction-compatible dict."""
        coord = parsed.get("Coordinate")
        text = parsed.get("Text", "")

        if action_name in ("left_click", "right_click", "double_click"):
            if coord is None:
                return None
            x, y = _scale(coord)
            type_map = {
                "left_click": "click",
                "right_click": "right_click",
                "double_click": "double_click",
            }
            return {"action_type": type_map[action_name], "x": x, "y": y}

        if action_name == "drag":
            start = parsed.get("StartCoordinate")
            if start is None or coord is None:
                return None
            sx, sy = _scale(start)
            ex, ey = _scale(coord)
            return {"action_type": "drag", "x": sx, "y": sy, "end_x": ex, "end_y": ey}

        if action_name == "type":
            return {"action_type": "type", "text": text}

        if action_name == "key":
            raw_keys = [k.strip().lower() for k in text.split("+") if k.strip()]
            norm_keys = [_KEY_ALIAS_MAP.get(k, k) for k in raw_keys]
            if len(norm_keys) == 1:
                return {"action_type": "key", "key": norm_keys[0]}
            return {"action_type": "hotkey", "keys": norm_keys}

        if action_name == "scroll":
            direction = (parsed.get("ScrollDirection") or "").strip().lower()
            amount = parsed.get("ScrollAmount", 3)
            result: Dict[str, Any] = {"action_type": "scroll"}
            if coord is not None:
                x, y = _scale(coord)
                result["x"] = x
                result["y"] = y
            if direction == "up":
                result["scroll_y"] = -amount
            elif direction == "down":
                result["scroll_y"] = amount
            elif direction == "left":
                result["scroll_x"] = -amount
            elif direction == "right":
                result["scroll_x"] = amount
            return result

        if action_name == "wait":
            return {"action_type": "wait", "duration_ms": 2000}

        _logger.warning(f"[Claude4OpusBenchmarkPlanner] Unknown action name: {action_name!r}")
        return None

    # ── Public interface ───────────────────────────────────────────────────────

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
            raise ValueError(
                f"[Claude4OpusBenchmarkPlanner] Screenshot not found: {screenshot_path}"
            )

        loop = asyncio.get_running_loop()

        if self._local_enabled:
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        screenshot_bytes = await loop.run_in_executor(
            None, self._resize_screenshot, screenshot_bytes
        )

        instruction = self._build_instruction(
            task_description, milestone_objective, knowledge_context
        )

        try:
            parsed = await loop.run_in_executor(
                None, self._call_api, screenshot_bytes, instruction
            )
        finally:
            if self._local_enabled:
                try:
                    await loop.run_in_executor(
                        None, self._save_history_local, screenshot_bytes, step_count
                    )
                except Exception as exc:
                    _logger.warning(
                        f"[Claude4OpusBenchmarkPlanner] History save failed: {exc}"
                    )

        return self._to_unified_output(parsed)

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
        yield {"type": "status", "content": "Claude Opus 4.6 planning...", "mode": "claude46opus"}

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
