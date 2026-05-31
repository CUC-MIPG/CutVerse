"""
Benchmark Model Profiles

每个 LLM 模型在 benchmark 模式下的配置：prompt 家族、坐标系、温度、token 限制等。

启动时自动加载同目录下的 hard_code.yaml（若存在），其中定义的模型会合并进
PROFILE_REGISTRY 并覆盖同名条目。使用 get_active_profile() 获取当前激活模型。
"""

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from ..models import CoordinateSystem

# ── YAML 加载（可选依赖，缺失时静默跳过）────────────────────────────────────
try:
    import yaml as _yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


@dataclass
class ModelProfile:
    """单个模型的 benchmark 配置"""
    name: str                          # 显示名，如 "Gemini 3 Flash"
    model_id: str                      # 实际模型 ID，如 "gemini-3-flash-preview"
    prompt_family: str                 # "gemini" | "openai" | "claude" | "uitars15"
    coordinate_system: CoordinateSystem  # NORMALIZED_1000 | SCREEN_PIXEL
    temperature: float = 0.0
    max_tokens: int = 4096
    screen_max_side: int = 1024
    # dispatcher routing: "closed" (default) | "uitars15"
    agent_type: str = "closed"
    # model-specific extra params (e.g. UITars settings)
    extra: Dict[str, Any] = field(default_factory=dict)


# ==================== Profile 注册表 ====================

