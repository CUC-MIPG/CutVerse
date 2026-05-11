"""
Legacy synchronous TeachmodeActor compatibility shim.

The codebase was migrated to async streaming actor (`teachmode_actor_async.py`).
Some modules still import `TeachmodeActor` from `teachmode_actor.py`, so we keep
this file to preserve backwards-compatible import paths with minimal changes.
"""

from .teachmode_actor_async import TeachmodeActorAsync as TeachmodeActor  # noqa: F401

__all__ = ["TeachmodeActor"]



