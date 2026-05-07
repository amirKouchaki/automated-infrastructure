"""Explicit config transform rule registry."""

from __future__ import annotations

from config_transforms.rules.endpoint import EndpointConfigTransformRule
from config_transforms.types import ConfigTransformRule

DEFAULT_RULES: list[ConfigTransformRule] = [
    EndpointConfigTransformRule(),
]
