"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .parser import parse_file
from .rules import Finding, Severity, run_checks
from .sarif import to_sarif

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2


def _color(enabled: bool):
    def paint(text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if enabled else text
    return paint


def _print_text(findings: list[Finding], color: bool) -> None:
    paint = _color(color)
    for f in findings:
        loc = f"{f.path}:{f.line}" if f.line else f.path
        sev = paint(f.severity.value, "31" if f.severity is Severity.ERROR else "33")
        print(f"{loc}: {sev} {paint(f.code, '2')} {f.message}")
    errors = sum(f.severity is Severity.ERROR for f in findings)
    warnings = len(findings) - errors
    if findings:
        print(f"\n{errors} error(s), {warnings} warning(s)")
    else:
        print(paint("✓ no problems found", "32"))


def _cmd_check(args: argparse.Namespace) -> int:
    files = args.files or [".env"]
    example = None
    if args.example:
        example = parse_file(args.example)
    elif Path(".env.example").is_file() and not args.no_example:
        example = parse_file(".env.example")

    findings: list[Finding] = []
    for name in files:
        if not Path(name).is_file():
            print(f"envsentry: {name}: no such file", file=sys.stderr)
            return EXIT_USAGE
        findings += run_checks(parse_file(name), example, secrets=args.secrets)

    if args.ignore:
        skip = {c.strip().upper() for c in args.ignore.split(",")}
        findings = [f for f in findings if f.code not in skip]

    if args.format == "json":
        print(json.dumps([f.to_dict() for f in findings], indent=2))
    elif args.format == "sarif":
        print(json.dumps(to_sarif(findings), indent=2))
    else:
        _print_text(findings, color=sys.stdout.isatty() and not args.no_color)

    failing = [f for f in findings
               if f.severity is Severity.ERROR or (args.strict and f.severity is Severity.WARNING)]
    return EXIT_FINDINGS if failing else EXIT_OK


def _cmd_example(args: argparse.Namespace) -> int:
    """Write a .env.example with the same keys and blanked values."""
    env = parse_file(args.source)
    lines: list[str] = []
    seen: set[str] = set()
    for e in env.entries:
        if e.key in seen:
            continue
        seen.add(e.key)
        lines += [f"# @{a}" for a in e.annotations] + [f"{e.key}="]
    text = "\n".join(lines) + "\n"
    if args.output == "-":
        sys.stdout.write(text)
    else:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"wrote {len(seen)} key(s) to {args.output}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="envsentry",
                                description="Lint .env files and keep them in sync with .env.example.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="lint one or more env files")
    c.add_argument("files", nargs="*", help="files to check (default: .env)")
    c.add_argument("-e", "--example", help="reference file (default: .env.example if present)")
    c.add_argument("--no-example", action="store_true", help="do not compare against .env.example")
    c.add_argument("-s", "--secrets", action="store_true", help="flag values that look like real secrets")
    c.add_argument("--strict", action="store_true", help="exit non-zero on warnings too")
    c.add_argument("--ignore", help="comma-separated codes to ignore, e.g. W001,W004")
    c.add_argument("-f", "--format", choices=["text", "json", "sarif"], default="text")
    c.add_argument("--no-color", action="store_true")
    c.set_defaults(func=_cmd_check)

    x = sub.add_parser("example", help="generate a .env.example from an env file")
    x.add_argument("source", nargs="?", default=".env")
    x.add_argument("-o", "--output", default=".env.example", help="output path, or - for stdout")
    x.set_defaults(func=_cmd_example)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except OSError as exc:
        print(f"envsentry: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
