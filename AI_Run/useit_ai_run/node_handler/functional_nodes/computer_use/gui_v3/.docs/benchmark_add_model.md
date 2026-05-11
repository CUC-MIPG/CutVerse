# Benchmark 接入新模型指南

> 目标读者：需要把一个新 GUI agent 模型接入 benchmark pipeline 的开发者。
> 参考实现：`uitars15`（uitars15.py + uitars15_planner.py）

---

## 1. 整体架构

```
handler_v2.py (is_benchmark=True)
  └─ GUIAgent(benchmark=True)
       └─ agent.py → BenchmarkPlanner(model, profile, ...)
            └─ benchmark/planner.py  ← 分发器（本文核心）
                 │
                 ├─ profile.agent_type == "closed"
                 │    └─ ClosedModelPlanner
                 │         调 VLMClient → Gemini / GPT / Claude API
                 │         prompt 从 benchmark/prompts/{prompt_family}/ 加载
                 │
                 ├─ profile.agent_type == "uitars15"
                 │    └─ UITarsBenchmarkPlanner (uitars15_planner.py)
                 │         包装 UITarsAgent (uitars15.py)
                 │         call_vllm_sync → Doubao API 或 vLLM 自部署
                 │
                 ├─ profile.agent_type == "qwen3vl"
                 │    └─ Qwen3VLBenchmarkPlanner (qwen3vl_planner.py)
                 │         包装 Qwen3VLAgent (qwen3vl_agent.py)
                 │         DashScope SDK 或 OpenAI-compatible vLLM
                 │
                 └─ profile.agent_type == "your_type"   ← 新增分支
                      └─ YourBenchmarkPlanner
                           包装 YourAgent (your_agent.py 原始代码)
```

`handler_v2.py` 和 `agent.py` 只与 `BenchmarkPlanner` 打交道，不关心内部用哪个 Planner。

---

## 2. 数据流：每一步的输入 / 输出

### 2.1 输入（BenchmarkPlanner.plan() 收到的）

| 字段 | 类型 | 说明 |
|------|------|------|
| `screenshot_path` | `str` | 本地 PNG 文件路径（已压缩，尺寸 ≠ 屏幕分辨率） |
| `task_description` | `str` | 整体任务描述 |
| `milestone_objective` | `str` | 当前里程碑目标 |
| `guidance_steps` | `List[str]` | 可选操作步骤提示 |
| `history_md` | `str` | 历史摘要（closed model 用；uitars/qwen3vl 自管历史） |
| `knowledge_context` | `str` | 可选知识上下文 |
| `attached_files_content` | `str` | 可选附件文件内容 |

### 2.2 输出（Planner 必须返回 UnifiedPlannerOutput）

```python
from ....models import UnifiedPlannerOutput, CoordinateSystem

return UnifiedPlannerOutput(
    observation             = "",          # 可选，模型的观察描述
    reasoning               = "...",       # 模型的 Thought / <think> 内容
    next_action_description = "...",       # 一句话动作描述（供日志用）
    is_milestone_completed  = False,       # 是否完成当前里程碑
    actions                 = [            # DeviceAction 格式 dict 列表
        {"action_type": "click", "x": 960, "y": 540},
    ],
    coordinate_system       = CoordinateSystem.SCREEN_PIXEL,  # 必须是 SCREEN_PIXEL
)
```

> **关键约束**：`actions` 里的坐标必须是屏幕像素（SCREEN_PIXEL）。Local Engine 直接用。

---

## 3. 坐标系统

```
截图 PNG (img_w × img_h，例如 1366×768)
   │  发给模型
   ▼
模型输出（各模型格式不同，见下表）
   │  你的 Planner 负责转换
   ▼
屏幕像素 (screen_w × screen_h，例如 2560×1440)
   │
   ▼  Local Engine 执行点击
```

| 模型类型 | 输出格式 | 转为屏幕像素的方法 |
|---------|---------|-----------------|
| UITars / Doubao / Seed1.5 | `<point>x y</point>` (0–1000 归一化) | `rel = val / 1000` → `px = rel × screen_w/h` |
| Qwen3-VL (relative 模式) | `[x, y]` (0–999 归一化) | `px = val × screen_w / 999` |
| Gemini | `[y, x, y, x]` (0–1000) | `rel = val / 1000` → `px = rel × screen_w/h` |
| GPT-4o CUA | `{"x": px, "y": px}` | 已是屏幕像素，直接用 |
| Claude CUA | `{"x": px, "y": px}` | 已是屏幕像素，直接用 |

