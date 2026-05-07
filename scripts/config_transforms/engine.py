"""Generic config transform engine for @{rule:reference.property} tokens."""

from __future__ import annotations

import re
from typing import Any

from config_transforms.registry import DEFAULT_RULES
from config_transforms.types import ConfigTransformContext, ConfigTransformRule

TOKEN_PATTERN = re.compile(r"@\{([^{}]+)\}")


class ConfigTransformError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("Config transform failed:\n" + "\n".join(f"  - {err}" for err in errors))


class ConfigTransformEngine:
    def __init__(self, rules: list[ConfigTransformRule] | None = None) -> None:
        self.rules = rules if rules is not None else DEFAULT_RULES
        self.rules_by_name = {rule.name: rule for rule in self.rules}
        self.ctx = ConfigTransformContext()

    def transform(self, config: dict[str, Any]) -> dict[str, Any]:
        for rule in self.rules:
            rule.build_index(config, self.ctx)

        transformed = self._transform_node(config, "config")
        if self.ctx.errors:
            raise ConfigTransformError(self.ctx.errors)
        if not isinstance(transformed, dict):
            raise ConfigTransformError(["config root must remain an object after transforms"])
        return transformed

    def _transform_node(self, value: Any, path: str) -> Any:
        if isinstance(value, dict):
            return {
                key: self._transform_node(item, f"{path}.{key}")
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [
                self._transform_node(item, f"{path}[{index}]")
                for index, item in enumerate(value)
            ]
        if isinstance(value, str):
            return self._transform_string(value, path)
        return value

    def _transform_string(self, value: str, path: str) -> str:
        matches = list(TOKEN_PATTERN.finditer(value))
        if "@{" in value and len(matches) != value.count("@{"):
            self.ctx.add_error(f"{path} contains a malformed or unterminated transform token")
            return value
        if not matches:
            return value

        token_ok = True

        def replace(match: re.Match[str]) -> str:
            nonlocal token_ok
            token_body = match.group(1).strip()
            resolved = self._resolve_token(token_body, path)
            if resolved is None:
                token_ok = False
                return match.group(0)
            return resolved

        rendered = TOKEN_PATTERN.sub(replace, value)
        if not token_ok:
            return value
        return rendered

    def _resolve_token(self, token_body: str, path: str) -> str | None:
        if ":" not in token_body:
            self.ctx.add_error(
                f"{path} transform token '@{{{token_body}}}' must contain a rule separator ':'"
            )
            return None
        rule_name, expression = token_body.split(":", 1)
        rule_name = rule_name.strip()
        expression = expression.strip()
        if not rule_name or not expression:
            self.ctx.add_error(
                f"{path} transform token '@{{{token_body}}}' must include rule and expression"
            )
            return None
        if ":" in expression:
            self.ctx.add_error(
                f"{path} transform token '@{{{token_body}}}' uses unsupported secondary ':' syntax"
            )
            return None
        if "." not in expression:
            self.ctx.add_error(
                f"{path} transform token '@{{{token_body}}}' must include explicit reference.property"
            )
            return None

        reference, property_name = expression.rsplit(".", 1)
        if not reference or not property_name:
            self.ctx.add_error(
                f"{path} transform token '@{{{token_body}}}' must include non-empty reference and property"
            )
            return None

        rule = self.rules_by_name.get(rule_name)
        if rule is None:
            self.ctx.add_error(f"{path} transform token '@{{{token_body}}}' uses unknown rule {rule_name}")
            return None
        return rule.resolve(reference, property_name, self.ctx, path)


def transform_config(config: dict[str, Any]) -> dict[str, Any]:
    engine = ConfigTransformEngine()
    return engine.transform(config)
