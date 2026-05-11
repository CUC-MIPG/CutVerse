"""
Gemini3FlashBenchmarkPlanner

Calls gemini-3-flash-preview-thinking (or any gemini variant) via an
OpenAI-compatible API endpoint (e.g. https://api.xi-ai.cn/v1).

Multi-turn history
------------------
Maintains up to `history_n` (default 5) screenshots as image context,
mirroring UITarsAgent's approach in uitars15_planner.py:
  - history_images  : base64 strings for the last N screenshots
  - history_responses: raw model response strings for ALL past steps

For each past step within the image window the messages contain:
    user:      [image, step_text]
    assistant: response_text

For steps older than the image window:
    user:      "[previous screenshot]\\n{step_text}"
    assistant: response_text

The current step always sends:
    user:      [current_image, full_instruction_with_format_spec]

Output format
-------------
Uses the unified_planner JSON schema (0-1000 normalised coordinates).
Coordinates are converted to screen pixels before returning UnifiedPlannerOutput.

Coordinate conversion
---------------------
Model outputs are in 0-1000 normalised space (same as unified_planner.py).
convert_action_coords_to_screen() scales them to actual screen pixels.
"""

import asyncio
import base64
import io
import json
import os
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from openai import OpenAI

from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    ReasoningDeltaEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    convert_action_coords_to_screen,
    get_screen_resolution,
)

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="Gemini3FlashBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("Gemini3FlashBenchmarkPlanner")


# ---------------------------------------------------------------------------
# Prompts — derived from unified_planner.py (no major changes required)
# ---------------------------------------------------------------------------

# System prompt: describes role, action types, and coordinate system.
# Identical in spirit to UNIFIED_AUTONOMOUS_SYSTEM_PROMPT; inlined here to
# keep the file self-contained and avoid circular imports.
_SYSTEM_PROMPT = """\
You are an autonomous GUI automation agent for computer-use tasks on a {os_name} device.

You are operating in **AUTONOMOUS MODE** - you must plan and act independently.

You must perform TWO tasks in ONE response:
1. **Plan**: Analyze the screenshot and decide what action to take next
2. **Act**: Generate the precise action(s) with exact coordinates/parameters

## Step Memory

Use `step_memory` ONLY to record **business-critical data** you observe on the screen
(found data, IDs, values). Do NOT record navigation progress or UI state.

## Save Results (REQUIRED at completion)

When MilestoneCompleted=true, you MUST provide:
- `node_completion_summary`: Brief text summary (1-2 sentences)
- `result_markdown`: **REQUIRED** - The markdown report
- `output_filename`: Descriptive filename ending in `.md`

## Coordinate System

Output coordinates in **normalized 0-1000 range**:
- (0, 0) = top-left corner
- (1000, 1000) = bottom-right corner
- To click center of a button at 50% width and 30% height, use x=500, y=300

## Action Types

### Mouse - Click
- `click`: Left click at (x, y)
- `right_click`: Right click at (x, y)
- `middle_click`: Middle click at (x, y)
- `double_click`: Double click at (x, y)

### Mouse - Press/Release
- `mouse_down`: Press and hold mouse button
- `mouse_up`: Release mouse button

### Mouse - Move/Drag/Scroll
- `move`: Move mouse to (x, y)
- `drag`: Drag from (x, y) to (end_x, end_y)
- `scroll`: Scroll at (x, y) with scroll_x/scroll_y (positive scroll_y = scroll down)

### Keyboard
- `type`: Type text (requires `text` field)
- `key`: Press and release a single key (requires `key` field)
- `hotkey`: Key combination (requires `keys` list, e.g. ["ctrl", "c"])
- `key_down`: Press and hold a key
- `key_up`: Release a held key

### System
- `wait`: Wait (use duration_ms)
- `stop`: Task completed

## Compound Actions

You can output multiple actions in the `actions` array when a single logical step
requires it. For most cases, output a single action.\
"""

