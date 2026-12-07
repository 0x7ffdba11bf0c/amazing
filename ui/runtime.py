"""Shared optional Pygame runtime for the graphical interface."""

import importlib
from typing import Any


pygame: Any = None
try:
    pygame = importlib.import_module("pygame")
except ImportError:
    pass
