import json

import pytest

from envsentry import parse_text, run_checks
from envsentry.cli import main
from envsentry.schema import SchemaError, parse_type

EXAMPLE = """\
# Database
# @type url
DATABASE_URL=

# @type port
PORT=

# @type enum:development,production
APP_ENV=

# @optional
# @type url
SENTRY_DSN=

# just a comment, not an annotation
DEBUG=
"""


def codes(findings):
    return sorted(f.code for f in findings)


def test_annotations_attach_to_next_key_only():
    ex = parse_text(EXAMPLE)
    by_key = {e.key: e.annotations for e in ex.entries}
    assert by_key["DATABASE_URL"] == ("type url",)
    assert by_key["SENTRY_DSN"] == ("optional", "type url")
    assert by_key["DEBUG"] == ()


def test_blank_line_drops_pending_annotations():
    ex = parse_text("# @type int\n\nA=\n")
    assert ex.entries[0].annotations == ()


def test_valid_env_passes():
    env = parse_text("DATABASE_URL=postgres://u@h/db\nPORT=8080\nAPP_ENV=production\nDEBUG=1\n")
    assert run_checks(env, parse_text(EXAMPLE)) == []


def test_type_mismatches():
    env = parse_text("DATABASE_URL=localhost\nPORT=99999\nAPP_ENV=prod\nDEBUG=1\n")
    f = run_checks(env, parse_text(EXAMPLE))
    assert codes(f) == ["E005", "E005", "E005"]
    assert any("one of development, production" in x.message for x in f)


def test_optional_key_may_be_missing_but_still_typed():
    env = parse_text("DATABASE_URL=https://x\nPORT=1\nAPP_ENV=development\nDEBUG=\nSENTRY_DSN=nope\n")
    f = run_checks(env, parse_text(EXAMPLE))
    assert [(x.code, x.key) for x in f if x.code.startswith("E")] == [("E005", "SENTRY_DSN")]


def test_bad_annotation_is_reported_on_example():
    ex = parse_text("# @type banana\nA=\n# @frobnicate\nB=\n", path=".env.example")
    f = run_checks(parse_text("A=1\nB=2\n"), ex)
    assert codes(f) == ["E006", "E006"]
    assert {x.path for x in f} == {".env.example"}


@pytest.mark.parametrize("spec,good,bad", [
    ("int", "-42", "4.2"),
    ("float", "4.2", "four"),
    ("bool", "Yes", "maybe"),
    ("port", "443", "0"),
    ("url", "https://a.b", "a.b"),
    ("email", "a@b.co", "a@b"),
    ("enum:x,y", "y", "z"),
    ("regex:[a-z]{3}", "abc", "abcd"),
])
def test_types(spec, good, bad):
    rule = parse_type(spec)
    assert rule.check(good) and not rule.check(bad)


def test_unknown_type():
    with pytest.raises(SchemaError):
        parse_type("banana")


def test_sarif_output(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("PORT=abc\n")
    (tmp_path / ".env.example").write_text("# @type port\nPORT=\n")
    assert main(["check", "-f", "sarif"]) == 1
    sarif = json.loads(capsys.readouterr().out)
    result = sarif["runs"][0]["results"][0]
    assert sarif["version"] == "2.1.0"
    assert result["ruleId"] == "E005"
    assert result["locations"][0]["physicalLocation"]["region"]["startLine"] == 1


def test_example_keeps_annotations(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("# @type port\nPORT=8080\nNAME=x\n")
    assert main(["example"]) == 0
    assert (tmp_path / ".env.example").read_text() == "# @type port\nPORT=\nNAME=\n"
