# envsentry

[![CI](https://github.com/noryxsetup-prog/envsentry/actions/workflows/ci.yml/badge.svg)](https://github.com/noryxsetup-prog/envsentry/actions/workflows/ci.yml)

> 🇹🇷 envsentry, projelerdeki `.env` dosyalarını kontrol eden hafif bir komut satırı aracıdır. Eksik, tekrar eden veya hatalı yazılmış ayarları bulur, `.env.example` ile uyumsuzlukları gösterir ve dosyaya yanlışlıkla yazılmış gerçek şifre ve API anahtarlarını yakalar.

**Lint `.env` files, validate them against typed `.env.example` schemas, and catch committed secrets.**
Zero dependencies, Python 3.10+.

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
envsentry check -f sarif            # SARIF 2.1.0 for GitHub code scanning
envsentry check --ignore W001,W004  # silence specific rules
envsentry example                   # write .env.example from .env with values blanked
```

Exit codes: `0` clean, `1` findings, `2` usage or file error.

## Typed `.env.example`

Put `@` annotations in comments directly above a key. Your `.env.example`
becomes a schema, and it still works as a normal example file:

```dotenv
# @type url
DATABASE_URL=

# @type port
PORT=

# @type enum:development,staging,production
APP_ENV=

# @optional
# @type url
SENTRY_DSN=
```

```console
$ envsentry check
.env:2: error E005 'PORT' should be a port number (1-65535), got 'http'
.env:3: error E005 'APP_ENV' should be one of development, staging, production, got 'prod'
```

| Type | Accepts |
|------|---------|
| `int`, `float` | numbers |
| `bool` | `true false 1 0 yes no on off` (any case) |
| `port` | 1–65535 |
| `url` | anything with a scheme, e.g. `https://…`, `postgres://…` |
| `email` | `name@domain.tld` |
| `enum:a,b,c` | one of the listed values |
| `regex:<pattern>` | full match of the pattern |

`@optional` keys may be missing from `.env`; if present they are still type-checked.
`envsentry example` keeps annotations when it generates `.env.example`.

## GitHub Action

```yaml
- uses: actions/checkout@v4
- uses: noryxsetup-prog/envsentry@v0.2.0
  with:
    files: .env.example          # files to lint (space-separated)
    secrets: true                # flag real credentials (default true)
    # example: .env.example      # compare against a reference file
    # strict: true               # fail on warnings
    # sarif: envsentry.sarif     # also write SARIF for code scanning
```

To see findings in the **Security → Code scanning** tab, upload the SARIF file:

```yaml
- uses: noryxsetup-prog/envsentry@v0.2.0
  with: { sarif: envsentry.sarif }
- uses: github/codeql-action/upload-sarif@v3
  if: always()
  with: { sarif_file: envsentry.sarif }
```

### Pre-commit

```yaml
repos:
  - repo: https://github.com/noryxsetup-prog/envsentry
    rev: v0.2.0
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
| E005 | error   | Value doesn't match the `@type` declared in `.env.example` |
| E006 | error   | Unknown or malformed annotation in `.env.example` |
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