**获取屏幕分辨率（handler_v2 每步开始前已设好）：**
```python
from ....models import get_screen_resolution
screen_w, screen_h = get_screen_resolution()
```

**读取图像实际尺寸（PIL 优先，fallback 读 PNG header）：**
```python
# uitars15_planner.py 里的标准做法
try:
    from PIL import Image as _PIL_Image
    import io as _io
    with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
        img_w, img_h = _img.size
        if not is_png(screenshot_bytes):
            # 顺便转 PNG（UITars agent 只接受 PNG）
            buf = _io.BytesIO()
            _img.convert("RGB").save(buf, format="PNG")
            screenshot_bytes = buf.getvalue()
except ImportError:
    # 没有 PIL：手动读 PNG header
    img_w = struct.unpack(">I", data[16:20])[0]
    img_h = struct.unpack(">I", data[20:24])[0]
```

---

## 4. 接入新模型：核心步骤

### 步骤 0：识别你的情况

| 情况 | 操作 |
|------|------|
| 模型与 UITars 输出格式相同（`<point>` 坐标），可通过 vLLM OpenAI-compat 访问 | **只改 `model_profiles.py`，复用 `uitars15` 路径**，无需新建任何文件 |
| 模型通过 Gemini/GPT/Claude API 访问，输出标准 JSON | 用 `agent_type="closed"` + 新建 `prompts/{family}/` 目录 |
| 模型有自己的推理格式或 SDK | 新建 `mm_agent/your_model/` 目录，实现两个文件（见步骤 2–4） |

---

### 步骤 1：在 `model_profiles.py` 注册

在 `PROFILE_REGISTRY` 加一条（必做）：

```python
# benchmark/model_profiles.py  →  PROFILE_REGISTRY 字典里添加

"your-model-key": ModelProfile(
    name             = "Your Model Name",       # 显示名称（任意）
    model_id         = "org/your-model-id",     # 传给 agent 的实际 model ID
    prompt_family    = "uitars15",              # closed 路径用；自定义路径可随意
    coordinate_system= CoordinateSystem.NORMALIZED_1000,  # 或 SCREEN_PIXEL
    temperature      = 0.0,
    max_tokens       = 8192,
    agent_type       = "your_type",             # 分发器用这个字段路由
    extra            = {                        # 传给 Agent 构造函数的额外参数
        "model_type": "uitars",                 # 影响坐标解析（uitars / qwen25vl）
        "use_thinking": False,
        "top_p": 0.9,
        "language": "Chinese",
        "max_image_history_length": 5,
        "base_url": "http://host:8000/v1",      # vLLM 地址（如适用）
        "api_key": "dummy",
    },
),
```

**关键字段说明：**

| 字段 | 说明 |
|------|------|
| `agent_type` | 分发器路由用；`"closed"` / `"uitars15"` / `"qwen3vl"` / 自定义字符串 |
| `coordinate_system` | 模型的原生坐标系；planner 负责把它转成 SCREEN_PIXEL |
| `extra` | 字典原样传给 planner/agent，可放任意自定义参数 |

---

### 步骤 2（vLLM 复用 uitars15 路径时跳过）：在 `planner.py` 新增分发分支

```python
# benchmark/planner.py  →  BenchmarkPlanner.__init__ 里新增 elif

elif profile.agent_type == "your_type":
    from .mm_agent.your_model.your_agent   import YourAgent
    from .mm_agent.your_model.your_planner import YourBenchmarkPlanner

    extra = profile.extra or {}
    your_agent = YourAgent(
        model    = profile.model_id,
        max_tokens = profile.max_tokens,
        temperature= profile.temperature,
        **{k: extra[k] for k in ("top_p", "language", ...) if k in extra},
    )
    self._planner = YourBenchmarkPlanner(
        agent              = your_agent,
        os_name            = os_name,
        node_id            = node_id,
        local_benchmark_dir= local_benchmark_dir,
    )
```

---

### 步骤 3：整理原始 Agent 代码（`your_agent.py`）

> **原则：尽量少改原始模型代码**

参考 `uitars15.py` vs `uitars15_original.py` 的清理思路：

| 保留 | 删除 |
|------|------|
| 解析函数（坐标解析、action 字符串解析） | pyautogui 代码生成（benchmark 不用） |
| Agent 类（history 管理、推理调用） | 手机/mobile 专用 prompt |
| Prompt 模板（desktop 部分） | 与 benchmark 无关的 platform 判断 |
| 终止词常量（FINISH/WAIT/FAIL） | 冗余 import（requests 等） |

