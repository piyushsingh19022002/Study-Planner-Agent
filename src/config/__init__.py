# src/config/__init__.py
# Exposes the settings singleton at the package level.
#
# Usage:
#   from src.config import settings
#   from src.config.settings import settings   # equivalent — both work

from src.config.settings import settings  # noqa: F401

__all__ = ["settings"]

