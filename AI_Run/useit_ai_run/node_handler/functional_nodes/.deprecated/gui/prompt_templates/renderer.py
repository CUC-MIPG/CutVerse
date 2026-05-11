from __future__ import annotations

import os
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateNotFound


_TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), "templates")

_env = Environment(
    loader=FileSystemLoader(_TEMPLATES_DIR),
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


def render_template(template_path: str, /, **kwargs: Any) -> str:
    """Render a Jinja2 template from the prompt_templates/templates directory.

    Args:
        template_path: Path relative to templates root, e.g. "actor_llm/system_prompt.j2".
        **kwargs: Variables to substitute into the template.

    Returns:
        Rendered string content.
    """
    # Only .txt templates are supported now
    try:
        template = _env.get_template(template_path)
    except TemplateNotFound as e:
        raise FileNotFoundError(f"Prompt template not found: {template_path}") from e
    return template.render(**kwargs)