**核心保留：**
- `parse_action_to_structure_output()`（或等效的输出解析函数）— Planner 会直接 import 它
- `YourAgent` 类，含 `predict(instruction, obs) → (raw_prediction, action_list)`
- `reset()` 方法，清空多轮历史

**推理调用：** 用 `call_vllm_sync`（已有）而不是 `requests.post`：

```python
# your_agent.py 里的推理
from useit_ai_run.llm_utils.unified_client import call_vllm_sync

response = call_vllm_sync(
    messages  = messages,        # OpenAI-format list（支持 image_url 多模态）
    model     = self.model,
    base_url  = self._base_url,  # vLLM 地址 或 API base
    api_key   = self._api_key,
    max_tokens= self.max_tokens,
    top_p     = self.top_p,
    temperature= self.temperature,
    # Doubao thinking 参数（vLLM 不支持，需判断）：
    # **（{"thinking": {"type": "enabled"}} if use_doubao_thinking else {}）
)
```

---

### 步骤 4：实现 `your_planner.py`（适配层）

这是主要工作所在。结构分三块：**前处理 → 调 agent → 后处理**。

#### 4.1 文件位置

```
benchmark/mm_agent/your_model/
    __init__.py          # 空文件
    your_agent.py        # 整理后的原始 agent 代码（步骤 3）
    your_planner.py      # 适配层（本节）
```

#### 4.2 完整接口模板

