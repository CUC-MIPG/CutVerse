"""
shared — vestigial namespace.

Originally hosted shared types between AI_Run and Local Engine for CUA
request routing. Trimmed to an empty stub in P3 (benchmark build does not
do cua_request routing — the Local Engine just exposes the OpenAI-CUA
computer API directly).
"""

__version__ = "2.1.0"

from .types import (
    REQUEST_TYPE_MAPPING,
    validate_request_type,
    get_supported_request_types,
)

__all__ = [
    "REQUEST_TYPE_MAPPING",
    "validate_request_type",
    "get_supported_request_types",
]
