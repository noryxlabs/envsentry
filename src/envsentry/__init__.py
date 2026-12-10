"""envsentry: lint .env files and keep them in sync with .env.example."""

__version__ = "0.2.0"

from .parser import Entry, EnvFile, parse_file, parse_text
from .rules import Finding, Severity, run_checks

__all__ = ["Entry", "EnvFile", "Finding", "Severity", "parse_file", "parse_text", "run_checks"]
