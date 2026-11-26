"""evals/compare_labels.py on small workbooks built here (never the real CB and FN files), with a fake embedding."""
import sys

import numpy as np
import pytest
import yaml
from openpyxl import Workbook

from honestapply import config

sys.path.insert(0, str(config.ROOT / "evals"))
import compare_labels as cl  # noqa: E402

HEADER = ["#", "Requirement (short, English)", "Kind", "Status",
          "Evidence from the CV (copy the words; empty if missing)", "Notes / doubts"]
CHECK_HEADER = HEADER + ["Agree?", "Why / correction"]

# fake embedding: texts with the same "topic" get the same vector, so they pair; everything else is orthogonal
TOPICS = {"SQL": 0, "Python": 1, "English": 2, "German": 3, "Excel": 4, "Tableau": 5}


def fake_embed(texts):
    vectors = np.zeros((len(texts), len(TOPICS) + len(texts)))
    for i, t in enumerate(texts):
        topic = next((k for name, k in TOPICS.items() if name.lower() in t.lower()), None)
        vectors[i, topic if topic is not None else len(TOPICS) + i] = 1
    return vectors


def no_embed(texts):
    raise AssertionError("embed must not be called")


def add_sheet(wb, case, rows, minutes="15", check=False, question=None):
    """A case sheet with the real layout: title, links, Minutes spent in A4/C4, header row 8, e.g. row 9."""
    ws = wb.create_sheet(case)
    ws["A1"] = f"Case {case} – test posting – label"
    ws["A2"], ws["C2"] = "Posting (formatted):", "https://example.org/posting"
    ws["A4"] = "Minutes spent:"
    if minutes:
        ws["C4"] = minutes
    ws["A5"] = "One row per requirement. Fill only the yellow cells."
    if question:
        ws["A6"], ws["E6"] = question
    for col, h in enumerate(CHECK_HEADER if check else HEADER, start=1):
        ws.cell(row=8, column=col, value=h)
    for col, v in enumerate(["e.g.", "Driving licence (category B)", "nice_to_have", "missing", "",
                             "example row – it shows the format only"], start=1):
        ws.cell(row=9, column=col, value=v)
    for n in range(1, 26):   # numbered empty rows, like the templates
        ws.cell(row=9 + n, column=1, value=n)
    for n, values in enumerate(rows):
        for col, v in enumerate(values, start=2):
            ws.cell(row=10 + n, column=col, value=v)
    return ws


def save(folder, labeller, sheets):
    wb = Workbook()
    wb.active.title = "Guide"
    wb.create_sheet("CV")
    for args in sheets:
        add_sheet(wb, **args)
    wb.save(folder / f"{labeller}_labels.xlsx")


DRAFT = [("Good knowledge of SQL", "must_have", "covered", "SQL in skills"),
         ("Fluent German (C1 or above)", "must_have", "missing", None)]


@pytest.fixture
def folder(tmp_path):
    """XX and YY label T1 (both finished), T4 (YY has not started) and the check case E1."""
    save(tmp_path, "XX", [
        {"case": "T1", "rows": [("SQL", "must_have", "covered", "SQL (PostgreSQL)"),
                                ("Python for data analysis", "nice_to_have", "covered", "Python (pandas)"),
                                ("Fluent English", "must_have", "covered", "English C1"),
                                ("Excel and PowerPoint", "must_have", "covered", "Excel")]},
        {"case": "T4", "rows": [("Secret requirement of XX", "must_have", "missing", None)]},
        {"case": "E1", "check": True, "minutes": "10",
         "rows": [DRAFT[0] + (None, "yes"),
                  ("Fluent German (C1 or above)", "must_have", "partial", "German B1", None, "no",
                   "the CV has German B1"),
                  ("Python", "nice_to_have", "covered", "Python (pandas)", "added by me", None)]},
    ])
    save(tmp_path, "YY", [
        {"case": "T1", "rows": [("Good knowledge of SQL", "must_have", "covered", "SQL in skills"),    # renamed
                                ("Python", "nice_to_have", "partial", "Python (pandas)"),             # other status
                                ("English, fluent", "must_have", "covered", "English C1")]},          # no Excel row
        {"case": "T4", "rows": [], "minutes": None},
        {"case": "E1", "check": True, "minutes": "12",
         "rows": [DRAFT[0] + (None, "yes"), DRAFT[1] + (None, "yes")]},
    ])
    cases = tmp_path / "cases.yaml"
    cases.write_text(yaml.safe_dump({"cases": [
        {"id": "E1", "expected": {"requirements": [{"text": t} for t, *_ in DRAFT]}},
        {"id": "T1", "expected": {"requirements": "TODO"}},
        {"id": "T4", "expected": {"requirements": "TODO"}}]}), encoding="utf-8")
    return tmp_path


def run(folder, **kw):
    args = {"only_case": None, "threshold": 0.75, "dry_run": False, "embed": fake_embed} | kw
    return cl.run(folder, folder / "cases.yaml", **args)


def test_counts_renamed_status_and_missing_row(folder):
    text, _ = run(folder, only_case="T1")
    # pairs: SQL, Python (status differs), English; Excel only XX → 2 of 4
    assert "| T1 | XX, YY | 2 of 4 |" in text
    assert "different status" in text and "only XX listed it" in text
    alignment = yaml.safe_load((folder / "alignment.yaml").read_text(encoding="utf-8"))
    assert [(p["XX"], p["YY"]) for p in alignment["T1"]["pairs"]] == [(10, 10), (11, 11), (12, 12)]
    assert alignment["T1"]["only_XX"] == [{"row": 13, "text": "Excel and PowerPoint"}]


