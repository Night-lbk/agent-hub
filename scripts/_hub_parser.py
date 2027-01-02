#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Zero-dependency lightweight YAML subset and Markdown frontmatter parser/serializer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

VALID_BOARD_STATUS = {"ACTIVE", "BLOCKED", "READY_FOR_MERGE", "IDLE"}
VALID_CR_STATUS = {"DRAFT", "OPEN", "ACCEPTED", "IMPLEMENTING", "VERIFIED", "RESOLVED", "REJECTED", "DEFERRED"}
VALID_PRIORITIES = {"P0", "P1", "P2", "P3"}
VALID_ADR_STATUS = {"PROPOSED", "ACCEPTED", "SUPERSEDED", "DEPRECATED"}

CR_ALLOWED_TRANSITIONS: Dict[str, set[str]] = {
    "DRAFT": {"OPEN", "REJECTED", "DEFERRED"},
    "OPEN": {"ACCEPTED", "IMPLEMENTING", "REJECTED", "DEFERRED"},
    "ACCEPTED": {"IMPLEMENTING", "VERIFIED", "REJECTED", "DEFERRED"},
    "IMPLEMENTING": {"VERIFIED", "RESOLVED", "DEFERRED", "REJECTED"},
    "VERIFIED": {"RESOLVED", "IMPLEMENTING"},
    "DEFERRED": {"OPEN", "ACCEPTED", "REJECTED"},
    "REJECTED": set(),
    "RESOLVED": set(),
}


class HubParseError(ValueError):
    """Raised when a hub YAML file or Markdown frontmatter cannot be parsed."""


def _strip_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx].rstrip()
    return line.rstrip()


def _split_inline_items(text: str) -> List[str]:
    items: List[str] = []
    buf: List[str] = []
    in_single = False
    in_double = False
    escaped = False
    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
        elif ch == "," and not in_single and not in_double:
            item = "".join(buf).strip()
            if item:
                items.append(item)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if in_single or in_double or escaped:
        raise HubParseError(f"Unclosed quote in inline list: {text!r}")
    if tail:
        items.append(tail)
    return items


_DOUBLE_ESCAPE_MAP = {"\\": "\\", '"': '"', "n": "\n", "r": "\r", "t": "\t"}
_INT_RE = re.compile(r"^-?[0-9]+$")
_SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def _unescape_double_quoted(raw: str) -> str:
    out: List[str] = []
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            if nxt in _DOUBLE_ESCAPE_MAP:
                out.append(_DOUBLE_ESCAPE_MAP[nxt])
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_quoted_prefix(text: str) -> Tuple[str, int]:
    quote = text[0]
    i = 1
    n = len(text)
    if quote == '"':
        buf: List[str] = []
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                buf.append(ch)
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                return _unescape_double_quoted("".join(buf)), i + 1
            buf.append(ch)
            i += 1
        raise HubParseError(f"Unclosed double-quoted string: {text!r}")
    while i < n:
        if text[i] == "'":
            return text[1:i], i + 1
        i += 1
    raise HubParseError(f"Unclosed single-quoted string: {text!r}")


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "":
        return ""
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if val.startswith("["):
        if not val.endswith("]"):
            raise HubParseError(f"Unclosed inline list: {val!r}")
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(x) for x in _split_inline_items(inner)]
    if val[0] in ('"', "'"):
        decoded, end_idx = _parse_quoted_prefix(val)
        if val[end_idx:].strip():
            raise HubParseError(f"Unexpected trailing characters after quoted scalar: {val!r}")
        return decoded
    lower = val.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "none", "~"):
        return None
    if _INT_RE.fullmatch(val):
        return int(val)
    return val


def _split_key_val(content: str) -> Tuple[str, str]:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(content):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == ":" and not in_single and not in_double:
            if idx + 1 == len(content) or content[idx + 1].isspace():
                raw_key = content[:idx].strip()
                if raw_key and raw_key[0] in ('"', "'"):
                    key_val, end_idx = _parse_quoted_prefix(raw_key)
                    if raw_key[end_idx:].strip():
                        raise HubParseError(f"Invalid quoted key in mapping line: {content!r}")
                    return key_val, content[idx + 1 :].strip()
                return raw_key, content[idx + 1 :].strip()
    raise HubParseError(f"Invalid mapping line: {content!r}")


