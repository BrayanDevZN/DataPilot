"""Load the prompts that live next to this file."""

import json
import re
from pathlib import Path
from typing import Any

from script.backend.exceptions import ResponseError
from script.backend.logs import logger

PROMPTS_DIR = Path(__file__).resolve().parent


def get_prompts() -> dict[str, str]:
    prompts = {
        path.stem: path.read_text(encoding="utf-8")
        for path in sorted(PROMPTS_DIR.iterdir())
        if path.is_file() and path.suffix == ".md"
    }
    logger.info(f"Prompts loaded: {', '.join(prompts)}")
    return prompts


PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")


def render_prompt(template: str, **values: Any) -> str:
    """Fills every {{NAME}} with values[NAME] (text as is, anything else as JSON), in a single pass."""
    names = set(PLACEHOLDER.findall(template))
    upper = {name.upper(): value for name, value in values.items()}
    if names != set(upper):
        logger.error(f"Prompt placeholders {sorted(names)} do not match the values {sorted(upper)}")
        raise ResponseError("build the prompt", "the values do not match the prompt placeholders")

    def fill(match: re.Match) -> str:
        value = upper[match.group(1)]
        return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)

    return PLACEHOLDER.sub(fill, template)