```python
"""
YourBenchmarkPlanner

Pre-processing
--------------
- 读取截图 bytes，检测 PNG 格式，提取 img_w / img_h
- 从 local_benchmark_dir 加载历史（如模型需要多轮历史）
- 构建 instruction 字符串 → 传给 agent.predict()

Post-processing
---------------
- 调用 parse_action_to_structure_output()（或自定义解析）
- 把解析结果转成 SCREEN_PIXEL 坐标
- 映射 action_type 名称到我们自己的名称
- 包装为 UnifiedPlannerOutput
"""

import asyncio, base64, json, os, struct
from typing import Any, AsyncGenerator, Dict, List, Optional

from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    get_screen_resolution,
)
from .your_agent import YourAgent, parse_action_to_structure_output  # 按需 import

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="YourBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("YourBenchmarkPlanner")


# ── 按键别名映射（VLM 输出 → Local Engine keyboard.py SPECIAL_KEYS）────────────
# Local Engine 只认识：win/windows/cmd, ctrl/control, alt, shift, enter/return,
# esc/escape, tab, space, backspace, delete/del, home, end, pageup, pagedown,
# up, down, left, right, f1-f12, capslock, numlock, printscreen, insert。
# UITars/Qwen 系模型可能输出 "meta"/"super" 代表 Windows 键，需要转换。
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
    return _KEY_ALIAS_MAP.get(k.lower(), k.lower())


# ── 你的模型 action_type 到我们 action_type 的映射 ────────────────────────────
_YOUR_TYPE_MAP: Dict[str, str] = {
    "click":        "click",
    "left_double":  "double_click",
    "right_single": "right_click",
    "hover":        "move",
    "drag":         "drag",
    "scroll":       "scroll",
    "type":         "type",
    "hotkey":       "hotkey",
    "press":        "key",
    "finished":     "stop",
    "wait":         "wait",
    # ... 补充你的模型特有的 action type
}


class YourBenchmarkPlanner:

    def __init__(
        self,
        agent: YourAgent,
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
        """每个任务开始前调用，清空 agent 内部历史。"""
        self.agent.reset()

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── 多步历史持久化（本地磁盘）────────────────────────────────────────────
    # benchmark 每步是独立 HTTP 请求，agent 的 in-memory history 在两步间会丢失。
    # 把历史序列化到 local_benchmark_dir（由 handler_v2 从 workflow_dir 计算得出）。

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """
        从本地磁盘恢复 agent 历史。
        返回当前已有步数（由 images/ 子目录中的 PNG 数量决定）。
        出错时重置 agent 并返回 0。
        """
        json_path = os.path.join(self._local_benchmark_dir, "your_model_history.json")
        if not os.path.exists(json_path):
            self.agent.reset()
            return 0
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"Failed to read history JSON: {exc}")
            self.agent.reset()
            return 0

        # 恢复 agent 的内部状态（根据你的 agent 实际字段调整）
        self.agent.history_responses = history.get("history_responses", [])
        self.agent.thoughts          = history.get("thoughts", [])
        self.agent.actions           = history.get("actions", [])

        # 以 images/ 目录中的文件数为权威步数
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        image_files = sorted(
            f for f in os.listdir(images_dir) if f.lower().endswith(".png")
        ) if os.path.exists(images_dir) else []
        step_count = len(image_files)

        # 将最近 history_n 张图加载回 agent
        loaded: List[str] = []
        for fname in image_files[-self.agent.history_n:]:
            try:
                with open(os.path.join(images_dir, fname), "rb") as f:
                    loaded.append(base64.b64encode(f.read()).decode("utf-8"))
            except Exception:
                pass
        self.agent.history_images = loaded

        _logger.info(
            f"Loaded local history: step_count={step_count}, "
            f"responses={len(self.agent.history_responses)}, images={len(loaded)}"
        )
        return step_count

    def _save_history_local(self, screenshot_bytes: bytes, step_count: int) -> None:
        """
        把当前截图存入 images/，并将 agent 历史序列化为 JSON。
        screenshot_bytes 必须是 PNG 格式（plan() 里转换好后再传入）。
        step_count 是本步骤开始前的已有步数（_load_history_local 的返回值）。
        """
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        with open(os.path.join(images_dir, f"image_{new_step:03d}.png"), "wb") as f:
            f.write(screenshot_bytes)

        history_dict = {
            "step_count":       new_step,
            "history_responses": self.agent.history_responses,
            "thoughts":         self.agent.thoughts,
            "actions":          self.agent.actions,
            "history_image_keys": [
                os.path.join(images_dir, f"image_{i:03d}.png")
                for i in range(1, new_step + 1)
            ],
        }
        json_path = os.path.join(self._local_benchmark_dir, "your_model_history.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

    # ── 核心 plan() ───────────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps=None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir=None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:

        if not os.path.exists(screenshot_path):
            raise ValueError(f"Screenshot not found: {screenshot_path}")

        # 1. 加载历史
        loop = asyncio.get_event_loop()
        if self._local_enabled:
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        # 2. 读取截图，提取尺寸，统一为 PNG
        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        _PNG_SIG = b'\x89PNG\r\n\x1a\n'
        img_w, img_h = 1920, 1080  # 安全默认值
        try:
            import io as _io
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
                img_w, img_h = _img.size
                if screenshot_bytes[:8] != _PNG_SIG:
                    buf = _io.BytesIO()
                    _img.convert("RGB").save(buf, format="PNG")
                    screenshot_bytes = buf.getvalue()
        except ImportError:
            if screenshot_bytes[:8] == _PNG_SIG:
                try:
                    img_w = struct.unpack(">I", screenshot_bytes[16:20])[0]
                    img_h = struct.unpack(">I", screenshot_bytes[20:24])[0]
                except Exception:
                    pass
        except Exception as exc:
            _logger.warning(f"Failed to detect image dimensions: {exc}")

        # 3. 构建 instruction，调 agent
        instruction = self._build_instruction(task_description, milestone_objective, knowledge_context)
        obs = {"screenshot": screenshot_bytes}

        prediction, actions = await loop.run_in_executor(
            None, self.agent.predict, instruction, obs
        )

        # 4. 保存历史
        if self._local_enabled:
            try:
                await loop.run_in_executor(
                    None, self._save_history_local, screenshot_bytes, step_count
                )
            except Exception as exc:
                _logger.warning(f"Local history save failed: {exc}")

        return self._to_unified_output(prediction, actions, img_w, img_h)

    # ── 流式接口（非流式模型的固定写法）─────────────────────────────────────

    async def plan_streaming(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps=None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir=None,
        attached_files_content: str = "",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        yield {"type": "status", "content": "YourModel planning...", "mode": "your_model"}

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
        yield PlanCompleteEvent(planner_output=output.to_planner_output()).to_dict()
        yield UnifiedCompleteEvent(unified_output=output, token_usage={}).to_dict()

    # ── 辅助方法 ─────────────────────────────────────────────────────────────

    def _build_instruction(
        self, task_description: str, milestone_objective: str, knowledge_context: str
    ) -> str:
        parts = []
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
        img_w: int,
        img_h: int,
    ) -> UnifiedPlannerOutput:
        """
        后处理：把 agent.predict() 的返回值转换为 UnifiedPlannerOutput。
        坐标必须转为 SCREEN_PIXEL。
        """
        thought = self._extract_thought(prediction)
        screen_w, screen_h = get_screen_resolution()

        # ── 终止状态处理 ──────────────────────────────────────────────────────
        if not actions or actions == ["FAIL"]:
            return UnifiedPlannerOutput(
                observation="", reasoning=thought or (prediction or ""),
                next_action_description="Agent failed",
                is_milestone_completed=False,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )
        if actions == ["DONE"]:
            return UnifiedPlannerOutput(
                observation="", reasoning=thought or (prediction or ""),
                next_action_description="Task completed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )
        if actions == ["WAIT"]:
            return UnifiedPlannerOutput(
                observation="", reasoning=thought or (prediction or ""),
                next_action_description="Waiting",
                is_milestone_completed=False,
                actions=[{"action_type": "wait", "duration_ms": 5000}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # ── 普通 action：解析坐标，转成 SCREEN_PIXEL ──────────────────────────
        device_action_dicts: List[Dict[str, Any]] = []
        try:
            parsed_list = parse_action_to_structure_output(
                prediction,
                self.agent.action_parse_res_factor,  # 通常 1000
                img_h, img_w,
                self.agent.model_type,               # "uitars" / "qwen25vl"
            )
            for pa in parsed_list:
                d = self._convert_action(pa, screen_w, screen_h)
                if d:
                    device_action_dicts.append(d)
        except Exception as exc:
            _logger.warning(f"Failed to parse structured output: {exc}")

        if not device_action_dicts:
            device_action_dicts = [{"action_type": "stop"}]

        action_desc = (actions[0].splitlines()[0][:120] if isinstance(actions[0], str) else "")

        return UnifiedPlannerOutput(
            observation="", reasoning=thought or (prediction or ""),
            next_action_description=action_desc,
            is_milestone_completed=False,
            actions=device_action_dicts,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )

    def _extract_thought(self, prediction: Optional[str]) -> str:
        """从原始输出里提取 Thought / <think> 内容。"""
        if not prediction:
            return ""
        import re
        m = re.search(r"<think>(.*?)</think>", prediction, re.DOTALL)
        if m:
            return m.group(1).strip()
        m = re.search(r"Thought:\s*(.+?)(?=\nAction:|$)", prediction, re.DOTALL)
        if m:
            return m.group(1).strip()
        return prediction.strip()

    def _convert_action(
        self, action_instance: Dict[str, Any], screen_w: int, screen_h: int
    ) -> Optional[Dict[str, Any]]:
        """
        把 parse_action_to_structure_output() 的单条结果转换为
        DeviceAction-compatible dict（SCREEN_PIXEL 坐标）。

        action_inputs 里的 start_box / end_box 已是 0–1 相对值
        （uitars15.py 的 parse_action_to_structure_output 把 /factor 后的相对值存进去）。
        """
        action_type = action_instance.get("action_type", "")
        action_inputs = action_instance.get("action_inputs", {})
        mapped = _YOUR_TYPE_MAP.get(action_type, action_type)
        result: Dict[str, Any] = {"action_type": mapped}

        # 坐标
        start_box = action_inputs.get("start_box")
        if start_box:
            pt = self._box_to_screen_px(str(start_box), screen_w, screen_h)
            if pt:
                result.update(pt)   # {"x": int, "y": int}

        end_box = action_inputs.get("end_box")
        if end_box and mapped == "drag":
            pt = self._box_to_screen_px(str(end_box), screen_w, screen_h)
            if pt:
                result["end_x"] = pt["x"]
                result["end_y"] = pt["y"]

        # scroll 方向
        if mapped == "scroll":
            direction = str(action_inputs.get("direction", "")).lower()
            if "up" in direction:    result["scroll_y"] = -5
            elif "down" in direction: result["scroll_y"] = 5
            elif "left" in direction: result["scroll_x"] = -5
            elif "right" in direction:result["scroll_x"] = 5

        # text / key
        if action_type == "type":
            result["text"] = action_inputs.get("content", "")
        if action_type == "hotkey":
            hotkey = action_inputs.get("key", action_inputs.get("hotkey", ""))
            raw_keys = hotkey.split() if hotkey else []
            result["keys"] = [_normalize_key(k) for k in raw_keys]  # "meta" → "win" 等
        if action_type in ("press", "keydown", "release", "keyup"):
            raw_key = action_inputs.get("key", "")
            result["key"] = _normalize_key(raw_key) if raw_key else raw_key

        return result

    @staticmethod
    def _box_to_screen_px(
        box_str: str, screen_w: int, screen_h: int
    ) -> Optional[Dict[str, int]]:
        """把 '[x1, y1, x2, y2]'（0–1 相对值）转为屏幕像素中心点。"""
        try:
            vals = eval(box_str)
            if len(vals) == 4:
                x1, y1, x2, y2 = vals
            elif len(vals) == 2:
                x1, y1 = vals; x2, y2 = x1, y1
            else:
                return None
            return {"x": int(((x1 + x2) / 2) * screen_w),
                    "y": int(((y1 + y2) / 2) * screen_h)}
        except Exception:
            return None
```

