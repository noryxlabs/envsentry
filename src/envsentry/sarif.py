"""SARIF 2.1.0 output, so findings show up in GitHub code scanning."""

from __future__ import annotations

from . import __version__
from .rules import Finding, Severity

RULES: dict[str, str] = {
    "E001": "Unparseable line",
    "E002": "Invalid key name",
    "E003": "Duplicate key",
    "E004": "Missing key",
    "E005": "Value does not match declared type",
    "E006": "Invalid annotation in example file",
    "W001": "Key is not UPPER_SNAKE_CASE",
    "W002": "Whitespace before '='",
    "W003": "Unquoted value with surrounding whitespace",
    "W004": "Empty value",
    "W005": "Key not in example file",
    "S001": "Known credential format",
    "S002": "High-entropy secret",
}


def to_sarif(findings: list[Finding]) -> dict:
    results = []
    for f in findings:
        region = {"startLine": f.line} if f.line else {"startLine": 1}
        results.append({
            "ruleId": f.code,
            "level": "error" if f.severity is Severity.ERROR else "warning",
            "message": {"text": f.message},
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": f.path.removeprefix("./")},
                "region": region,
            }}],
        })
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "envsentry",
                "version": __version__,
                "informationUri": "https://github.com/noryxsetup-prog/envsentry",
                "rules": [{"id": code, "shortDescription": {"text": text}}
                          for code, text in RULES.items()],
            }},
            "results": results,
        }],
    }
