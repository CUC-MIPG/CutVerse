"""
LLM adapters with lazy optional imports.
"""

from __future__ import annotations

from importlib import import_module
from typing import Dict

__all__: list[str] = []
_IMPORT_ERRORS: Dict[str, Exception] = {}


def _load(module_name: str, symbols: list[str]) -> None:
    try:
        module = import_module(f"{__name__}.{module_name}")
    except Exception as exc:
        for sym in symbols:
            _IMPORT_ERRORS[sym] = exc
        return

    for sym in symbols:
        value = getattr(module, sym, None)
        if value is None:
            _IMPORT_ERRORS[sym] = AttributeError(f"{module_name}.{sym} not found")
            continue
        globals()[sym] = value
        __all__.append(sym)


_load("openai_adapter", ["OpenAIAdapter", "GPTAdapter", "OpenAIResponsesAdapter"])
_load("claude_adapter", ["ClaudeAdapter", "AnthropicAdapter"])
_load("gemini_adapter", ["GeminiAdapter", "GoogleAdapter"])
_load("vllm_adapter", ["vLLMAdapter", "LocalLLMAdapter", "HuggingFaceAdapter"])


def get_adapter_import_error(name: str) -> Exception | None:
    return _IMPORT_ERRORS.get(name)
