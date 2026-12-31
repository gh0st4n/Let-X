"""Compatibility alias for the Let-X dependency resolver."""

from letx.src.resolver import *  # noqa: F401,F403
from letx.src import resolver

__all__ = getattr(resolver, "__all__", [])
