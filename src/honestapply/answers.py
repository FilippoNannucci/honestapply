"""Saved answers: what the user answered once to a standard Application Question, proposed again next time.

The user keeps them in a small YAML file (`data/private/answers.yaml`, git-ignored). Giulia's fictional ones are in
`data/cvs/cv_01_giulia_rossi.answers.yaml`. Each answer gets an id in file order (ANS1, ANS2, ...), so a proposal
can cite it like a CV line (EXP2) or a profile fact (PRF3).

Plain code, no generative model:
  - load_answers      read the file
  - AnswerIndex.find  the saved questions closest in MEANING to a new one (bge-m3 embeddings, as search_cv).
                      Workday's field ids are per-company codes, and the same question comes in other words or
                      in another language, so neither the id nor the exact text can be used.
  - option_for        the saved answer as one of the options of a menu ("Yes" becomes "Sì" on an Italian form)
  - changed_context   did what the answer depends on (the job's country, the company) change since it was saved?
  - same_question     do the saved question and the new one ask the same thing? (NLI both ways, below)

Similarity finds candidates but cannot say "same question". Measured on 24 Nov with bge-m3: "Do you hold a valid
residence permit for the country where the position is based?" scores 0.95 against the saved work-permit question,
MORE than true rewordings of it (0.86-0.89). The agent picks a candidate; code then checks with the NLI model that
each question implies the other (two questions that ask the same thing do). On 13 pairs written by hand: the same
question in other words or in Italian 0.91-0.98; different questions 0.20 or less.
"""
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable

import numpy as np
import yaml
from pydantic import BaseModel, Field

from .normalize import choose_option, simplify
from .search import embed

# Below this similarity a saved question is never shown to the agent. Set on the pairs measured on 24 Nov
# (agent_application_questions note): unrelated questions scored 0.37-0.64, the same question in other words or
# in Italian 0.84-0.88. Between 0.65 and 0.88 the agent judges.
SAVED_MIN = 0.65

DEPENDS_ON = ("job_country", "company")


class JobContext(BaseModel):
    """Where the job is and who is hiring. Read from the posting by agent.job_context, compared by code here."""
    country: str | None = Field(description="The country where the job is based, in English (for example 'Italy'). "
                                            "null if the posting does not say")
    company: str | None = Field(description="The name of the company that is hiring, as written. null if not named")


@dataclass
class SavedAnswer:
    id: str                    # "ANS1"
    question: str              # the question as it was asked when the user answered it
    answer: str                # "Yes"
    depends_on: list[str] = field(default_factory=list)      # "job_country", "company"
    saved_for: dict[str, str] = field(default_factory=dict)  # {"job_country": "Italy"}
    saved_on: str = ""         # "2026-11-10"

    def evidence(self) -> str:
        """What the side panel shows for this id, so the user sees which question the answer was given to."""
        when = [_day(self.saved_on)] if self.saved_on else []
        if "job_country" in self.saved_for:
            when.append(f"for a job in {self.saved_for['job_country']}")
        if "company" in self.saved_for:
            when.append(f"at {self.saved_for['company']}")
        return f'Your saved answer · "{self.question}": {self.answer}' + (f" ({', '.join(when)})" if when else "")


def _day(iso: str) -> str:
    try:
        return f"{date.fromisoformat(iso):%-d %b %Y}"  # "10 Nov 2026"
    except ValueError:
        return iso


