#!/usr/bin/env python3
"""Environment file loading and ${VAR} template substitution helpers."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict

_ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")


def load_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values

    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        value = raw_value.strip()
        if not key:
            continue

        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]

        values[key] = value

    return values


def merged_env(env_file_values: Dict[str, str]) -> Dict[str, str]:
    merged = dict(env_file_values)
    for key, value in os.environ.items():
        merged[key] = value
    return merged


def render_env_templates(text: str, env_values: Dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        default = match.group(2)
        if key in env_values and env_values[key] != "":
            return env_values[key]
        if default is not None:
            return default
        return ""

    return _ENV_PATTERN.sub(replace, text)
