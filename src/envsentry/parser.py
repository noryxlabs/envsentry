"""A small, strict parser for dotenv files.

The parser never executes anything and never expands variables. It keeps line
numbers and raw text so that problems can be reported precisely.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "$": "$"}


@dataclass(frozen=True)
class Entry:
    """One ``KEY=value`` assignment."""

    key: str
    value: str
    line: int
    raw: str
    quoted: str | None = None  # '"', "'" or None
    annotations: tuple[str, ...] = ()  # from "# @type int"-style comments above the key


@dataclass(frozen=True)
class ParseError:
    """A line that could not be read as an assignment."""

    line: int
    raw: str
    message: str


@dataclass
class EnvFile:
    path: str
    entries: list[Entry] = field(default_factory=list)
    errors: list[ParseError] = field(default_factory=list)

    def keys(self) -> list[str]:
        return [e.key for e in self.entries]

    def as_dict(self) -> dict[str, str]:
        """Last assignment wins, like most dotenv loaders."""
        return {e.key: e.value for e in self.entries}


def _unescape_double(text: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            out.append(_ESCAPES.get(nxt, "\\" + nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _find_closing(text: str, quote: str) -> int:
    """Index of the closing quote in ``text`` (which starts after the opener)."""
    i = 0
    while i < len(text):
        if quote == '"' and text[i] == "\\":
            i += 2
            continue
        if text[i] == quote:
            return i
        i += 1
    return -1


def _parse_value(rest: str) -> tuple[str, str | None, str | None]:
    """Return ``(value, quote, error)`` for the text after ``=``."""
    rest = rest.lstrip()
    if not rest:
        return "", None, None

    quote = rest[0]
    if quote in ("'", '"'):
        end = _find_closing(rest[1:], quote)
        if end < 0:
            return "", quote, f"unterminated {quote} quote"
        inner = rest[1 : 1 + end]
        trailing = rest[2 + end :].strip()
        if trailing and not trailing.startswith("#"):
            return "", quote, f"unexpected text after closing quote: {trailing!r}"
        value = _unescape_double(inner) if quote == '"' else inner
        return value, quote, None

    # Unquoted: an inline comment needs whitespace before '#'.
    value = re.split(r"\s+#", rest, maxsplit=1)[0].rstrip()
    return value, None, None


def parse_text(text: str, path: str = "<string>") -> EnvFile:
    env = EnvFile(path=path)
    pending: list[str] = []  # "# @..." annotations waiting for the next key
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped:
            pending = []
            continue
        if stripped.startswith("#"):
            note = stripped.lstrip("#").strip()
            if note.startswith("@"):
                pending.append(note[1:].strip())
            continue
        annotations, pending = tuple(pending), []

        body = stripped
        if body.startswith(("export ", "export\t")):
            body = body[len("export") :].lstrip()

        if "=" not in body:
            env.errors.append(ParseError(lineno, raw, "missing '=' in assignment"))
            continue

        key_part, rest = body.split("=", 1)
        key = key_part.strip()
        if not key:
            env.errors.append(ParseError(lineno, raw, "empty key"))
            continue

        value, quote, err = _parse_value(rest)
        if err:
            env.errors.append(ParseError(lineno, raw, err))
            continue

        env.entries.append(Entry(key=key, value=value, line=lineno, raw=raw, quoted=quote,
                                 annotations=annotations))
    return env


def parse_file(path: str | Path) -> EnvFile:
    p = Path(path)
    return parse_text(p.read_text(encoding="utf-8"), path=str(p))
