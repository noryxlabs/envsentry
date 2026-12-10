"""Checks that turn a parsed env file into findings."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from enum import Enum

from .parser import KEY_RE, EnvFile
from .schema import build_schema


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Finding:
    code: str
    severity: Severity
    message: str
    path: str
    line: int | None = None
    key: str | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


# Patterns for values that look like real credentials. Kept deliberately narrow
# to avoid noise; high-entropy detection catches the rest.
SECRET_PATTERNS: dict[str, re.Pattern[str]] = {
    "AWS access key": re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "Slack token": re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b"),
    "Stripe live key": re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}\b"),
    "Private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
}

SECRETISH_KEY = re.compile(r"(SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|PRIVATE)", re.IGNORECASE)
PLACEHOLDERS = {"", "changeme", "change_me", "xxx", "todo", "your-key-here", "<secret>", "example"}


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in counts.values())


def check_syntax(env: EnvFile) -> list[Finding]:
    out = [
        Finding("E001", Severity.ERROR, e.message, env.path, e.line)
        for e in env.errors
    ]
    for e in env.entries:
        if not KEY_RE.match(e.key):
            out.append(Finding("E002", Severity.ERROR,
                               f"invalid key name {e.key!r}", env.path, e.line, e.key))
        elif e.key != e.key.upper():
            out.append(Finding("W001", Severity.WARNING,
                               f"key {e.key!r} is not UPPER_SNAKE_CASE", env.path, e.line, e.key))
        before_eq = e.raw.split("=", 1)[0]
        if before_eq != before_eq.rstrip():
            out.append(Finding("W002", Severity.WARNING,
                               "whitespace before '='", env.path, e.line, e.key))
        if e.quoted is None and e.value != e.value.strip():
            out.append(Finding("W003", Severity.WARNING,
                               "unquoted value has surrounding whitespace", env.path, e.line, e.key))
    return out


def check_duplicates(env: EnvFile) -> list[Finding]:
    seen: dict[str, int] = {}
    out: list[Finding] = []
    for e in env.entries:
        if e.key in seen:
            out.append(Finding("E003", Severity.ERROR,
                               f"duplicate key {e.key!r} (first defined on line {seen[e.key]})",
                               env.path, e.line, e.key))
        else:
            seen[e.key] = e.line
    return out


def check_empty(env: EnvFile) -> list[Finding]:
    return [
        Finding("W004", Severity.WARNING, f"{e.key!r} is empty", env.path, e.line, e.key)
        for e in env.entries if e.value == ""
    ]


def check_against_example(env: EnvFile, example: EnvFile) -> list[Finding]:
    have = set(env.keys())
    want = example.keys()
    annotated = {e.key: e.annotations for e in example.entries}
    specs, problems = build_schema(annotated)
    lines = {e.key: e.line for e in example.entries}

    out = [
        Finding("E006", Severity.ERROR, f"bad annotation for {k!r}: {msg}", example.path, lines[k], k)
        for k, msg in problems
    ]
    out += [
        Finding("E004", Severity.ERROR, f"missing key {k!r} (defined in {example.path})",
                env.path, None, k)
        for k in dict.fromkeys(want) if k not in have and not specs[k].optional
    ]
    for e in env.entries:
        spec = specs.get(e.key)
        if spec and spec.rule and e.value != "" and not spec.rule.check(e.value):
            out.append(Finding("E005", Severity.ERROR,
                               f"{e.key!r} should be {spec.rule.expected}, got {e.value!r}",
                               env.path, e.line, e.key))
    wanted = set(want)
    out += [
        Finding("W005", Severity.WARNING, f"key {e.key!r} is not in {example.path}",
                env.path, e.line, e.key)
        for e in env.entries if e.key not in wanted
    ]
    return out


def check_secrets(env: EnvFile, entropy_threshold: float = 4.0) -> list[Finding]:
    """Flag values that look like real secrets. Meant for files that get committed."""
    out: list[Finding] = []
    for e in env.entries:
        if e.value.strip().lower() in PLACEHOLDERS:
            continue
        hit = next((name for name, rx in SECRET_PATTERNS.items() if rx.search(e.value)), None)
        if hit:
            out.append(Finding("S001", Severity.ERROR, f"{e.key!r} looks like a {hit}",
                               env.path, e.line, e.key))
            continue
        if (SECRETISH_KEY.search(e.key) and len(e.value) >= 16
                and shannon_entropy(e.value) >= entropy_threshold):
            out.append(Finding("S002", Severity.ERROR,
                               f"{e.key!r} holds a high-entropy value; is this a real secret?",
                               env.path, e.line, e.key))
    return out


def run_checks(env: EnvFile, example: EnvFile | None = None, *,
               secrets: bool = False) -> list[Finding]:
    findings = check_syntax(env) + check_duplicates(env) + check_empty(env)
    if example is not None:
        findings += check_against_example(env, example)
    if secrets:
        findings += check_secrets(env)
    return sorted(findings, key=lambda f: (f.path, f.line or 0, f.code))