PROFILE_REGISTRY: Dict[str, ModelProfile] = {
    # ---------- Gemini 系列 ----------
    "gemini-3-flash-preview": ModelProfile(
        name="Gemini 3 Flash",
        model_id="gemini-3-flash-preview",
        prompt_family="gemini",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
    ),
    "gemini-3-flash-preview-thinking": ModelProfile(
        name="Gemini 3 Flash Thinking",
        model_id="gemini-3-flash-preview-thinking",
        prompt_family="gemini",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=8192,
        temperature=0.0,
        agent_type="gemini3flash",
        extra={
            "history_n": 5,
            "base_url": "https://api.xi-ai.cn/v1",
        },
    ),
    "gemini-2.0-flash": ModelProfile(
        name="Gemini 2.0 Flash",
        model_id="gemini-2.0-flash",
        prompt_family="gemini",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
    ),
    "gemini-2.5-flash-preview-04-17": ModelProfile(
        name="Gemini 2.5 Flash",
        model_id="gemini-2.5-flash-preview-04-17",
        prompt_family="gemini",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
    ),

    # ---------- OpenAI 系列 ----------
    "gpt-5.2": ModelProfile(
        name="GPT-5.2",
        model_id="gpt-5.2",
        prompt_family="openai",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
    ),
    "gpt-4o": ModelProfile(
        name="GPT-4o",
        model_id="gpt-4o",
        prompt_family="openai",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
    ),
    "gpt-4o-mini": ModelProfile(
        name="GPT-4o Mini",
        model_id="gpt-4o-mini",
        prompt_family="openai",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
    ),

    # ---------- UITars 1.5 / Doubao 系列 ----------
    # 前端 node 使用的简写别名
    "uitars1.5": ModelProfile(
        name="UITars 1.5 (Doubao Thinking)",
        model_id="doubao-1-5-thinking-vision-pro-250428",
        prompt_family="uitars15",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
        max_tokens=16000,
        temperature=0.0,
        agent_type="uitars15",
        extra={
            "model_type": "qwen25vl",
            "use_thinking": True,
            "top_p": 0.9,
            "language": "Chinese",
            "max_image_history_length": 5,
        },
    ),
    "doubao-1-5-thinking-vision-pro-250428": ModelProfile(
        name="UITars 1.5 (Doubao Thinking)",
        model_id="doubao-1-5-thinking-vision-pro-250428",
        prompt_family="uitars15",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
        max_tokens=16000,
        temperature=0.0,
        agent_type="uitars15",
        extra={
            "model_type": "qwen25vl",
            "use_thinking": True,
            "top_p": 0.9,
            "language": "Chinese",
            "max_image_history_length": 5,
        },
    ),
    "doubao-1-5-vision-pro-250428": ModelProfile(
        name="UITars 1.5 (Doubao)",
        model_id="doubao-1-5-vision-pro-250428",
        prompt_family="uitars15",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
        max_tokens=8192,
        temperature=0.0,
        agent_type="uitars15",
        extra={
            "model_type": "qwen25vl",
            "use_thinking": False,
            "top_p": 0.9,
            "language": "Chinese",
            "max_image_history_length": 5,
        },
    ),

    # ---------- vLLM 自部署（示例）----------
    # 只需填写 base_url + model_id；api_key 传 "dummy" 即可（大多数 vLLM 不校验）。
    # 实际接入时将 base_url 改为真实服务地址，其余字段按需调整。
    "qwen2-vl-72b-vllm": ModelProfile(
        name="Qwen2-VL-72B (vLLM self-hosted)",
        model_id="Qwen/Qwen2-VL-72B-Instruct",
        prompt_family="uitars15",
        coordinate_system=CoordinateSystem.NORMALIZED_1000,
        max_tokens=8192,
        temperature=0.0,
        agent_type="uitars15",
        extra={
            "model_type": "qwen25vl",
            "use_thinking": False,
            "top_p": 0.9,
            "language": "Chinese",
            "max_image_history_length": 5,
            "base_url": "http://localhost:8000/v1",  # 替换为实际 vLLM 服务地址
            "api_key": "dummy",
        },
    ),

    # ---------- Qwen3-VL 系列 ----------
    # api_backend="dashscope" (默认) 使用阿里云 DashScope SDK；
    # api_backend="openai" 使用 OpenAI 兼容接口（vLLM 自部署时设此值）。
    # base_url / api_key 传 None 时从环境变量读取。
    "qwen3-vl-max": ModelProfile(
        name="Qwen3-VL-Max (DashScope)",
        model_id="qwen3-vl-max",
        prompt_family="qwen3vl",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=32768,
        temperature=0.0,
        agent_type="qwen3vl",
        extra={
            "api_backend": "dashscope",
            "coordinate_type": "relative",
            "history_n": 4,
            "enable_thinking": False,
            "thinking_budget": 32768,
        },
    ),
    "qwen3-vl-max-thinking": ModelProfile(
        name="Qwen3-VL-Max Thinking (DashScope)",
        model_id="qwen3-vl-max",
        prompt_family="qwen3vl",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=32768,
        temperature=0.0,
        agent_type="qwen3vl",
        extra={
            "api_backend": "dashscope",
            "coordinate_type": "relative",
            "history_n": 4,
            "enable_thinking": True,
            "thinking_budget": 32768,
        },
    ),
    # vLLM 自部署 Qwen3-VL 示例（OpenAI 兼容接口）
    "qwen3-vl-72b-vllm": ModelProfile(
        name="Qwen3-VL-72B (vLLM self-hosted)",
        model_id="Qwen/Qwen3-VL-72B-Instruct",
        prompt_family="qwen3vl",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=32768,
        temperature=0.0,
        agent_type="qwen3vl",
        extra={
            "api_backend": "openai",
            "coordinate_type": "relative",
            "history_n": 4,
            "enable_thinking": False,
            "thinking_budget": 32768,
            "base_url": "http://localhost:8000/v1",  # 替换为实际 vLLM 服务地址
            "api_key": "dummy",
        },
    ),

    # ---------- EvoCUA 系列 ----------
    "evocua-s2": ModelProfile(
        name="EvoCUA-S2",
        model_id="EvoCUA-S2",
        prompt_family="evocua",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        temperature=0.0,
        max_tokens=32768,
        agent_type="evocua",
        extra={
            "prompt_style": "S2",
            "coordinate_type": "relative",
            "resize_factor": 32,
            "max_history_turns": 4,
            "top_p": 0.9,
            "base_url": "http://127.0.0.1:9000/v1",
            "api_key": "dummy",
        },
    ),

    # ---------- Kimi 系列 (Moonshot AI) ----------
    # Kimi 输出 pyautogui 代码，由 KimiBenchmarkPlanner 解析为统一 action space。
    # API key 从环境变量 KIMI_API_KEY 读取（kimi_agent.call_llm 内部硬编码 endpoint）。
    #
    # 公平性说明（与其它 benchmark agent 对齐）：
    #   - 图像历史：kimi_agent 内部「总图数 = max_image_history_length（含当前帧）」。
    #     设为 5 → 4 张历史 + 1 张当前 = 共 5 张，与 uitars15(max_image_history_length=5)
    #     及 gpt53codex/qwen3vl(history_n=4 → 5 张) 完全一致。
    #   - temperature=0.0：与其它 agent 一致，保证可复现/公平（kimi 官方 hosted endpoint
    #     若锁定 temperature=1，请改走自部署，自部署同样用 0）。
    #
    # 评测主力为 K2.6（kimi-k2.6）。
    "kimi-k2.6": ModelProfile(
        name="Kimi K2.6",
        model_id="kimi-k2.6",
        prompt_family="kimi",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=4096,
        temperature=0.0,
        agent_type="kimi",
        extra={
            "max_image_history_length": 5,   # 含当前帧共 5 张，与其它 agent 一致
            "coordinate_type": "relative",
            "thinking": True,
            "platform": "ubuntu",
            "top_p": 0.95,
            "screen_size": (1920, 1080),
            "max_steps": 150,
        },
    ),
    "kimi-k2.5": ModelProfile(
        name="Kimi K2.5",
        model_id="kimi-k2.5",
        prompt_family="kimi",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        max_tokens=4096,
        temperature=0.0,
        agent_type="kimi",
        extra={
            "max_image_history_length": 5,   # 含当前帧共 5 张，与其它 agent 一致
            "coordinate_type": "relative",
            "thinking": True,
            "platform": "ubuntu",
            "top_p": 0.95,
            "screen_size": (1920, 1080),
            "max_steps": 150,
        },
    ),

    # ---------- Claude 系列 ----------
    "claude-sonnet-4-5-20250929": ModelProfile(
        name="Claude Sonnet 4.5",
        model_id="claude-sonnet-4-5-20250929",
        prompt_family="claude",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
    ),
    "claude-opus-4-6": ModelProfile(
        name="Claude Opus 4.6",
        model_id="claude-opus-4-6",
        prompt_family="claude",
        coordinate_system=CoordinateSystem.SCREEN_PIXEL,
    ),
}