---

## 5. vLLM 自部署：只改 `model_profiles.py`（无需新建 Planner）

若你的模型：
- 输出格式与 UITars 相同（`<point>x y</point>` 或 pyautogui 格式）
- 通过 OpenAI-compatible vLLM 部署

则 **直接复用 `uitars15` 路径**，只在 `model_profiles.py` 注册：

```python
"my-vllm-model": ModelProfile(
    name        = "MyModel (vLLM)",
    model_id    = "org/my-model-name",   # 必须与 vLLM --served-model-name 一致
    prompt_family = "uitars15",
    coordinate_system = CoordinateSystem.NORMALIZED_1000,
    max_tokens  = 8192,
    temperature = 0.0,
    agent_type  = "uitars15",            # 复用，无需新建 Planner
    extra       = {
        "model_type":              "qwen25vl",  # Qwen2.5-VL 系用 qwen25vl；UITars 1.0/Qwen2-VL 系用 uitars
        "use_thinking":            False,     # vLLM 不支持 Doubao thinking 参数
        "top_p":                   0.9,
        "language":                "Chinese",
        "max_image_history_length": 5,
        "base_url": "http://host:9000/v1",   # vLLM 服务地址
        "api_key":  "dummy",
    },
),
```

也可放到 `hard_code.yaml`（格式见下节），避免改 Python 代码。