# Short text used in history turns (image + brief task context).
_HISTORY_STEP_TEXT = """\
Task: {task_description}
Current Objective: {milestone_objective}\
"""

# Full text for the current (most recent) turn — includes JSON format spec.
# Mirrors UNIFIED_AUTONOMOUS_USER_PROMPT from unified_planner.py.
_CURRENT_STEP_TEXT = """\
Overall Task Goal: {task_description}

Current Milestone Objective: {milestone_objective}
{knowledge_section}
## Output Format (JSON)

{{
    "Observation": str,           // What you see on the screen
    "Reasoning": str,             // Your thought process
    "Action": str | null,         // Action description OR null if completed
    "Expectation": str,           // Expected result after the action
    "MilestoneCompleted": bool,   // True ONLY if objective ALREADY achieved
    "step_memory": str | null,    // Business data observed
    "node_completion_summary": str | null,  // REQUIRED when MilestoneCompleted=true
    "result_markdown": str | null,          // REQUIRED when MilestoneCompleted=true
    "output_filename": str | null,          // REQUIRED when MilestoneCompleted=true

    // ACTIONS — always an array, even for a single action
    "actions": [
        {{
            "action_type": str,   // click|right_click|middle_click|double_click|mouse_down|mouse_up|move|drag|scroll|type|key|hotkey|key_down|key_up|wait|stop
            "x": int | null,      // 0-1000 normalized X coordinate
            "y": int | null,      // 0-1000 normalized Y coordinate
            "text": str | null,   // Text to type (for type action)
            "key": str | null,    // Key name (for key/key_down/key_up)
            "keys": [str] | null, // Key combination (for hotkey, e.g. ["ctrl", "c"])
            "button": str | null, // Mouse button: "left"|"right"|"middle"
            "scroll_x": int | null,
            "scroll_y": int | null, // positive = scroll down
            "end_x": int | null,
            "end_y": int | null
        }}
    ]
}}

## CRITICAL RULES

1. MilestoneCompleted=true AND actions=[{{"action_type": "stop"}}]: Goal ALREADY achieved
2. MilestoneCompleted=false AND actions=[action]: Action needed
3. Consider history to avoid repeating failed attempts
4. Always output actions as an array

Current Milestone Objective: {milestone_objective}

Based on the current screenshot, now start planning and generate the action:\
"""


# ---------------------------------------------------------------------------
# Screenshot helpers
# ---------------------------------------------------------------------------

_MAX_SIDE = 1280  # max pixels on the longest side (mirrors unified_planner screen_max_side)


def _to_png_bytes(screenshot_bytes: bytes) -> bytes:
    """Ensure bytes are in PNG format."""
    _PNG_SIG = b'\x89PNG\r\n\x1a\n'
    if screenshot_bytes[:8] == _PNG_SIG:
        return screenshot_bytes
    try:
        from PIL import Image as _PIL
        with _PIL.open(io.BytesIO(screenshot_bytes)) as img:
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
            return buf.getvalue()
    except Exception:
        return screenshot_bytes


def _resize_screenshot(screenshot_bytes: bytes) -> bytes:
    """Resize so the longest side = _MAX_SIDE, preserving aspect ratio.

    Mirrors unified_planner's resize_screenshot(max_side=1024) behaviour:
    a 1920×1080 image becomes 1024×576, etc.  This keeps pixel-space
    coordinates produced by the model close to the 0-1000 normalised range.
    """
    try:
        from PIL import Image as _PIL
        with _PIL.open(io.BytesIO(screenshot_bytes)) as img:
            w, h = img.size
            if max(w, h) <= _MAX_SIDE:
                # Already small enough — just ensure PNG
                buf = io.BytesIO()
                img.convert("RGB").save(buf, format="PNG")
                return buf.getvalue()
            scale = _MAX_SIDE / max(w, h)
            new_w = max(1, int(w * scale))
            new_h = max(1, int(h * scale))
            img = img.resize((new_w, new_h), _PIL.LANCZOS)
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
            return buf.getvalue()
    except Exception as exc:
        _logger.warning(f"[Gemini3FlashBenchmarkPlanner] Resize failed: {exc}")
        return screenshot_bytes


