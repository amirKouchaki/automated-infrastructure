"""Shared types for config transform rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from config_transforms.selector import ConfigSelector


@dataclass
class ConfigTransformContext:
    indexes: dict[str, Any] = field(default_factory=dict)
    index_sources: dict[str, dict[str, str]] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def add_error(self, message: str) -> None:
        self.errors.append(message)

    def select(self, value: Any) -> ConfigSelector:
        return ConfigSelector(value)

    def add_unique_index(
        self,
        *,
        index_name: str,
        key: str,
        value: Any,
        source_path: str,
    ) -> None:
        index = self.indexes.setdefault(index_name, {})
        if not isinstance(index, dict):
            self.add_error(f"transform index {index_name} already exists and is not a map")
            return

        source_index = self.index_sources.setdefault(index_name, {})
        existing_source = source_index.get(key)
        if existing_source is not None and existing_source != source_path:
            self.add_error(
                f"{index_name} ref {key} is ambiguous: {existing_source} and {source_path}"
            )
            return

        source_index[key] = source_path
        index[key] = value


class ConfigTransformRule(Protocol):
    name: str

    def build_index(self, config: dict[str, Any], ctx: ConfigTransformContext) -> None:
        ...

    def resolve(
        self,
        reference: str,
        property_name: str,
        ctx: ConfigTransformContext,
        path: str,
    ) -> str | None:
        ...
