"""Type annotations declared in ``.env.example``.

Annotations are comment lines starting with ``@`` directly above a key::

    # @type port
    PORT=

    # @type enum:development,staging,production
    APP_ENV=

    # @optional
    SENTRY_DSN=

Supported types: ``int``, ``float``, ``bool``, ``port``, ``url``, ``email``,
``enum:a,b,c`` and ``regex:<pattern>``.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

_BOOL = {"true", "false", "1", "0", "yes", "no", "on", "off"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _is_int(v: str) -> bool:
    return re.fullmatch(r"[+-]?\d+", v) is not None


def _is_float(v: str) -> bool:
    try:
        float(v)
    except ValueError:
        return False
    return True


def _is_port(v: str) -> bool:
    return _is_int(v) and 1 <= int(v) <= 65535


def _is_url(v: str) -> bool:
    u = urlparse(v)
    return bool(u.scheme and (u.netloc or u.scheme in ("file", "sqlite")))


SIMPLE_TYPES: dict[str, tuple[Callable[[str], bool], str]] = {
    "int": (_is_int, "an integer"),
    "float": (_is_float, "a number"),
    "bool": (lambda v: v.lower() in _BOOL, "a boolean (true/false/1/0/yes/no/on/off)"),
    "port": (_is_port, "a port number (1-65535)"),
    "url": (_is_url, "a URL with a scheme, e.g. https://host"),
    "email": (lambda v: _EMAIL.match(v) is not None, "an email address"),
}


@dataclass(frozen=True)
class Rule:
    name: str
    check: Callable[[str], bool]
    expected: str


class SchemaError(ValueError):
    pass


def parse_type(spec: str) -> Rule:
    spec = spec.strip()
    if spec in SIMPLE_TYPES:
        fn, desc = SIMPLE_TYPES[spec]
        return Rule(spec, fn, desc)
    if spec.startswith("enum:"):
        choices = [c.strip() for c in spec[5:].split(",") if c.strip()]
        if not choices:
            raise SchemaError("enum needs at least one choice")
        return Rule("enum", lambda v: v in choices, "one of " + ", ".join(choices))
    if spec.startswith("regex:"):
        try:
            rx = re.compile(spec[6:])
        except re.error as exc:
            raise SchemaError(f"bad regex: {exc}") from None
        return Rule("regex", lambda v: rx.fullmatch(v) is not None, f"to match /{rx.pattern}/")
    raise SchemaError(f"unknown type {spec!r}")


@dataclass(frozen=True)
class KeySpec:
    key: str
    rule: Rule | None = None
    optional: bool = False


def build_schema(annotated: dict[str, tuple[str, ...]]) -> tuple[dict[str, KeySpec], list[tuple[str, str]]]:
    """Return ``(specs, problems)`` from each key's annotations."""
    specs: dict[str, KeySpec] = {}
    problems: list[tuple[str, str]] = []
    for key, notes in annotated.items():
        rule, optional = None, False
        for note in notes:
            word, _, arg = note.partition(" ")
            if word == "optional":
                optional = True
            elif word == "type":
                try:
                    rule = parse_type(arg)
                except SchemaError as exc:
                    problems.append((key, str(exc)))
            else:
                problems.append((key, f"unknown annotation @{word}"))
        specs[key] = KeySpec(key, rule, optional)
    return specs, problems
