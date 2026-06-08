"""
BenchmarkPlanner — dispatcher / controller

Acts as the single entry point for all benchmark-mode planning, regardless of the
underlying model family.  agent.py imports and instantiates only this class:

    from .benchmark.planner import BenchmarkPlanner
    planner = BenchmarkPlanner(model=..., api_keys=..., profile=..., ...)

Dispatch logic (driven by ModelProfile.agent_type):
    "uitars15"    → UITarsBenchmarkPlanner  (Seed1.5-VL / Doubao via direct HTTP)
    "qwen3vl"     → Qwen3VLBenchmarkPlanner
    "claude46opus" → Claude4OpusBenchmarkPlanner
    "evocua"      → EvoCUABenchmarkPlanner
    "kimi"        → KimiBenchmarkPlanner  (Kimi K2.5/K2.6, pyautogui code output)

Public interface mirrors UnifiedAutonomousPlanner so agent.py / handler_v2.py
need zero changes.
"""

from __future__ import annotations

from typing import Any, AsyncGenerator, Dict, List, Optional

# Per-mm_agent imports are done lazily inside the constructor below so that
# missing optional SDKs (dashscope, anthropic, google-genai, …) do not break
# the dispatcher itself. Each branch only imports what it needs.
from .model_profiles import ModelProfile
from ..models import UnifiedPlannerOutput