# 默认 profile（找不到精确匹配时的 fallback）
_DEFAULT_PROFILE = ModelProfile(
    name="Default",
    model_id="unknown",
    prompt_family="openai",
    coordinate_system=CoordinateSystem.SCREEN_PIXEL,
)


def _coord_system_from_str(s: str) -> CoordinateSystem:
    """将 YAML 中的字符串转换为 CoordinateSystem 枚举。"""
    s = str(s).upper()
    if "1000" in s or "NORMALIZED" in s:
        return CoordinateSystem.NORMALIZED_1000
    return CoordinateSystem.SCREEN_PIXEL


def _agent_type_to_prompt_family(agent_type: str) -> str:
    return {
        "uitars15":    "uitars15",
        "qwen3vl":     "qwen3vl",
        "gpt53codex":  "openai",
        "gemini3flash": "gemini",
        "kimi":        "kimi",
        "closed":      "openai",
    }.get(agent_type, "openai")


def _profile_from_yaml_entry(key: str, cfg: Dict[str, Any]) -> ModelProfile:
    """将 hard_code.yaml 中的一条 model 配置转换为 ModelProfile。"""
    agent_type = cfg.get("agent_type", "closed")
    extra = cfg.get("extra", {}) or {}
    coord_str = cfg.get("coordinate_system", "")
    if coord_str:
        coord = _coord_system_from_str(coord_str)
    elif agent_type == "uitars15":
        coord = CoordinateSystem.NORMALIZED_1000
    else:
        coord = CoordinateSystem.SCREEN_PIXEL

    return ModelProfile(
        name=cfg.get("name", key),
        model_id=cfg.get("model_id", key),
        prompt_family=cfg.get("prompt_family") or _agent_type_to_prompt_family(agent_type),
        coordinate_system=coord,
        temperature=float(cfg.get("temperature", 0.0)),
        max_tokens=int(cfg.get("max_tokens", 8192)),
        screen_max_side=int(cfg.get("screen_max_side", 1024)),
        agent_type=agent_type,
        extra=extra,
    )


# ── 加载 hard_code.yaml ───────────────────────────────────────────────────────

_HARDCODE_PATH = os.path.join(os.path.dirname(__file__), "hard_code.yaml")
_active_model_key: Optional[str] = None


