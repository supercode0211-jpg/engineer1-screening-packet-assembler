"""Step 1 - YAML ingestion.

Reads a component definition file and returns the inner ``component`` mapping.
All failure modes are converted into a single :class:`InputError` so the CLI
has one clean place to handle malformed input.
"""

from __future__ import annotations

from typing import Any, Dict

import yaml

from .errors import InputError


def load_component(path: str) -> Dict[str, Any]:
    """Load ``path`` and return the ``component`` mapping.

    Raises :class:`InputError` if the file is missing, is not valid YAML, does
    not contain a top-level ``component`` key, or that key is not a mapping.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = handle.read()
    except FileNotFoundError as exc:
        raise InputError(f"input file not found: {path}") from exc
    except OSError as exc:
        raise InputError(f"could not read input file {path}: {exc}") from exc

    try:
        document = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise InputError(f"input is not valid YAML: {exc}") from exc

    if not isinstance(document, dict) or "component" not in document:
        raise InputError("input YAML must contain a top-level 'component' mapping")

    component = document["component"]
    if not isinstance(component, dict):
        raise InputError("'component' must be a mapping of fields")

    return component
