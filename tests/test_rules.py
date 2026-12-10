from envsentry import parse_text, run_checks
from envsentry.rules import check_secrets, shannon_entropy


def codes(findings):
    return sorted(f.code for f in findings)


def test_clean_file_has_no_findings():
    assert run_checks(parse_text("DATABASE_URL=postgres://localhost/db\nDEBUG=0\n")) == []


def test_duplicates_and_empty():
    f = run_checks(parse_text("A=1\nB=\nA=2\n"))
    assert codes(f) == ["E003", "W004"]
    dup = next(x for x in f if x.code == "E003")
    assert dup.line == 3 and "line 1" in dup.message


def test_key_style():
    f = run_checks(parse_text("lower=1\n1BAD=2\nOK =3\n"))
    assert codes(f) == ["E002", "W001", "W002"]


def test_against_example():
    env = parse_text("A=1\nEXTRA=2\n", path=".env")
    example = parse_text("A=\nB=\n", path=".env.example")
    f = run_checks(env, example)
    assert codes(f) == ["E004", "W005"]
    assert next(x for x in f if x.code == "E004").key == "B"


def test_secret_patterns():
    env = parse_text(
        "AWS=AKIAABCDEFGHIJKLMNOP\n"
        "GH=ghp_" + "a" * 36 + "\n"
        "API_KEY=changeme\n"
        "NAME=hello\n"
    )
    assert codes(check_secrets(env)) == ["S001", "S001"]


def test_high_entropy_secret():
    env = parse_text("SESSION_SECRET=q9Zr7LxT2mWb8KpV4nYd\nGREETING=q9Zr7LxT2mWb8KpV4nYd\n")
    f = check_secrets(env)
    assert [x.key for x in f] == ["SESSION_SECRET"]


def test_entropy():
    assert shannon_entropy("") == 0
    assert shannon_entropy("aaaa") == 0
    assert round(shannon_entropy("abcd"), 3) == 2.0