def parse_yaml_text(text: str, source: str = "<string>") -> Dict[str, Any]:
    """Parse a clean YAML subset into a Python dict."""
    entries: List[Tuple[int, str, int]] = []
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if "\t" in raw_line[: len(raw_line) - len(raw_line.lstrip(" \t"))]:
            raise HubParseError(f"{source}:{lineno}: tabs are not allowed for indentation")
        cleaned = _strip_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        entries.append((indent, cleaned.lstrip(" "), lineno))

    if not entries:
        return {}

    def parse_block(idx: int, min_indent: int) -> Tuple[Any, int]:
        if idx >= len(entries):
            return {}, idx
        indent, first, _ = entries[idx]
        if first.startswith("- ") or first == "-":
            arr: List[Any] = []
            while idx < len(entries):
                cur_indent, cur_text, _ = entries[idx]
                if cur_indent < min_indent or cur_indent != indent:
                    break
                if not (cur_text.startswith("- ") or cur_text == "-"):
                    break
                item_raw = cur_text[1:].strip()
                idx += 1
                if item_raw == "":
                    if idx < len(entries) and entries[idx][0] > cur_indent:
                        sub, idx = parse_block(idx, entries[idx][0])
                        arr.append(sub)
                    else:
                        arr.append("")
                else:
                    arr.append(_parse_scalar(item_raw))
            return arr, idx

        mapping: Dict[str, Any] = {}
        while idx < len(entries):
            cur_indent, cur_text, lineno = entries[idx]
            if cur_indent < min_indent or cur_indent != indent:
                break
            if cur_text.startswith("- ") or cur_text == "-":
                raise HubParseError(f"{source}:{lineno}: unexpected list item inside mapping")
            key, val_raw = _split_key_val(cur_text)
            idx += 1
            if val_raw == "":
                if idx < len(entries) and entries[idx][0] > cur_indent:
                    sub, idx = parse_block(idx, entries[idx][0])
                    mapping[key] = sub
                else:
                    mapping[key] = {}
            else:
                mapping[key] = _parse_scalar(val_raw)
        return mapping, idx

    result, end_idx = parse_block(0, entries[0][0])
    if end_idx != len(entries):
        _, text_left, lineno = entries[end_idx]
        raise HubParseError(f"{source}:{lineno}: unexpected trailing content: {text_left!r}")
    if not isinstance(result, dict):
        raise HubParseError(f"{source}: top-level YAML document must be a mapping")
    return result


def _format_scalar(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    text = str(val)
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\r", "\\r")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def dump_yaml(data: Dict[str, Any], indent: int = 0) -> str:
    """Serialize a Python dict into the clean deterministic YAML subset."""
    lines: List[str] = []
    pad = " " * indent
    for key, val in data.items():
        key_str = str(key)
        if key_str == "" or any(ch in key_str for ch in (":", " ", "#", '"', "'", "\\", "\n", "\r", "\t")):
            key_str = _format_scalar(key_str)
        if isinstance(val, dict):
            if not val:
                lines.append(f"{pad}{key_str}: {{}}")
            else:
                lines.append(f"{pad}{key_str}:")
                lines.append(dump_yaml(val, indent + 2).rstrip("\n"))
        elif isinstance(val, list):
            if not val:
                lines.append(f"{pad}{key_str}: []")
            else:
                lines.append(f"{pad}{key_str}:")
                for item in val:
                    if isinstance(item, dict):
                        lines.append(f"{pad}  -")
                        lines.append(dump_yaml(item, indent + 4).rstrip("\n"))
                    else:
                        lines.append(f"{pad}  - {_format_scalar(item)}")
        else:
            lines.append(f"{pad}{key_str}: {_format_scalar(val)}")
    return "\n".join(lines) + "\n"


def load_yaml_file(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        raise HubParseError(f"YAML file not found: {path}")
    return parse_yaml_text(path.read_text(encoding="utf-8"), source=str(path))


def save_yaml_file(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_yaml(data), encoding="utf-8")


def load_frontmatter(path: Path) -> Tuple[Dict[str, Any], str]:
    """Extract YAML frontmatter and body from a Markdown file."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise HubParseError(f"{path}: missing opening '---' frontmatter delimiter")
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx is None:
        raise HubParseError(f"{path}: missing closing '---' frontmatter delimiter")
    fm_text = "\n".join(lines[1:end_idx])
    body = "\n".join(lines[end_idx + 1 :])
    return parse_yaml_text(fm_text, source=f"{path}#frontmatter"), body


def write_frontmatter(path: Path, fm: Dict[str, Any], body: str) -> None:
    """Write YAML frontmatter and Markdown body back to file."""
    fm_text = dump_yaml(fm).rstrip("\n")
    clean_body = body.lstrip("\n")
    content = f"---\n{fm_text}\n---\n\n{clean_body.rstrip()}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _strip_dot_slash(path_str: str) -> str:
    s = path_str.replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s


def glob_match(path_str: str, pattern: str) -> bool:
    """Match POSIX-style relative path against glob pattern supporting * and **."""
    norm_path = _strip_dot_slash(path_str)
    norm_pat = _strip_dot_slash(pattern)
    regex_parts: List[str] = ["^"]
    i = 0
    n = len(norm_pat)
    while i < n:
        if norm_pat[i : i + 3] == "**/":
            regex_parts.append("(?:.*/)?")
            i += 3
        elif norm_pat[i : i + 2] == "**":
            regex_parts.append(".*")
            i += 2
        elif norm_pat[i] == "*":
            regex_parts.append("[^/]*")
            i += 1
        elif norm_pat[i] == "?":
            regex_parts.append("[^/]")
            i += 1
        else:
            regex_parts.append(re.escape(norm_pat[i]))
            i += 1
    regex_parts.append("$")
    return re.match("".join(regex_parts), norm_path) is not None


def matches_any(path_str: str, patterns: List[str]) -> bool:
    return any(glob_match(path_str, pat) for pat in patterns)


def parse_semver(version: str) -> Tuple[int, int, int] | None:
    m = _SEMVER_RE.fullmatch(version.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))
