"""faithfulness_check on the 22 hand-written pairs (tests/fixtures/nli_pairs.yaml).

    uv run pytest -m nli -s        # -s prints the score of every pair

The pairs were written before the model saw them; the threshold was then set on them, so this is the
calibration set: it shows the check works on these, not how often it is right on new text.
"""
import pytest
import yaml

from honestapply.faithfulness import ENTAILMENT_MIN, faithfulness_check, numbers

from conftest import FIXTURES

PAIRS = yaml.safe_load((FIXTURES / "nli_pairs.yaml").read_text(encoding="utf-8"))["pairs"]


def test_numbers():
    assert numbers("AUC 0.84 on 50k rows, 40 stores") == {"0.84", "50", "40"}
    assert numbers("7,5 all'IELTS") == {"7.5"}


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