# ---------------------------------------------------------------------------
# JSON parsing (same logic as UnifiedPlannerBase._extract_json)
# ---------------------------------------------------------------------------

def _extract_think(text: str) -> str:
    """Extract <think>...</think> block for the reasoning field."""
    m = re.search(r"<think>(.*?)</think>", text, re.DOTALL)
    return m.group(1).strip() if m else ""


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract the first valid JSON object from the model response."""
    text = text.strip()

    # Strip <think>...</think> block (thinking models prepend it)
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()

    if text.startswith("{"):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass

    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass

    raise ValueError(f"Cannot extract JSON: {text[:200]}")


def _parse_response(response_text: str) -> UnifiedPlannerOutput:
    """
    Parse unified_planner JSON response into UnifiedPlannerOutput.

    Coordinates in the JSON are 0-1000 normalised; they are converted to
    screen pixels by convert_action_coords_to_screen().
    """
    # Capture think block for fallback reasoning
    think_text = _extract_think(response_text)

    try:
        parsed = _extract_json(response_text)

        actions_list = parsed.get("actions", [])
        if not isinstance(actions_list, list):
            actions_list = []

        is_completed = bool(parsed.get("MilestoneCompleted", False))
        if is_completed and not actions_list:
            actions_list = [{"action_type": "stop"}]

        # Convert 0-1000 normalised coords → screen pixels
        screen_w, screen_h = get_screen_resolution()
        for action_dict in actions_list:
            convert_action_coords_to_screen(action_dict, screen_w, screen_h)

        reasoning = parsed.get("Reasoning", "") or think_text

        return UnifiedPlannerOutput(
            observation=parsed.get("Observation", ""),
            reasoning=reasoning,
            next_action_description=parsed.get("Action") or "",
            is_milestone_completed=is_completed,
            completion_summary=parsed.get("node_completion_summary"),
            output_filename=parsed.get("output_filename"),
            result_markdown=parsed.get("result_markdown"),
            step_memory=parsed.get("step_memory"),
            actions=actions_list,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )

    except Exception as exc:
        _logger.error(f"[Gemini3FlashBenchmarkPlanner] Parse failed: {exc}")
        return UnifiedPlannerOutput(
            observation="Failed to parse response",
            reasoning=think_text or str(exc),
            next_action_description="",
            is_milestone_completed=False,
            actions=[{"action_type": "stop"}],
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )


# ---------------------------------------------------------------------------
# Main planner class
# ---------------------------------------------------------------------------

class Gemini3FlashBenchmarkPlanner:
    """
    Wraps a Gemini (or compatible) model via OpenAI-compatible API.

    Exposes the same plan() / plan_streaming() interface as other benchmark
    planners so it can be used as a drop-in replacement in the pipeline.

    Image history: maintains up to `history_n` total images in context
    (N-1 history + 1 current), mirroring UITarsAgent's multi-turn approach.
    """

    def __init__(
        self,
        model: str = "gemini-3-flash-preview",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        os_name: str = "Windows",
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
        max_tokens: int = 8192,
        history_n: int = 5,
    ):
        self._model = model
        self._api_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or "sk-placeholder"
        )
        self._base_url = base_url or "https://api.xi-ai.cn/v1"
        self.os_name = os_name
        self.node_id = node_id
        self._local_benchmark_dir = local_benchmark_dir
        self._max_tokens = max_tokens
        self.history_n = history_n  # max total images in context (history + current)

        # Multi-turn history (same fields as UITarsAgent)
        self.history_images: List[str] = []    # base64, at most history_n entries
        self.history_responses: List[str] = [] # raw model text for ALL past steps

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def reset(self) -> None:
        """Reset conversation history (call between tasks)."""
        self.history_images = []
        self.history_responses = []

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── Local history persistence ──────────────────────────────────────────────

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """
        Restore history_responses from gemini3flash_history.json and
        history_images from the images/ subdirectory.

        Loads at most (history_n - 1) images, leaving room for the current
        screenshot.  Returns step_count (number of completed steps).
        """

        def _reset() -> None:
            self.history_images = []
            self.history_responses = []

        json_path = os.path.join(
            self._local_benchmark_dir, "gemini3flash_history.json"
        )
        if not os.path.exists(json_path):
            _logger.info(
                "[Gemini3FlashBenchmarkPlanner] No local history, starting fresh."
            )
            _reset()
            return 0

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(
                f"[Gemini3FlashBenchmarkPlanner] Failed to read history JSON: {exc}"
            )
            _reset()
            return 0

        self.history_responses = history.get("history_responses", [])

        # Derive step count from images/ directory (authoritative)
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = sorted(
                f for f in os.listdir(images_dir) if f.lower().endswith(".png")
            )
        else:
            image_files = []
        step_count = len(image_files)

        # Load at most (history_n - 1) recent images (current will be appended)
        loaded: List[str] = []
        for fname in image_files[-(self.history_n - 1):]:
            fpath = os.path.join(images_dir, fname)
            try:
                with open(fpath, "rb") as f:
                    img_bytes = f.read()
                img_bytes = _resize_screenshot(_to_png_bytes(img_bytes))
                loaded.append(base64.b64encode(img_bytes).decode("utf-8"))
            except Exception as exc:
                _logger.warning(
                    f"[Gemini3FlashBenchmarkPlanner] Could not load {fname}: {exc}"
                )

        self.history_images = loaded
        _logger.info(
            f"[Gemini3FlashBenchmarkPlanner] Loaded history: "
            f"step={step_count}, responses={len(self.history_responses)}, "
            f"images={len(loaded)}"
        )
        return step_count

    def _save_history_local(
        self, screenshot_bytes: bytes, step_count: int
    ) -> None:
        """
        Persist the current screenshot to images/ and write updated
        gemini3flash_history.json.  screenshot_bytes must already be PNG.
        """
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        with open(
            os.path.join(images_dir, f"image_{new_step:03d}.png"), "wb"
        ) as f:
            f.write(screenshot_bytes)

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "history_responses": self.history_responses,
        }
        with open(
            os.path.join(self._local_benchmark_dir, "gemini3flash_history.json"),
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

        _logger.info(
            f"[Gemini3FlashBenchmarkPlanner] Saved history: step={new_step}, "
            f"responses={len(self.history_responses)}"
        )

    # ── Message building ───────────────────────────────────────────────────────

    def _build_api_messages(
        self,
        current_image_b64: str,
        task_description: str,
        milestone_objective: str,
        knowledge_context: str,
    ) -> List[Dict[str, Any]]:
        """
        Build the multi-turn message list to send to the API.

        Uses a standard separate "system" role (confirmed working with
        gemini-3-flash-preview via xi-ai.cn proxy).

        Pattern (mirrors UITarsAgent):
          Old history turns (before image window, no image):
            user:      "[previous screenshot]\\n{step_text}"
            assistant: response_text

          Recent history turns (within image window):
            user:      [image, step_text]
            assistant: response_text

          Current step:
            user:      [current_image, full_instruction_text]

        Total images sent = min(len(history_images), history_n - 1) + 1 <= history_n.
        """
        messages: List[Dict[str, Any]] = []

        n_hist = len(self.history_responses)
        n_img_hist = len(self.history_images)  # at most history_n - 1

        step_text = _HISTORY_STEP_TEXT.format(
            task_description=task_description or "Complete the task.",
            milestone_objective=milestone_objective,
        )
        knowledge_section = (
            f"Knowledge: {knowledge_context}\n" if knowledge_context else ""
        )
        current_text = _CURRENT_STEP_TEXT.format(
            task_description=task_description or "Complete the task.",
            milestone_objective=milestone_objective,
            knowledge_section=knowledge_section,
        )

        old_count = n_hist - n_img_hist

        # Old history turns — no image available
        for i in range(old_count):
            messages.append(
                {
                    "role": "user",
                    "content": f"[previous screenshot]\n{step_text}",
                }
            )
            messages.append(
                {"role": "assistant", "content": self.history_responses[i]}
            )

        # Recent history turns — with images
        for i in range(n_img_hist):
            hist_idx = old_count + i
            messages.append(
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{self.history_images[i]}"
                            },
                        },
                        {"type": "text", "text": step_text},
                    ],
                }
            )
            messages.append(
                {
                    "role": "assistant",
                    "content": self.history_responses[hist_idx],
                }
            )

        # Current turn
        messages.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{current_image_b64}"
                        },
                    },
                    {"type": "text", "text": current_text},
                ],
            }
        )

        return messages

    # ── API call ───────────────────────────────────────────────────────────────

    def _call_api(
        self,
        current_image_b64: str,
        task_description: str,
        milestone_objective: str,
        knowledge_context: str,
    ) -> str:
        """Synchronous API call; returns raw response text."""
        client = OpenAI(
            api_key=self._api_key,
            base_url=self._base_url,
        )

        system_prompt = _SYSTEM_PROMPT.format(os_name=self.os_name)

        messages = [{"role": "system", "content": system_prompt}]
        messages += self._build_api_messages(
            current_image_b64,
            task_description,
            milestone_objective,
            knowledge_context,
        )

        _logger.info(
            f"[Gemini3FlashBenchmarkPlanner] Calling {self._model} — "
            f"history_turns={len(self.history_responses)}, "
            f"history_images={len(self.history_images)}, "
            f"task[:60]={task_description[:60]!r}"
        )

        response = client.chat.completions.create(
            model=self._model,
            max_tokens=self._max_tokens,
            messages=messages,
        )

        text_content = response.choices[0].message.content or ""
        _logger.info(
            f"[Gemini3FlashBenchmarkPlanner] Raw response: {text_content[:400]!r}"
        )
        return text_content

    # ── Public interface ───────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,  # unused; kept for interface parity
        history_md: str = "",                         # unused; image history used instead
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        if not os.path.exists(screenshot_path):
            raise ValueError(
                f"[Gemini3FlashBenchmarkPlanner] Screenshot not found: {screenshot_path}"
            )

        loop = asyncio.get_running_loop()

        # LOAD — restore history from local benchmark dir before each step
        if self._local_enabled:
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        # Read and normalise screenshot
        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()
        screenshot_bytes = _to_png_bytes(screenshot_bytes)
        screenshot_bytes = _resize_screenshot(screenshot_bytes)
        current_image_b64 = base64.b64encode(screenshot_bytes).decode("utf-8")

        # Synchronous API call offloaded to thread pool
        raw_response = await loop.run_in_executor(
            None,
            self._call_api,
            current_image_b64,
            task_description,
            milestone_objective,
            knowledge_context,
        )

        # Update in-memory history
        self.history_responses.append(raw_response)
        self.history_images.append(current_image_b64)
        if len(self.history_images) > self.history_n:
            self.history_images = self.history_images[-self.history_n:]

        # SAVE — persist updated history after each step
        if self._local_enabled:
            try:
                await loop.run_in_executor(
                    None,
                    self._save_history_local,
                    screenshot_bytes,
                    step_count,
                )
            except Exception as exc:
                _logger.warning(
                    f"[Gemini3FlashBenchmarkPlanner] History save failed: {exc}"
                )

        return _parse_response(raw_response)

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
        yield {
            "type": "status",
            "content": "Gemini 3 Flash planning...",
            "mode": "gemini3flash",
        }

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
            yield ReasoningDeltaEvent(
                content=output.reasoning, source="planner"
            ).to_dict()

        yield PlanCompleteEvent(planner_output=output.to_planner_output()).to_dict()
        yield UnifiedCompleteEvent(unified_output=output, token_usage={}).to_dict()
