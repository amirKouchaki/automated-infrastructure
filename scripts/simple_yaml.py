#!/usr/bin/env python3
"""Small YAML subset loader/dumper for this repository.

Supported input subset:
- mappings with `key: value` and nested `key:` blocks
- lists with `- value` and `- key: value` object items
- scalars: string, int, bool, null

This parser is intentionally minimal and scoped to the homelab env YAML structure.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, List, Tuple


@dataclass
class Line:
    indent: int
    content: str
    lineno: int


class YamlParseError(ValueError):
    pass


def _strip_comments(line: str) -> str:
    in_single = False
    in_double = False
    out: List[str] = []
    idx = 0
    while idx < len(line):
        char = line[idx]
        if char == "'" and not in_double:
            in_single = not in_single
            out.append(char)
        elif char == '"' and not in_single:
            in_double = not in_double
            out.append(char)
        elif char == "#" and not in_single and not in_double:
            break
        else:
            out.append(char)
        idx += 1
    return "".join(out).rstrip()


def _parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value == "":
        return ""
    if value == "[]":
        return []
    if value == "{}":
        return {}
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if inner == "":
            return []
        items: List[str] = []
        buf: List[str] = []
        in_single = False
        in_double = False
        for ch in inner:
            if ch == "'" and not in_double:
                in_single = not in_single
                buf.append(ch)
            elif ch == '"' and not in_single:
                in_double = not in_double
                buf.append(ch)
            elif ch == "," and not in_single and not in_double:
                items.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        if buf:
            items.append("".join(buf).strip())
        return [_parse_scalar(item) for item in items]
    if value in {"null", "~"}:
        return None
    if value == "true":
        return True
    if value == "false":
        return False
    if re.fullmatch(r"-?\d+", value):
        try:
            return int(value)
        except ValueError:
            pass
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    return value


def _split_key_value(text: str, lineno: int) -> Tuple[str, str]:
    if ":" not in text:
        raise YamlParseError(f"Line {lineno}: expected key:value mapping")
    key, value = text.split(":", 1)
    key = key.strip()
    if not key:
        raise YamlParseError(f"Line {lineno}: empty mapping key")
    return key, value.strip()


def _tokenize(text: str) -> List[Line]:
    lines: List[Line] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue
        stripped = _strip_comments(raw)
        if not stripped:
            continue

        indent = len(stripped) - len(stripped.lstrip(" "))
        if indent % 2 != 0:
            raise YamlParseError(f"Line {lineno}: indentation must use multiples of two spaces")

        content = stripped.strip()
        lines.append(Line(indent=indent, content=content, lineno=lineno))
    return lines


def _parse_mapping(lines: List[Line], idx: int, indent: int) -> Tuple[Any, int]:
    out = {}
    while idx < len(lines):
        line = lines[idx]
        if line.indent < indent:
            break
        if line.indent > indent:
            raise YamlParseError(
                f"Line {line.lineno}: unexpected indentation {line.indent}, expected {indent}"
            )
        if line.content == "-" or line.content.startswith("- "):
            break

        key, value = _split_key_value(line.content, line.lineno)
        idx += 1

        if value == "":
            if idx < len(lines) and lines[idx].indent > line.indent:
                next_indent = lines[idx].indent
                if lines[idx].content == "-" or lines[idx].content.startswith("- "):
                    parsed, idx = _parse_list(lines, idx, next_indent)
                else:
                    parsed, idx = _parse_mapping(lines, idx, next_indent)
                out[key] = parsed
            else:
                out[key] = {}
        else:
            out[key] = _parse_scalar(value)

    return out, idx


def _parse_list(lines: List[Line], idx: int, indent: int) -> Tuple[Any, int]:
    out = []
    while idx < len(lines):
        line = lines[idx]
        if line.indent < indent:
            break
        if line.indent > indent:
            raise YamlParseError(
                f"Line {line.lineno}: unexpected indentation {line.indent}, expected {indent}"
            )
        if not (line.content == "-" or line.content.startswith("- ")):
            break

        rest = line.content[1:].strip()
        idx += 1

        if rest == "":
            if idx < len(lines) and lines[idx].indent > line.indent:
                next_indent = lines[idx].indent
                if lines[idx].content == "-" or lines[idx].content.startswith("- "):
                    parsed, idx = _parse_list(lines, idx, next_indent)
                else:
                    parsed, idx = _parse_mapping(lines, idx, next_indent)
                out.append(parsed)
            else:
                out.append(None)
            continue

        if ":" in rest:
            key, value = _split_key_value(rest, line.lineno)
            item = {}
            if value == "":
                if idx < len(lines) and lines[idx].indent > line.indent:
                    next_indent = lines[idx].indent
                    if lines[idx].content == "-" or lines[idx].content.startswith("- "):
                        parsed, idx = _parse_list(lines, idx, next_indent)
                    else:
                        parsed, idx = _parse_mapping(lines, idx, next_indent)
                    item[key] = parsed
                else:
                    item[key] = {}
            else:
                item[key] = _parse_scalar(value)

            while idx < len(lines):
                next_line = lines[idx]
                if next_line.indent <= line.indent:
                    break
                if (next_line.content == "-" or next_line.content.startswith("- ")) and next_line.indent == line.indent + 2:
                    break
                if next_line.indent != line.indent + 2:
                    raise YamlParseError(
                        f"Line {next_line.lineno}: malformed list item indentation"
                    )

                nkey, nvalue = _split_key_value(next_line.content, next_line.lineno)
                idx += 1
                if nvalue == "":
                    if idx < len(lines) and lines[idx].indent > next_line.indent:
                        next_indent = lines[idx].indent
                        if lines[idx].content == "-" or lines[idx].content.startswith("- "):
                            parsed, idx = _parse_list(lines, idx, next_indent)
                        else:
                            parsed, idx = _parse_mapping(lines, idx, next_indent)
                        item[nkey] = parsed
                    else:
                        item[nkey] = {}
                else:
                    item[nkey] = _parse_scalar(nvalue)

            out.append(item)
        else:
            out.append(_parse_scalar(rest))

    return out, idx


def safe_load(text: str) -> Any:
    stripped = text.strip()
    if stripped == "":
        return {}

    # JSON is valid YAML 1.2; support it directly.
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    lines = _tokenize(text)
    if not lines:
        return {}

    if lines[0].content == "-" or lines[0].content.startswith("- "):
        parsed, idx = _parse_list(lines, 0, lines[0].indent)
    else:
        parsed, idx = _parse_mapping(lines, 0, lines[0].indent)

    if idx != len(lines):
        line = lines[idx]
        raise YamlParseError(f"Line {line.lineno}: trailing content could not be parsed")

    return parsed


def _format_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(value)
    if isinstance(value, str):
        if value == "":
            return '""'
        if value[0] in "-?:,[]{}#&*!|>'\"%@`":
            return json.dumps(value)
        if value in {"null", "~", "true", "false"}:
            return json.dumps(value)
        if re.fullmatch(r"-?\d+(\.\d+)*", value):
            return json.dumps(value)
        if re.fullmatch(r"[A-Za-z0-9_./:@+-]+", value):
            return value
        return json.dumps(value)
    return json.dumps(value)


def _dump(obj: Any, indent: int = 0) -> List[str]:
    pad = " " * indent

    if isinstance(obj, dict):
        if not obj:
            return [f"{pad}{{}}"]
        lines: List[str] = []
        for key, value in obj.items():
            if isinstance(value, (dict, list)):
                if isinstance(value, dict) and not value:
                    lines.append(f"{pad}{key}: {{}}")
                elif isinstance(value, list) and not value:
                    lines.append(f"{pad}{key}: []")
                else:
                    lines.append(f"{pad}{key}:")
                    lines.extend(_dump(value, indent + 2))
            else:
                lines.append(f"{pad}{key}: {_format_scalar(value)}")
        return lines

    if isinstance(obj, list):
        if not obj:
            return [f"{pad}[]"]

        lines = []
        for item in obj:
            if isinstance(item, dict):
                if not item:
                    lines.append(f"{pad}- {{}}")
                    continue

                first = True
                for key, value in item.items():
                    if first:
                        if isinstance(value, (dict, list)):
                            lines.append(f"{pad}- {key}:")
                            lines.extend(_dump(value, indent + 4))
                        else:
                            lines.append(f"{pad}- {key}: {_format_scalar(value)}")
                        first = False
                    else:
                        if isinstance(value, (dict, list)):
                            lines.append(f"{pad}  {key}:")
                            lines.extend(_dump(value, indent + 4))
                        else:
                            lines.append(f"{pad}  {key}: {_format_scalar(value)}")
            elif isinstance(item, list):
                lines.append(f"{pad}-")
                lines.extend(_dump(item, indent + 2))
            else:
                lines.append(f"{pad}- {_format_scalar(item)}")
        return lines

    return [f"{pad}{_format_scalar(obj)}"]


def safe_dump(data: Any, sort_keys: bool = False) -> str:
    if sort_keys and isinstance(data, dict):
        data = {key: data[key] for key in sorted(data.keys())}
    return "\n".join(_dump(data)) + "\n"
