"""faithfulness_check on the 22 hand-written pairs (tests/fixtures/nli_pairs.yaml).

    uv run pytest -m nli -s        # -s prints the score of every pair

The pairs were written before the model saw them; the threshold was then set on them, so this is the
calibration set: it shows the check works on these, not how often it is right on new text.
"""
import pytest
import yaml

from honestapply.faithfulness import ENTAILMENT_MIN, entries_of, faithfulness_check, numbers

from conftest import FIXTURES

PAIRS = yaml.safe_load((FIXTURES / "nli_pairs.yaml").read_text(encoding="utf-8"))["pairs"]


def test_numbers():
    assert numbers("AUC 0.84 on 50k rows, 40 stores") == {"0.84", "50000", "40"}
    assert numbers("7,5 all'IELTS") == {"7.5"}
    # one number, four ways to write it (suggestion 4 of evals/faithfulness_heldout_results.md)
    assert numbers("50k") == numbers("50,000") == numbers("50.000") == numbers("50000") == {"50000"}
    assert numbers("GPA 28,5/30") == numbers("GPA 28.5/30") == {"28.5", "30"}
    assert numbers("AUC 0.840") == {"0.84"}                      # a decimal, not eight hundred and forty
    assert numbers("Jun–Sep 2024, 105/110, C1") == {"2024", "105", "110", "1"}
    assert numbers("50 rows") != numbers("50k rows")             # fifty is not fifty thousand


def test_cited_lines_are_grouped_by_cv_entry(cv_lines):
    line = {l.id: l for l in cv_lines}
    groups = lambda *ids: [[l.id for l in entry] for entry in entries_of([line[i] for i in ids])]
    assert groups("EXP2", "EXP3") == [["EXP2", "EXP3"]]            # two bullets of the same job
    assert groups("EXP1", "EXP2") == [["EXP1", "EXP2"]]            # a job and one of its bullets
    assert groups("SKL1", "SKL2") == [["SKL1", "SKL2"]]            # the skills section is one list
    assert groups("SKL1", "PRJ1") == [["SKL1"], ["PRJ1"]]          # a skill line and a project: two entries
    assert groups("EDU1", "EDU2") == [["EDU1"], ["EDU2"]]          # two degrees
    assert groups("EXP2", "EXP6") == [["EXP2"], ["EXP6"]]          # bullets of two different jobs


def test_one_sentence_one_cv_entry(cv_lines, monkeypatch):
    """No model here: a stand-in NLI that says yes only when the premise holds BOTH facts of the sentence.
    Joined, the skills line and the project would "support" it; no single entry does, so it is refused."""
    import honestapply.faithfulness as f
    line = {l.id: l for l in cv_lines}
    both = lambda premise, hypothesis: {"entailment": 0.95 if "Power BI" in premise and "churn" in premise else 0.05,
                                        "neutral": 0.0, "contradiction": 0.0}
    monkeypatch.setattr(f, "nli", both)
    fused = faithfulness_check("Built the churn prediction model in Power BI.", [line["SKL1"], line["PRJ1"]])
    assert not fused.ok and "no single CV entry" in fused.reason
    # the same stand-in, a sentence that one entry supports by itself: accepted, whatever else is cited with it
    monkeypatch.setattr(f, "nli", lambda premise, hypothesis: {"entailment": 0.95 if "churn" in premise else 0.05,
                                                               "neutral": 0.0, "contradiction": 0.0})
    assert faithfulness_check("Predicted customer churn with a random forest.", [line["SKL1"], line["PRJ1"]]).ok


@pytest.mark.nli
@pytest.mark.parametrize("pair", PAIRS, ids=[p["why"] + ": " + p["text"][:40] for p in PAIRS])
def test_pair(pair, cv_lines):
    by_id = {line.id: line for line in cv_lines}
    verdict = faithfulness_check(pair["text"], [by_id[i] for i in pair["ids"]])
    print(f"\n  entailment {verdict.entailment:.2f} (needed {ENTAILMENT_MIN}) · ok={verdict.ok} · {verdict.reason}")
    assert verdict.ok == pair["faithful"]


@pytest.mark.nli
def test_a_copy_of_a_cv_line_always_passes(cv_lines):
    for line in cv_lines:
        assert faithfulness_check(line.text, [line]).ok