> **`model_type` 影响 `parse_action_to_structure_output()` 的坐标解析：**
> - `"uitars"` / `"qwen2vl"`：坐标是 0–1000 归一化，除以 `factor`（=1000）得 0–1 相对值 → 适用于 UITars 1.0（Qwen2-VL 训练）
> - `"qwen25vl"`：坐标是绝对图像像素，除以 `smart_resize(img_h, img_w)` 后的尺寸得 0–1 相对值 → **适用于 UITars 1.5（Qwen2.5-VL 训练）**；其他 Qwen2.5-VL 衍生模型需自行验证坐标格式
>
> ⚠️ **常见错误**：UITars 1.5 / vLLM 部署的 Qwen2.5-VL 系模型输出的是绝对像素（如 `x=1280`），若错误设置 `model_type: uitars`，除以 1000 后得到 `1.28`，坐标越界失效。必须使用 `model_type: qwen25vl`。

---

## 6. `hard_code.yaml` 配置方式（机器本地覆盖，不改代码）

`hard_code.yaml` 在服务启动时自动加载，可覆盖 `PROFILE_REGISTRY` 中的同名条目，适合：
- 自部署 vLLM 的机器（把模型地址写在 yaml，不提交 Git）
- 快速切换 `active_model` 默认值而无需改代码

```yaml
# benchmark/hard_code.yaml

active_model: uitars1.5   # node 未填 model_name 时的默认模型

models:
  uitars1.5:
    agent_type: uitars15
    model_id: /data/models/UI-TARS-1.5-7B/snapshots/xxx   # vLLM 加载的本地路径
    max_tokens: 20000
    temperature: 0.0
    extra:
      model_type: qwen25vl   # UITars 1.5 基于 Qwen2.5-VL，输出绝对像素坐标，必须用 qwen25vl
      use_thinking: false
      top_p: 0.9
      language: Chinese
      max_image_history_length: 5
      base_url: http://127.0.0.1:9000/v1
      api_key: dummy

  qwen3vl-8b:
    agent_type: uitars15   # 也可复用 uitars15 路径
    model_id: Qwen/Qwen3-VL-8B-Instruct
    max_tokens: 20000
    temperature: 0.0
    extra:
      model_type: qwen25vl   # 走 uitars15 路径时需指定；Qwen3-VL 若改用 qwen3vl agent_type 则此字段无效
      use_thinking: false
      top_p: 0.9
      language: Chinese
      max_image_history_length: 5
      base_url: http://127.0.0.1:9000/v1
      api_key: dummy
```

