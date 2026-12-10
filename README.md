# envsentry

[![CI](https://github.com/noryxsetup-prog/envsentry/actions/workflows/ci.yml/badge.svg)](https://github.com/noryxsetup-prog/envsentry/actions/workflows/ci.yml)

> 🇹🇷 envsentry, projelerdeki `.env` dosyalarını kontrol eden hafif bir komut satırı aracıdır. Eksik, tekrar eden veya hatalı yazılmış ayarları bulur, `.env.example` ile uyumsuzlukları gösterir ve dosyaya yanlışlıkla yazılmış gerçek şifre ve API anahtarlarını yakalar.

**Lint `.env` files, catch committed secrets, and keep `.env` in sync with `.env.example`.**
Zero dependencies, Python 3.9+.

```console
$ envsentry check --secrets
.env: error E004 missing key 'REDIS_URL' (defined in .env.example)
.env:3: error E003 duplicate key 'PORT' (first defined on line 1)
.env:4: warning W004 'SENTRY_DSN' is empty
.env:5: error S001 'GITHUB_TOKEN' looks like a GitHub token

3 error(s), 1 warning(s)
```

## Why

"Works on my machine" bugs often come from a missing or misspelled environment
variable. `envsentry` checks your env files in CI or a pre-commit hook, so a new
key added to `.env.example` can't silently break a teammate's setup, and a real
token never lands in git.

## Install

```bash
pip install git+https://github.com/noryxsetup-prog/envsentry
```

## Usage

```bash
envsentry check                     # checks .env, compares with .env.example if present
envsentry check .env.prod -e .env.example
envsentry check --secrets           # also flag values that look like real credentials
envsentry check --strict            # warnings fail the run too
envsentry check -f json             # machine-readable output
envsentry check --ignore W001,W004  # silence specific rules
envsentry example                   # write .env.example from .env with values blanked
```

Exit codes: `0` clean, `1` findings, `2` usage or file error.

### Pre-commit

```yaml
repos:
  - repo: https://github.com/noryxsetup-prog/envsentry
    rev: v0.1.0
    hooks:
      - id: envsentry
```

## Rules

| Code | Severity | What it means |
|------|----------|---------------|
| E001 | error   | Line can't be parsed (no `=`, unterminated quote, junk after quote) |
| E002 | error   | Key isn't a valid variable name |
| E003 | error   | Key is defined more than once |
| E004 | error   | Key from `.env.example` is missing |
| W001 | warning | Key isn't `UPPER_SNAKE_CASE` |
| W002 | warning | Whitespace before `=` |
| W003 | warning | Unquoted value with surrounding whitespace |
| W004 | warning | Empty value |
| W005 | warning | Key isn't listed in `.env.example` |
| S001 | error   | Value matches a known credential format (AWS, GitHub, Slack, Stripe, JWT, private key) |
| S002 | error   | Secret-looking key with a high-entropy value |

## Parsing

Supports comments, `export KEY=…`, single quotes (literal), double quotes (with
`\n \t \" \\` escapes) and inline `# comments` after whitespace. Values are never
expanded or executed.

## Library use

```python
from envsentry import parse_file, run_checks

for f in run_checks(parse_file(".env"), parse_file(".env.example"), secrets=True):
    print(f.code, f.message)
```

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## License

MIT
