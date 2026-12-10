# Changelog

## 0.2.0

- Typed `.env.example`: `@type` (int, float, bool, port, url, email, enum, regex) and `@optional` annotations, with new rules E005 and E006.
- SARIF 2.1.0 output (`-f sarif`) for GitHub code scanning.
- Reusable GitHub Action (`uses: noryxsetup-prog/envsentry@v0.2.0`).
- `envsentry example` keeps annotations.

## 0.1.0

- First release: parser, syntax/duplicate/empty checks, `.env.example` sync, secret detection, JSON output, pre-commit hook.
