import json

from envsentry.cli import main


def test_check_ok(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("A=1\n")
    assert main(["check", "--no-color"]) == 0
    assert "no problems" in capsys.readouterr().out


def test_check_uses_example_by_default(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("A=1\n")
    (tmp_path / ".env.example").write_text("A=\nB=\n")
    assert main(["check", "-f", "json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data[0]["code"] == "E004" and data[0]["key"] == "B"


def test_strict_and_ignore(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("A=\n")
    assert main(["check"]) == 0
    assert main(["check", "--strict"]) == 1
    assert main(["check", "--strict", "--ignore", "w004"]) == 0


def test_missing_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["check", "nope.env"]) == 2


def test_example_generation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("A=secret\nB=2\nA=3\n")
    assert main(["example"]) == 0
    assert (tmp_path / ".env.example").read_text() == "A=\nB=\n"