def load_answers(path: str | Path) -> list[SavedAnswer]:
    """The saved answers in file order, with their ids. A wrong `depends_on` is an error, not a silent no-check."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    answers = []
    for number, item in enumerate(data.get("answers") or [], 1):
        depends_on = list(item.get("depends_on") or [])
        unknown = [d for d in depends_on if d not in DEPENDS_ON]
        if unknown:
            raise ValueError(f"{path}: answer {number} depends on {unknown}; allowed: {list(DEPENDS_ON)}")
        answers.append(SavedAnswer(id=f"ANS{number}", question=str(item["question"]).strip(),
                                   answer=str(item["answer"]).strip(), depends_on=depends_on,
                                   saved_for={k: str(v) for k, v in (item.get("saved_for") or {}).items()},
                                   saved_on=str(item.get("saved_on") or "")))
    return answers


class AnswerIndex:
    """The saved questions and their vectors, computed once."""

    def __init__(self, answers: list[SavedAnswer], embed_texts: Callable[[list[str]], np.ndarray] = embed):
        self.answers = answers
        self.by_id = {a.id: a for a in answers}
        self._embed = embed_texts
        self.vectors = embed_texts([a.question for a in answers]) if answers else None

    def find(self, question: str, k: int = 3) -> list[tuple[SavedAnswer, float]]:
        """Up to k saved answers whose question is closest in meaning, with their similarity. Never below SAVED_MIN."""
        if not self.answers:
            return []
        similarities = self.vectors @ self._embed([question])[0]
        best = np.argsort(-similarities)[:k]
        return [(self.answers[i], float(similarities[i])) for i in best if similarities[i] >= SAVED_MIN]


# ---------------------------------------------------------------- the saved answer as an option of a menu

YES = {"yes", "si", "oui", "ja", "sim", "y"}
NO = {"no", "non", "nein", "nao", "n"}


def option_for(answer: str, options: list[str]) -> str | None:
    """The option that says the same as the saved answer. Free text (no options): the answer itself.
    None if no option clearly matches: then the user chooses."""
    if not options:
        return answer
    found = choose_option(answer, options)
    if found:
        return found
    first_word = (simplify(answer).split() or [""])[0]
    for words in (YES, NO):
        if first_word in words:  # "Yes" on a form whose options are "Sì" / "No"
            same = [o for o in options if (simplify(o).split() or [""])[0] in words]
            return same[0] if len(same) == 1 else None
    return None


# ---------------------------------------------------------------- is it the same question?

SAME_QUESTION_MIN = 0.8  # as faithfulness.ENTAILMENT_MIN; the 13 pairs of 24 Nov split at 0.20 / 0.91


def same_question(saved: str, new: str) -> float:
    """How surely each question implies the other: the smaller of the two NLI entailments (0..1).
    A broader new question ("a relative at the company OR ITS CLIENTS") scores low, and should: the saved
    answer may not cover it. The NLI model is loaded only when a saved answer is used."""
    from .faithfulness import nli
    return min(nli(saved, new)["entailment"], nli(new, saved)["entailment"])


# ---------------------------------------------------------------- did the context of the answer change?

COUNTRY_NAMES = {"italia": "italy", "deutschland": "germany", "germania": "germany", "schweiz": "switzerland",
                 "suisse": "switzerland", "svizzera": "switzerland", "espana": "spain", "spagna": "spain",
                 "francia": "france", "uk": "united kingdom", "great britain": "united kingdom",
                 "england": "united kingdom", "regno unito": "united kingdom", "usa": "united states",
                 "us": "united states", "united states of america": "united states", "paesi bassi": "netherlands",
                 "the netherlands": "netherlands", "nederland": "netherlands", "osterreich": "austria"}
LEGAL_FORMS = {"s r l", "srl", "s p a", "spa", "ltd", "limited", "gmbh", "ag", "inc", "llc", "plc", "sa", "s a", "bv"}


def _country(name: str) -> str:
    plain = simplify(name)
    return COUNTRY_NAMES.get(plain, plain)


def _company(name: str) -> str:
    plain = f" {simplify(name)} "
    for form in sorted(LEGAL_FORMS, key=len, reverse=True):
        plain = plain.replace(f" {form} ", " ")
    return " ".join(plain.split())


def changed_context(answer: SavedAnswer, job: JobContext) -> str | None:
    """Why the saved answer may not hold for this job, or None if nothing it depends on changed."""
    for key in answer.depends_on:
        was = answer.saved_for.get(key)
        now = job.country if key == "job_country" else job.company
        what = "the country of the job" if key == "job_country" else "the company"
        if not was:
            return f"this answer depends on {what}, but your file does not say for which one you gave it"
        if not now:
            return f"you gave it for {was}, and HonestApply could not read {what} of this posting"
        same = _country(was) == _country(now) if key == "job_country" else _company(was) == _company(now)
        if not same:
            return (f"you gave it for a job in {was}; this job is in {now}" if key == "job_country"
                    else f"you gave it for {was}; this application is for {now}")
    return None
