"""Fluent selectors for projecting config nodes into flat rows."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any


@dataclass(frozen=True)
class ConfigRow:
    value: Any
    path: str
    data: dict[str, Any]


@dataclass(frozen=True)
class _SelectorState:
    value: Any
    path: str
    data: dict[str, Any] = field(default_factory=dict)


class ConfigSelector:
    def __init__(self, value: Any) -> None:
        self._states = [_SelectorState(value=value, path="config")]

    def field(self, name: str) -> ConfigSelector:
        next_states: list[_SelectorState] = []
        for state in self._states:
            if not isinstance(state.value, dict) or name not in state.value:
                continue
            next_states.append(
                replace(
                    state,
                    value=state.value[name],
                    path=f"{state.path}.{name}",
                )
            )
        self._states = next_states
        return self

    def map_values(self, *, key_as: str) -> ConfigSelector:
        next_states: list[_SelectorState] = []
        for state in self._states:
            if not isinstance(state.value, dict):
                continue
            for key, value in state.value.items():
                data = dict(state.data)
                data[key_as] = key
                next_states.append(
                    _SelectorState(
                        value=value,
                        path=f"{state.path}.{key}",
                        data=data,
                    )
                )
        self._states = next_states
        return self

    def list_items(self) -> ConfigSelector:
        next_states: list[_SelectorState] = []
        for state in self._states:
            if not isinstance(state.value, list):
                continue
            for index, value in enumerate(state.value):
                next_states.append(
                    _SelectorState(
                        value=value,
                        path=f"{state.path}[{index}]",
                        data=dict(state.data),
                    )
                )
        self._states = next_states
        return self

    def keep(self, field_path: str, *, as_: str | None = None) -> ConfigSelector:
        data_key = as_ if as_ is not None else field_path.rsplit(".", 1)[-1]
        next_states: list[_SelectorState] = []
        for state in self._states:
            data = dict(state.data)
            data[data_key] = _get_nested_value(state.value, field_path)
            next_states.append(replace(state, data=data))
        self._states = next_states
        return self

    def as_array(self) -> list[ConfigRow]:
        return [
            ConfigRow(value=state.value, path=state.path, data=dict(state.data))
            for state in self._states
        ]


def _get_nested_value(value: Any, field_path: str) -> Any:
    current = value
    for part in field_path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current
