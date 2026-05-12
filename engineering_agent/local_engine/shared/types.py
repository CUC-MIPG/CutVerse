"""
shared.types — empty placeholder.

The CUA request-routing types used to live here and only described
Excel-specific request shapes. Excel and the cua_request → controller
router were removed in P1; this module is kept (as an empty stub) so any
stragglers that `import shared.types` still resolve cleanly. The benchmark
build does not need request-type validation — the Local Engine only exposes
the OpenAI-CUA `/api/v1/computer/step` endpoint.
"""

REQUEST_TYPE_MAPPING: dict[str, dict] = {}


def validate_request_type(request_type: str) -> bool:
    return False


def get_supported_request_types() -> list[str]:
    return []


__all__ = [
    "REQUEST_TYPE_MAPPING",
    "validate_request_type",
    "get_supported_request_types",
]