def _load_hardcode_yaml() -> None:
    """
    加载 hard_code.yaml，将其中的 models 合并进 PROFILE_REGISTRY（覆盖同名条目），
    并设置全局 _active_model_key。
    静默处理所有错误（文件不存在、YAML 缺失、格式错误）。
    """
    global _active_model_key
    if not _YAML_AVAILABLE:
        return
    if not os.path.exists(_HARDCODE_PATH):
        return
    try:
        with open(_HARDCODE_PATH, "r", encoding="utf-8") as f:
            data = _yaml.safe_load(f)
        if not isinstance(data, dict):
            return

        _active_model_key = data.get("active_model") or None

        models_cfg: Dict[str, Any] = data.get("models") or {}
        for key, cfg in models_cfg.items():
            if not isinstance(cfg, dict):
                continue
            try:
                PROFILE_REGISTRY[key] = _profile_from_yaml_entry(key, cfg)
            except Exception:
                pass  # 单条出错不影响其他条目
    except Exception:
        pass  # 任何错误都不应阻止服务启动


_load_hardcode_yaml()


def get_active_profile() -> Optional[ModelProfile]:
    """
    返回 hard_code.yaml 中 active_model 指定的 ModelProfile。
    若 YAML 未配置或 key 不存在，返回 None。
    """
    if _active_model_key and _active_model_key in PROFILE_REGISTRY:
        return PROFILE_REGISTRY[_active_model_key]
    return None


def get_active_model_name() -> Optional[str]:
    """返回 hard_code.yaml 中 active_model 对应的 model_id，供上游传给 BenchmarkPlanner。"""
    profile = get_active_profile()
    return profile.model_id if profile else None


def get_profile(model_name: str) -> ModelProfile:
    """
    根据 model 名字匹配 profile。

    匹配优先级：
    1. 精确匹配 PROFILE_REGISTRY key
    2. 关键字模糊匹配（gemini/gpt/claude）
    3. 返回默认 profile
    """
    # 1. 精确匹配 (key)
    if model_name in PROFILE_REGISTRY:
        return PROFILE_REGISTRY[model_name]

    # 1.2. 大小写不敏感匹配 (key)
    _lower = model_name.lower()
    for _key, _prof in PROFILE_REGISTRY.items():
        if _key.lower() == _lower:
            return _prof

    # 1.5. 通过 model_id 反查（当上游传入的是真实模型路径而非注册表 key 时命中）
    for _prof in PROFILE_REGISTRY.values():
        if _prof.model_id == model_name:
            return _prof

    # 2. 关键字模糊匹配
    lower = model_name.lower()
    if "doubao" in lower or "uitars" in lower or "seed" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="uitars15",
            coordinate_system=CoordinateSystem.NORMALIZED_1000,
            agent_type="uitars15",
            extra={
                "model_type": "qwen25vl",
                "use_thinking": "thinking" in lower,
                "top_p": 0.9,
                "language": "Chinese",
                "max_image_history_length": 5,
            },
        )
    if "qwen3" in lower or "qwen3vl" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="qwen3vl",
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            agent_type="qwen3vl",
            extra={
                "api_backend": "dashscope",
                "coordinate_type": "relative",
                "history_n": 4,
                "enable_thinking": "thinking" in lower,
                "thinking_budget": 32768,
            },
        )
    if "kimi" in lower or "moonshot" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="kimi",
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            max_tokens=4096,
            temperature=0.0,
            agent_type="kimi",
            extra={
                "max_image_history_length": 5,   # 含当前帧共 5 张，与其它 agent 一致
                "coordinate_type": "relative",
                "thinking": True,
                "platform": "ubuntu",
                "top_p": 0.95,
                "screen_size": (1920, 1080),
                "max_steps": 150,
            },
        )
    if "gemini" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="gemini",
            coordinate_system=CoordinateSystem.NORMALIZED_1000,
        )
    if "gpt" in lower or "openai" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="openai",
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )
    if "claude" in lower or "anthropic" in lower:
        return ModelProfile(
            name=model_name,
            model_id=model_name,
            prompt_family="claude",
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )

    # 3. 默认
    return ModelProfile(
        name=model_name,
        model_id=model_name,
        prompt_family=_DEFAULT_PROFILE.prompt_family,
        coordinate_system=_DEFAULT_PROFILE.coordinate_system,
    )
