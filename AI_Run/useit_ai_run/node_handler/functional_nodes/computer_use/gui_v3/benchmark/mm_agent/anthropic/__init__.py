"""
Anthropic agent (Claude 4.6 Opus) — lazy-loaded.

Importing this package no longer triggers `import anthropic` so the rest of
the benchmark dispatcher can be loaded without the SDK installed. Use:

    from .main import AnthropicAgent
    from .tools import ComputerTool, ToolCollection
"""

__all__: list[str] = []
