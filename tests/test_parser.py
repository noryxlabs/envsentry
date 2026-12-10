from envsentry import parse_text


def test_basic_assignments():
    env = parse_text("A=1\nB = two\n# comment\n\nexport C=3\n")
    assert env.as_dict() == {"A": "1", "B": "two", "C": "3"}
    assert [e.line for e in env.entries] == [1, 2, 5]
    assert env.errors == []


def test_quotes_and_escapes():
    env = parse_text('A="hello\\nworld"\nB=\'raw\\n\'\nC="has # hash"\n')
    d = env.as_dict()
    assert d["A"] == "hello\nworld"
    assert d["B"] == "raw\\n"
    assert d["C"] == "has # hash"


def test_inline_comment_needs_whitespace():
    env = parse_text("A=foo # note\nB=foo#bar\n")
    assert env.as_dict() == {"A": "foo", "B": "foo#bar"}


def test_empty_value():
    env = parse_text("A=\nB=''\n")
    assert env.as_dict() == {"A": "", "B": ""}


def test_errors_are_reported_with_lines():
    env = parse_text('OK=1\nNOEQUALS\nBAD="open\n=x\nC="a" junk\n')
    assert [(e.line, e.message.split()[0]) for e in env.errors] == [
        (2, "missing"), (3, "unterminated"), (4, "empty"), (5, "unexpected"),
    ]
    assert env.keys() == ["OK"]


def test_escaped_quote_inside_double_quotes():
    env = parse_text('A="say \\"hi\\""\n')
    assert env.as_dict()["A"] == 'say "hi"'