def test_kappa_by_hand():
    # 3 pairs: (covered, covered), (covered, partial), (covered, covered)
    # observed 2/3; marginals XX: covered 1; YY: covered 2/3, partial 1/3 → expected 2/3 → kappa 0
    assert cl.cohen_kappa([("covered", "covered"), ("covered", "partial"), ("covered", "covered")]) == pytest.approx(0)
    # 4 pairs, two categories, perfect agreement → 1
    assert cl.cohen_kappa([("covered", "covered"), ("missing", "missing")] * 2) == pytest.approx(1)
    # (c,c) (c,m) (m,m) (m,m): po = 3/4, pe = 1/2·1/4 + 1/2·3/4 = 1/2 → 0.5
    assert cl.cohen_kappa([("covered", "covered"), ("covered", "missing"),
                           ("missing", "missing"), ("missing", "missing")]) == pytest.approx(0.5)
    assert cl.cohen_kappa([]) is None
    assert cl.cohen_kappa([("covered", "covered")]) is None


def test_unfinished_sheet_waits_and_shows_nothing(folder):
    text, written = run(folder, only_case="T4")
    assert "T4: waiting for YY" in text
    assert "Secret requirement" not in text
    assert written == []
    assert not any((folder / name).exists() for name in ("alignment.yaml", "agreement.md", "agreed_draft.yaml"))


def test_check_case_counts_agree_no_separately(folder):
    text, _ = run(folder, only_case="E1")
    # labeller vs labeller: SQL same; German partial vs missing; Python only XX → 2 of 3
    assert "| E1 | XX, YY | 2 of 3 |" in text
    assert "XX: 1 of 2, YY: 0 of 2" in text
    assert "the CV has German B1" in text
    assert "1 rows added" in text


def test_check_sheet_with_empty_agree_is_not_finished(folder):
    save(folder, "YY", [{"case": "E1", "check": True, "rows": [DRAFT[0] + (None, "yes"), DRAFT[1] + (None, None)]}])
    text, _ = run(folder, only_case="E1")
    assert "E1: waiting for YY" in text
    assert "German B1" not in text


def test_alignment_file_wins_over_embeddings(folder):
    edited = "# corrected by hand\nT1:\n  labellers: [XX, YY]\n  pairs:\n  - {XX: 10, YY: 10}\n  - {XX: 13, YY: 12}\n"
    (folder / "alignment.yaml").write_text(edited, encoding="utf-8")
    text, _ = run(folder, only_case="T1", embed=no_embed)
    # pairs SQL/SQL and Excel/English (same kind and status); Python XX, Python YY, English XX alone → 3 of 5
    assert "| T1 | XX, YY | 3 of 5 |" in text
    assert (folder / "alignment.yaml").read_text(encoding="utf-8") == edited   # never rewritten


def test_sheet_that_is_not_a_case_is_skipped_with_a_note(folder, capsys):
    # like Chiara's "Confronto CB-LE": no Requirement header, would be an error if it were read
    from openpyxl import load_workbook
    for labeller in ("XX", "YY"):
        path = folder / f"{labeller}_labels.xlsx"
        wb = load_workbook(path)
        wb.create_sheet("Confronto XX-YY")["A1"] = "Caso"
        wb.save(path)
    text, _ = run(folder, only_case="T1")
    assert "| T1 | XX, YY | 2 of 4 |" in text
    assert "Confronto" not in text
    err = capsys.readouterr().err.splitlines()
    assert err == ["skipped sheet 'Confronto XX-YY' in XX_labels.xlsx: not a case id in cases.yaml",
                   "skipped sheet 'Confronto XX-YY' in YY_labels.xlsx: not a case id in cases.yaml"]


def test_missing_header_is_a_clear_error(tmp_path):
    wb = Workbook()
    wb.active.title = "Guide"
    add_sheet(wb, "T1", [("SQL", "must_have", "covered", "SQL")])
    wb["T1"]["D8"] = "State"
    wb.save(tmp_path / "XX_labels.xlsx")
    with pytest.raises(SystemExit, match="sheet T1 in XX_labels.xlsx: no 'Status' header in row 8"):
        cl.main(["--folder", str(tmp_path), "--cases", str(tmp_path / "none.yaml"), "--dry-run"])


def test_dry_run_writes_no_file(folder):
    run(folder, dry_run=True)
    assert sorted(p.name for p in folder.iterdir()) == ["XX_labels.xlsx", "YY_labels.xlsx", "cases.yaml"]


def test_agreed_draft_marks_disagreements(folder):
    run(folder)
    draft = (folder / "agreed_draft.yaml").read_text(encoding="utf-8")
    data = yaml.safe_load(draft)   # still valid YAML with the comments
    assert [r["text"] for r in data["T1"]["requirements"]] == [
        "SQL", "Python for data analysis", "Fluent English", "Excel and PowerPoint"]
    lines = draft.splitlines()
    assert "# TODO: agree" in next(line for line in lines if "Python for data analysis" in line)
    assert "# TODO: agree. Only XX listed it" in next(line for line in lines if "Excel and PowerPoint" in line)
    assert "TODO" not in next(line for line in lines if '"Fluent English"' in line)
    assert "T4" not in data
    assert not (folder / "cases.yaml").read_text(encoding="utf-8").count("TODO: agree")
