"""Saved answers (answers.py): the file, matching by meaning, the option of a menu, the context check. No model."""
import numpy as np
import pytest

from honestapply import config
from honestapply.answers import (SAVED_MIN, AnswerIndex, JobContext, SavedAnswer, changed_context, load_answers,
                                 option_for)

GIULIA = config.ROOT / "data/cvs/cv_01_giulia_rossi.answers.yaml"


def test_giulia_file():
    answers = load_answers(GIULIA)
    assert [a.id for a in answers] == ["ANS1", "ANS2", "ANS3", "ANS4"]
    work = answers[0]
    assert (work.answer, work.depends_on, work.saved_for, work.saved_on) == (
        "Yes", ["job_country"], {"job_country": "Italy"}, "2026-11-10")
    assert work.evidence() == ('Your saved answer · "Do you possess a valid work permit in the country where the '
                               'position is based?": Yes (10 Nov 2026, for a job in Italy)')
    assert answers[1].depends_on == [] and answers[1].evidence().endswith(": No (10 Nov 2026)")


def test_a_wrong_depends_on_is_an_error(tmp_path):
    path = tmp_path / "answers.yaml"
    path.write_text("answers:\n  - {question: 'Work permit?', answer: 'Yes', depends_on: [country]}\n")
    with pytest.raises(ValueError, match="depends on"):
        load_answers(path)


def fake_embed(table: dict[str, list[float]]):
    def embed(texts):
        vectors = np.array([table[t] for t in texts], dtype=float)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    return embed


def test_find_by_meaning_never_below_the_floor():
    work = SavedAnswer("ANS1", "work permit?", "Yes")
    compete = SavedAnswer("ANS2", "non-compete?", "No")
    embed = fake_embed({"work permit?": [1, 0, 0], "non-compete?": [0, 1, 0],
                        "authorised to work?": [0.9, 0.3, 0.3], "salary?": [0.2, 0.2, 1]})
    index = AnswerIndex([work, compete], embed)
    hits = index.find("authorised to work?")
    assert [a.id for a, _ in hits] == ["ANS1"]  # non-compete scores ~0.3: never shown
    assert hits[0][1] >= SAVED_MIN
    assert index.find("salary?") == []
    assert AnswerIndex([], embed).find("salary?") == []


@pytest.mark.parametrize("answer, options, expected", [
    ("Yes", ["Yes", "No"], "Yes"),
    ("No", ["Yes", "No", "I do not wish to answer"], "No"),
    ("Yes", ["Sì", "No"], "Sì"),           # an Italian form
    ("No", ["Oui", "Non"], "Non"),
    ("Yes", ["Yes, I do", "No, I don't"], "Yes, I do"),
    ("Maybe", ["Yes", "No"], None),        # not an option: the user chooses
    ("Any country of the European Union", [], "Any country of the European Union"),  # free text
])
def test_option_for(answer, options, expected):
    assert option_for(answer, options) == expected


WORK = SavedAnswer("ANS1", "work permit?", "Yes", ["job_country"], {"job_country": "Italy"})
RELATIVE = SavedAnswer("ANS3", "relative?", "No", ["company"], {"company": "Fictional Retail S.p.A."})


def test_context_same():
    assert changed_context(WORK, JobContext(country="Italia", company="X")) is None  # same country, other language
    assert changed_context(RELATIVE, JobContext(country="Italy", company="Fictional Retail SpA")) is None
    assert changed_context(SavedAnswer("ANS2", "q", "No"), JobContext(country=None, company=None)) is None


def test_context_changed():
    assert "this job is in Switzerland" in changed_context(WORK, JobContext(country="Switzerland", company="X"))
    assert "Example Consulting" in changed_context(RELATIVE, JobContext(country="Italy",
                                                                        company="Example Consulting S.r.l."))
    # not knowing is not "the same": the user checks
    assert "could not read" in changed_context(WORK, JobContext(country=None, company="X"))
    assert "does not say" in changed_context(SavedAnswer("A", "q", "Yes", ["job_country"]),
                                             JobContext(country="Italy", company=None))
