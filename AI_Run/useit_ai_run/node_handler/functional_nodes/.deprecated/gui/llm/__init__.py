"""
Compatibility package for legacy imports.

Some modules under `computer_use/gui/` historically imported helpers from
`computer_use.gui.llm.llm_utils`. After the refactor to centralized utilities
in `useit_ai_run.llm_utils.llm_utils`, we keep this package as a thin re-export
layer to avoid touching many call sites.
"""



