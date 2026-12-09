"""Load the HTML templates that live next to this file."""

from pathlib import Path

from script.backend.logs import logger

TEMPLATES_DIR = Path(__file__).resolve().parent


def get_templates() -> dict[str, str]:
    templates = {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted(TEMPLATES_DIR.iterdir())
        if path.is_file() and path.suffix != ".py"
    }
    logger.info(f"Templates loaded: {', '.join(templates)}")
    return templates