`model_profiles.py` 里的 `_load_hardcode_yaml()` 在模块导入时自动执行。

---

## 7. Action 格式参考（输出给 Local Engine）

`actions` 列表里每个 dict 是 DeviceAction 格式：

| action_type | 必填字段 | 可选字段 |
|-------------|---------|---------|
| `click` | `x`, `y` | — |
| `double_click` | `x`, `y` | — |
| `right_click` | `x`, `y` | — |
| `move` | `x`, `y` | — |
| `drag` | `x`, `y`, `end_x`, `end_y` | `speed` |
| `scroll` | `x`, `y` | `scroll_x`, `scroll_y`（正=down/right，负=up/left，单位格数） |
| `type` | `text` | — |
| `key` | `key` | — |
| `hotkey` | `keys` (list) | — |
| `key_down` | `key` | — |
| `key_up` | `key` | — |
| `wait` | — | `duration_ms` |
| `stop` | — | — |

所有坐标均为**屏幕像素**（不是相对值）。

### 7.1 `hotkey` 按键名称规范

Local Engine `keyboard.py` 的 `SPECIAL_KEYS` 只识别固定名称。VLM 可能输出不同别名，**Planner 层必须做归一化**（见 `uitars15_planner.py` 中的 `_KEY_ALIAS_MAP` / `_normalize_key`）：

| VLM 输出 | Local Engine 需要 | 说明 |
|---------|-----------------|------|
| `meta` | `win` | UITars / Qwen 系模型用 meta 表示 Windows/Cmd 键 |
| `super` | `win` | Linux 风格叫法 |
| `command` | `win` | macOS 风格叫法 |
| `ctrl_l` / `ctrl_r` | `ctrl` | 左/右 Ctrl |
| `alt_l` / `alt_r` | `alt` | 左/右 Alt |
| `shift_l` / `shift_r` | `shift` | 左/右 Shift |
| `return` | `enter` | — |
| `del` | `delete` | — |
| `esc` | `escape` | — |

实现方式：在 `your_planner.py` 里照搬 `_KEY_ALIAS_MAP` + `_normalize_key`，并在处理 `hotkey` 和 `press`/`keydown`/`keyup` 时调用它。

---

## 8. Benchmark 终止机制：stop / finish → Milestone Completed

### 8.1 问题背景

Benchmark 模式下，模型通过 agent 的 `predict()` 返回终止信号。不同信号在 `_to_unified_output()` 里被映射为不同的 `UnifiedPlannerOutput`：

| `predict()` 返回 | `is_milestone_completed` | `action_type` | 说明 |
|-----------------|--------------------------|----------------|------|
| `["DONE"]` | **`True`** | `stop` | 模型明确宣告任务完成 |
| `["FAIL"]` | `False` | `stop` | 推理/解析失败，兜底终止 |
| `["WAIT"]` | `False` | `wait` | 模型要求等待后重试 |
| 普通 action，但解析后为空 | `False` | `stop` | 解析失败兜底 |

问题在于 **FAIL** 和 **解析失败兜底** 两种情况：`is_milestone_completed=False` 但 action 已经是 `stop`。上层 `useit_loop_async_langchain.py` 读取 `handler_result["is_node_completed"]` 来判断是否推进流程，`False` 意味着循环不会退出，下一步继续调用 `predict()`。由于 UITarsAgent 内部的 `observations / actions / thoughts` 数组在终止路径里可能出现长度不一致（`thoughts` 只在非空时追加），再次调用时会触发：

```
AssertionError: history arrays length mismatch
```

进而被外层捕获，发出 `cua_end status=error`。

### 8.2 修复：handler_v2.py Step 7 的 Benchmark Stop 处理

`handler_v2.py` 在 Step 7 处理最终结果时，对 benchmark 模式加了专项检查：

```python
# Benchmark 模式：stop 动作视为 milestone completed
# 避免因 is_milestone_completed=False 的 stop 导致循环无法退出
if is_benchmark and not is_completed:
    has_stop = any(a.get("type") == "stop" for a in actions_dicts)
    if has_stop:
        logger.logger.info(
            "[GUINodeHandlerV2] Benchmark 模式：检测到 stop 动作，强制设置 is_completed=True"
        )
        is_completed = True
        if agent_step.planner_output:
            agent_step.planner_output.is_milestone_completed = True
```