class BenchmarkPlanner:
    """
    Dispatcher that creates and delegates to the right per-model planner.

    Constructor signature is intentionally identical to the previous
    BenchmarkPlanner so agent.py requires no modification.
    """

    def __init__(
        self,
        model: str,
        api_keys: Optional[Dict[str, str]],
        profile: ModelProfile,
        os_name: str = "Windows",
        screen_max_side: int = 1024,
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.profile = profile
        self.node_id = node_id

        if profile.agent_type == "uitars15":
            from .mm_agent.uitars15.uitars15_planner import UITarsBenchmarkPlanner
            from .mm_agent.uitars15.uitars15 import UITarsAgent

            extra = profile.extra or {}

            # base_url priority: explicit override > profile.extra > env var (UITarsAgent._inference fallback)
            final_base_url = base_url or extra.get("base_url") or None
            final_api_key = api_key or extra.get("api_key") or None

            uitars_agent = UITarsAgent(
                model=profile.model_id,   # 使用 profile 中的真实 API 模型 ID（不是前端别名）
                model_type=extra.get("model_type", "qwen25vl"),
                max_tokens=profile.max_tokens,
                top_p=extra.get("top_p", 0.9),
                temperature=profile.temperature,
                max_trajectory_length=None,
                max_image_history_length=extra.get("max_image_history_length", 5),
                use_thinking=extra.get("use_thinking", True),
                language=extra.get("language", "Chinese"),
                base_url=final_base_url,
                api_key=final_api_key,
            )
            self._planner = UITarsBenchmarkPlanner(
                agent=uitars_agent,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
            )

        elif profile.agent_type == "qwen3vl":
            from .mm_agent.qwen3vl_agent.qwen3vl_planner import Qwen3VLBenchmarkPlanner
            from .mm_agent.qwen3vl_agent.qwen3vl_agent import Qwen3VLAgent

            extra = profile.extra or {}

            # base_url priority: explicit override > profile.extra > env var (Qwen3VLAgent._call_llm_openai fallback)
            final_base_url = base_url or extra.get("base_url") or None
            final_api_key = api_key or extra.get("api_key") or None

            qwen3vl_agent = Qwen3VLAgent(
                model=profile.model_id,   # 使用 profile 中的真实 API 模型 ID（不是前端别名）
                max_tokens=profile.max_tokens,
                top_p=extra.get("top_p", 0.9),
                temperature=profile.temperature,
                coordinate_type=extra.get("coordinate_type", "relative"),
                api_backend=extra.get("api_backend", "dashscope"),
                history_n=extra.get("history_n", 4),
                enable_thinking=extra.get("enable_thinking", False),
                thinking_budget=extra.get("thinking_budget", 32768),
                base_url=final_base_url,
                api_key=final_api_key,
            )
            self._planner = Qwen3VLBenchmarkPlanner(
                agent=qwen3vl_agent,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
            )

        elif profile.agent_type == "claude46opus":
            from .mm_agent.anthropic.claude46opus_planner import Claude4OpusBenchmarkPlanner

            extra = profile.extra or {}
            final_api_key  = api_key  or extra.get("api_key")  or None
            final_base_url = base_url or extra.get("base_url") or None

            self._planner = Claude4OpusBenchmarkPlanner(
                model=profile.model_id,
                api_key=final_api_key,
                base_url=final_base_url,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
                max_tokens=profile.max_tokens,
                only_n_most_recent_images=extra.get("only_n_most_recent_images", 10),
            )

        elif profile.agent_type == "evocua":
            from .mm_agent.evocua.evocua_agent import EvoCUAAgent
            from .mm_agent.evocua.evocua_planner import EvoCUABenchmarkPlanner

            extra = profile.extra or {}
            evocua_agent = EvoCUAAgent(
                model=profile.model_id,
                max_tokens=profile.max_tokens,
                top_p=extra.get("top_p", 0.9),
                temperature=profile.temperature,
                prompt_style=extra.get("prompt_style", "S2"),
                max_history_turns=extra.get("max_history_turns", 4),
                coordinate_type=extra.get("coordinate_type", "relative"),
                resize_factor=extra.get("resize_factor", 32),
                base_url=base_url or extra.get("base_url"),
                api_key=api_key or extra.get("api_key"),
            )
            self._planner = EvoCUABenchmarkPlanner(
                agent=evocua_agent,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
            )

        elif profile.agent_type == "gpt53codex":
            from .mm_agent.gpt_53_codex.gpt_53_codex_agent import GPT53CodexAgent
            from .mm_agent.gpt_53_codex.gpt_53_codex_planner import GPT53CodexBenchmarkPlanner

            extra = profile.extra or {}
            final_base_url = base_url or extra.get("base_url") or None
            final_api_key = api_key or extra.get("api_key") or None

            gpt53_agent = GPT53CodexAgent(
                model=profile.model_id,
                max_tokens=profile.max_tokens,
                top_p=extra.get("top_p", 0.9),
                temperature=profile.temperature,
                history_n=extra.get("history_n", 4),
                base_url=final_base_url,
                api_key=final_api_key,
            )
            self._planner = GPT53CodexBenchmarkPlanner(
                agent=gpt53_agent,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
            )

        elif profile.agent_type == "kimi":
            from .mm_agent.kimi.kimi_agent import KimiAgent
            from .mm_agent.kimi.kimi_planner import KimiBenchmarkPlanner

            extra = profile.extra or {}
            final_api_key = api_key or extra.get("api_key") or None
            final_base_url = base_url or extra.get("base_url") or None

            kimi_agent = KimiAgent(
                model=profile.model_id,
                max_steps=extra.get("max_steps", 150),
                # 含当前帧共 5 张图，与 uitars15(=5)/gpt53codex(history_n=4→5) 等保持一致
                max_image_history_length=extra.get("max_image_history_length", 5),
                platform=extra.get("platform", "ubuntu"),
                max_tokens=profile.max_tokens,
                top_p=extra.get("top_p", 0.95),
                temperature=profile.temperature,
                action_space=extra.get("action_space", "pyautogui"),
                observation_type=extra.get("observation_type", "screenshot"),
                screen_size=tuple(extra.get("screen_size", (1920, 1080))),
                coordinate_type=extra.get("coordinate_type", "relative"),
                password=extra.get("password", "osworld-public-evaluation"),
                thinking=extra.get("thinking", True),
                api_key=final_api_key,
                base_url=final_base_url,
            )
            self._planner = KimiBenchmarkPlanner(
                agent=kimi_agent,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
            )

        elif profile.agent_type == "gemini3flash":
            from .mm_agent.gemini_3_flash.gemini_3_flash_planner import Gemini3FlashBenchmarkPlanner

            extra = profile.extra or {}
            final_base_url = base_url or extra.get("base_url") or None
            final_api_key = api_key or extra.get("api_key") or None

            self._planner = Gemini3FlashBenchmarkPlanner(
                model=profile.model_id,
                api_key=final_api_key,
                base_url=final_base_url,
                os_name=os_name,
                node_id=node_id,
                local_benchmark_dir=local_benchmark_dir,
                max_tokens=profile.max_tokens,
                history_n=extra.get("history_n", 5),
            )

        else:
            raise ValueError(
                f"[BenchmarkPlanner] Unknown agent_type: {profile.agent_type!r}. "
                f"Supported: uitars15, qwen3vl, claude46opus, evocua, gpt53codex, gemini3flash, kimi"
            )

    # ------------------------------------------------------------------ #
    #  Lifecycle helpers (called by agent.py's set_node_id)
    # ------------------------------------------------------------------ #

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id
        self._planner.set_node_id(node_id)

    def reset(self) -> None:
        """Reset agent state (relevant for UITars history; no-op for closed models)."""
        if hasattr(self._planner, "reset"):
            self._planner.reset()

    # ------------------------------------------------------------------ #
    #  plan() / plan_streaming() — pure delegation
    # ------------------------------------------------------------------ #

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: List[str] = None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        return await self._planner.plan(
            screenshot_path=screenshot_path,
            task_description=task_description,
            milestone_objective=milestone_objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
            knowledge_context=knowledge_context,
            log_dir=log_dir,
            attached_files_content=attached_files_content,
        )

    async def plan_streaming(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: List[str] = None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        async for event in self._planner.plan_streaming(
            screenshot_path=screenshot_path,
            task_description=task_description,
            milestone_objective=milestone_objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
            knowledge_context=knowledge_context,
            log_dir=log_dir,
            attached_files_content=attached_files_content,
        ):
            yield event
