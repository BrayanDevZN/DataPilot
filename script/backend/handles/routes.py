"""Finds the routers of the files in this folder."""

import importlib
from pathlib import Path

from fastapi import APIRouter

from script.backend.logs import logger

# module.py is skipped because it imports this file.
SKIPPED = {Path(__file__).stem, "module"}


def get_routes() -> dict[str, APIRouter]:
    """Imports every file of this folder and returns {file name without .py: its `router`}."""
    found: dict[str, APIRouter] = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if path.stem in SKIPPED:
            continue
        router = getattr(importlib.import_module(f"{__package__}.{path.stem}"), "router", None)
        if isinstance(router, APIRouter):
            found[path.stem] = router
    logger.info(f"Routers found: {', '.join(found)}")
    return found

