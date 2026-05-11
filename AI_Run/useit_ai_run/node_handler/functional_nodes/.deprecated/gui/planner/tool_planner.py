from typing import Dict, List, Optional, Tuple, Any

from .base_llm_planner import BaseLLMPlanner


class FunctionalToolPlanner(BaseLLMPlanner):
    """
    Planner for Model Context Protocol (tool/mcp) functional nodes.
    Inherits common LLM calling and logging from BaseLLMPlanner.
    """

    def __init__(
        self,
        model: str,
        max_tokens: int = 8192,
        temperature: float = 0,
        print_usage: bool = False,
        api_keys: dict | None = None,
        screen_max_side_length: int | None = 1024,
    ) -> None:
        super().__init__(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            print_usage=print_usage,
            api_keys=api_keys,
            screen_max_side_length=screen_max_side_length,
            component_name="FunctionalToolPlanner",
        )
