import json

import pytest

from spcheck.cli import main
from spcheck.loader import load_csv, scan_directory
from spcheck.models import Item, Severity
from spcheck.rules import run_rules


def rules_hit(items, **kw):
    return {(i.rule, i.severity) for i in run_rules(items, **kw)}


def test_clean_item_has_no_issues():
    assert run_rules([Item("HR/Leave Policy.docx", 100)]) == []


def test_invalid_char_and_reserved_names():
    hits = rules_hit([Item("A/Q1: Budget.xlsx"), Item("A/desktop.ini"), Item("A/~$tmp.docx")])
    assert ("invalid_names", Severity.ERROR) in hits
    msgs = [i.message for i in run_rules([Item("A/desktop.ini"), Item("A/~$tmp.docx")])]
    assert len(msgs) == 2


def test_trailing_space_and_period():
    assert ("invalid_names", Severity.ERROR) in rules_hit([Item("A/name ."), Item("A/b ")])


def test_path_length_uses_base_length():
    item = Item("x" * 300)
    assert run_rules([item], base_length=0) == []
    assert ("path_length", Severity.ERROR) in rules_hit([item], base_length=150)
    assert ("path_length", Severity.WARNING) in rules_hit([Item("x" * 365)])


def test_file_size_thresholds():
    gb = 1024**3
    assert ("file_size", Severity.WARNING) in rules_hit([Item("a.zip", 3 * gb)])
    assert ("file_size", Severity.ERROR) in rules_hit([Item("a.zip", 300 * gb)])
    assert run_rules([Item("big", 3 * gb, is_folder=True)]) == []


def test_case_duplicates_only_within_same_folder():
    assert ("case_duplicates", Severity.ERROR) in rules_hit([Item("A/x.docx"), Item("A/X.DOCX")])
    assert run_rules([Item("A/x.docx"), Item("B/X.docx")]) == []


def test_folder_depth_warning():
    assert ("folder_depth", Severity.WARNING) in rules_hit([Item("/".join("abcdefghij") + "/f.txt")])


def test_only_filter():
    issues = run_rules([Item("A/x?.docx"), Item("a" * 500)], only={"invalid_names"})
    assert {i.rule for i in issues} == {"invalid_names"}


def test_load_csv_errors(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("name\nfoo\n")
    with pytest.raises(ValueError, match="path"):
        load_csv(bad)
    bad.write_text("path,size_bytes\nfoo,abc\n")
    with pytest.raises(ValueError, match="line 2"):
        load_csv(bad)


def test_scan_directory(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "a.txt").write_text("hello")
    items = scan_directory(tmp_path)
    assert {i.path for i in items} == {"sub", "sub/a.txt"}


def test_cli_exit_codes_and_report(tmp_path, capsys):
    out = tmp_path / "r.json"
    rc = main(["--csv", "sample_data/items.csv", "--base-length", "60", "--out", str(out)])
    assert rc == 1
    assert "errors" in capsys.readouterr().out
    assert json.loads(out.read_text())
    ok = tmp_path / "ok.csv"
    ok.write_text("path,size_bytes\nA/b.txt,5\n")
    assert main(["--csv", str(ok)]) == 0
    assert main(["--csv", str(tmp_path / "missing.csv")]) == 2


def test_html_report(tmp_path):
    out = tmp_path / "r.html"
    assert main(["--csv", "sample_data/items.csv", "--base-length", "60", "--out", str(out)]) == 1
    page = out.read_text(encoding="utf-8")
    assert "<table" in page and "invalid_names" in page and "11 items checked" in page


def test_html_report_escapes_markup(tmp_path):
    from spcheck.report import render_html
    from spcheck.models import Issue, Severity
    page = render_html([Issue("invalid_names", Severity.ERROR, "<script>x</script>.docx", "bad <b>")], 1)
    assert "<script>x</script>" not in page and "&lt;script&gt;" in page