**效果：** 不论 stop 是来自 DONE（已自带 `is_milestone_completed=True`）还是 FAIL / 解析兜底（原本 `False`），只要 action 是 `stop`，节点都被标记为完成，循环正常退出，不会再次调用 `predict()`。

### 8.3 对新接入模型的影响

实现 `_to_unified_output()` 时，**不需要**对 FAIL / 兜底情况强行设置 `is_milestone_completed=True`，保持与 `uitars15_planner.py` 相同的惯例即可：

```python
# ✅ 推荐写法（与 uitars15_planner.py 一致）
if not actions or actions == ["FAIL"]:
    return UnifiedPlannerOutput(
        ...,
        is_milestone_completed=False,   # ← 保持 False，handler_v2 会兜底处理
        actions=[{"action_type": "stop"}],
        ...
    )
if actions == ["DONE"]:
    return UnifiedPlannerOutput(
        ...,
        is_milestone_completed=True,    # ← 真正完成时才 True
        actions=[{"action_type": "stop"}],
        ...
    )
```

`handler_v2.py` 保证：只要输出了 `stop` 动作，节点一定会结束，不会陷入死循环。

### 8.4 Checklist 补充

- [ ] `_to_unified_output()` 中 DONE 返回 `is_milestone_completed=True`，其余终止（FAIL/空动作）返回 `is_milestone_completed=False` + `action_type="stop"`
- [ ] **不要**在 FAIL / 解析失败路径里把 `is_milestone_completed` 设为 `True`（语义不准确，handler_v2 的兜底已覆盖终止逻辑）

---

## 9. 接入检查清单

### 通用（所有路径）
- [ ] `model_profiles.py` 已添加 `PROFILE_REGISTRY` 条目
- [ ] `agent_type`、`coordinate_system`、`max_tokens` 已正确填写
- [ ] 在前端 benchmark node 的 `model_name` 字段填写与 PROFILE_REGISTRY key 完全一致的字符串

### 复用 `uitars15` 路径（vLLM 自部署）
- [ ] `agent_type = "uitars15"`
- [ ] `extra["base_url"]` 已填写 vLLM 服务地址
- [ ] `extra["api_key"]` 已填写（通常 `"dummy"`）
- [ ] `extra["use_thinking"] = false`（vLLM 不支持 Doubao thinking API 参数）
- [ ] `extra["model_type"]` 与模型坐标格式匹配：UITars 1.0 / Qwen2-VL 系 → `"uitars"`；**UITars 1.5 → `"qwen25vl"`**（错填 `"uitars"` 会导致坐标 >1，完全失效）；注意 `model_type` 仅在 `uitars15` pipeline 内有效，Qwen3-VL 走 `qwen3vl` agent_type 时此字段不适用
- [ ] vLLM 服务已启动，`curl {base_url}/models` 返回的 `id` 与 `model_id` 一致

### `closed` 路径（Gemini / GPT / Claude）
- [ ] `agent_type = "closed"`，`prompt_family` 已设置
- [ ] `benchmark/prompts/{prompt_family}/system.txt` 已创建（含 `{os_name}`）
- [ ] `benchmark/prompts/{prompt_family}/user.txt` 已创建（含所有必填变量）
- [ ] 相应 API Key 环境变量已设置（`GOOGLE_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`）
- [ ] `coordinate_system` 与 prompt 描述坐标格式一致

### 自定义 Planner（新增 agent_type）
- [ ] `benchmark/planner.py` 已新增 `elif` 分支
- [ ] `mm_agent/your_model/__init__.py` 已创建（空文件）
- [ ] `your_agent.py` 实现了 `predict(instruction, obs) → (raw_prediction, action_list)` 和 `reset()`
- [ ] `your_planner.py` 实现了 `plan()` 和 `plan_streaming()`
- [ ] `_to_unified_output()` 输出坐标为 SCREEN_PIXEL，`coordinate_system=CoordinateSystem.SCREEN_PIXEL`
- [ ] `hotkey` / `press` 等按键名称经过 `_normalize_key()` 归一化（`"meta"` → `"win"` 等，见 7.1 节）
- [ ] 多步历史通过 `_load_history_local()` / `_save_history_local()` 持久化到磁盘
- [ ] `reset()` 和 `set_node_id()` 已实现
- [ ] `history.json` 文件名与其他模型不冲突（使用 `your_model_history.json`）
