"""
Legacy import shim for GUI computer-use modules.

The canonical implementation lives in `useit_ai_run.llm_utils.llm_utils`.
This module simply re-exports the small set of helpers used across GUI agents
and planners.
"""

from useit_ai_run.llm_utils.llm_utils import (  # noqa: F401
    decode_chn,
    encode_image,
    extract_data,
    gbk_encode_decode,
    is_image_path,
    is_url_or_filepath,
    parse_input,
    remove_emojis_and_noise,
    resize_down_screenshot,
    resize_image,
)

__all__ = [
    "gbk_encode_decode",
    "is_image_path",
    "resize_image",
    "encode_image",
    "is_url_or_filepath",
    "extract_data",
    "parse_input",
    "decode_chn",
    "remove_emojis_and_noise",
    "resize_down_screenshot",
]



