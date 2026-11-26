"""faithfulness_check: does a generated sentence say only what the CV lines it cites say?

A sentence copied word for word from a cited line is faithful by definition. Any other sentence must pass two checks:
  1. NLI (Lecture 5): an encoder reads the CV lines (the premise) and the sentence (the hypothesis) together and
     answers entailment / neutral / contradiction. We keep the sentence only if entailment is high enough.
     Model: mDeBERTa-v3 trained on XNLI, multilingual (an Italian sentence against an English CV works),
     about 280M parameters, run locally with Hugging Face transformers. It is a classifier: it cannot invent text.
  2. Numbers (plain code): every number in the sentence must be in the cited lines. NLI models are weak on
     numbers ("40 stores" vs "50 stores"); a regular expression is not.

One sentence, one CV entry. If a sentence cites lines of different entries (a skill line and a project), ONE of those
entries must support it by itself. Joined into one text, the lines would let the model connect facts the CV never
connects: "Built the churn model in Power BI" passed from the skills line plus the churn project. That was the one
miss of the held-out test (evals/faithfulness_heldout_results.md, suggestion 1); suggestion 4 is the number formats.
"""
import os
import re
from dataclasses import dataclass
from functools import lru_cache

from .cv import CVLine

NLI_MODEL = os.getenv("NLI_MODEL", "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7")
# Set on the 22 hand-written pairs in tests/fixtures/nli_pairs.yaml (20 Nov): the faithful ones scored 0.97 or more,
# the others 0.19 or less. Any value in between separates them; we take a high one because a wrong "no" only costs
# a rewrite, while a wrong "yes" puts an invented claim in the application.
ENTAILMENT_MIN = 0.8


@dataclass
class Verdict:
    ok: bool
    entailment: float     # 0..1, from the NLI model
    contradiction: float  # 0..1
    reason: str           # why it failed; "" when ok


@lru_cache(maxsize=1)
def _model():
    """Loaded once, at the first check (a few seconds). torch is imported here so the rest starts fast."""
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(NLI_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(NLI_MODEL).eval()
    return torch, tokenizer, model


def nli(premise: str, hypothesis: str) -> dict[str, float]:
    """The three probabilities, e.g. {'entailment': 0.97, 'neutral': 0.02, 'contradiction': 0.01}."""
    torch, tokenizer, model = _model()
    inputs = tokenizer(premise, hypothesis, truncation=True, max_length=512, return_tensors="pt")
    with torch.no_grad():
        probabilities = torch.softmax(model(**inputs).logits[0], dim=-1)
    return {model.config.id2label[i].lower(): float(p) for i, p in enumerate(probabilities)}


def premise_of(lines: list[CVLine]) -> str:
    """The cited CV lines as one text. The job a bullet belongs to is written once, before its bullets."""
    parts = []
    for line in lines:
        if line.context and line.context not in parts:
            parts.append(line.context)
        parts.append(line.text)
    return " ".join(parts)


def numbers(text: str) -> set[str]:
    """The numbers in a text, each written one way only: 'AUC 0.84 on 50k rows, 40 stores' → {'0.84', '50000', '40'}.
    So "50k", "50,000", "50.000" and "50000" are the same number, and "28,5" is 28.5."""
    found = set()
    for token in re.findall(r"\d+(?:[.,]\d+)*(?:k\b)?", text, re.IGNORECASE):
        thousands = token[-1] in "kK"
        parts = re.split(r"[.,]", token.rstrip("kK"))
        if len(parts) > 1 and parts[0] != "0" and all(len(part) == 3 for part in parts[1:]):
            value = float("".join(parts))                         # "50,000" or "50.000": the marks separate thousands
        elif len(parts) <= 2:
            value = float(".".join(parts))                        # "28,5" or "0.84": the mark is the decimal point
        else:
            found.add(token)                                      # not a number we can read ("1.2.3"): compared as written
            continue
        value = value * 1000 if thousands else value
        found.add(str(int(value)) if value == int(value) else repr(value))
    return found


LISTS = ("skills", "languages")  # sections whose lines are one list, not separate entries


def entries_of(lines: list[CVLine]) -> list[list[CVLine]]:
    """The cited lines grouped by CV entry: a job with its bullets, a degree, a project; skills and languages as a whole."""
    groups: dict[str, list[CVLine]] = {}
    for line in lines:
        key = line.context or (line.section if line.section.lower() in LISTS else line.text)
        groups.setdefault(key, []).append(line)
    return list(groups.values())


def _plain(text: str) -> str:
    return " ".join(text.lower().rstrip(".").split())


def faithfulness_check(sentence: str, lines: list[CVLine]) -> Verdict:
    entries = entries_of(lines)
    if len(entries) > 1:  # lines of several CV entries: one of them must say it by itself
        verdicts = [_check(sentence, entry) for entry in entries]
        best = max(verdicts, key=lambda verdict: (verdict.ok, verdict.entailment))
        if best.ok:
            return best
        return Verdict(False, best.entailment, best.contradiction,
                       f"no single CV entry among those cited says this by itself (best entailment {best.entailment:.2f}); "
                       "a sentence must come from one job, degree or project")
    return _check(sentence, lines)


def _check(sentence: str, lines: list[CVLine]) -> Verdict:
    """The two checks, against the lines of one CV entry."""
    premise = premise_of(lines)
    scores = nli(premise, sentence)
    entailment, contradiction = scores["entailment"], scores["contradiction"]
    if any(_plain(sentence) == _plain(line.text) for line in lines):
        return Verdict(True, entailment, contradiction, "")  # a copy of a CV line: nothing to verify
    new_numbers = numbers(sentence) - numbers(premise)
    if new_numbers:
        return Verdict(False, entailment, contradiction,
                       f"the numbers {sorted(new_numbers)} are not in the CV lines cited")
    if entailment < ENTAILMENT_MIN:
        return Verdict(False, entailment, contradiction,
                       f"the CV lines cited do not clearly say this (entailment {entailment:.2f}, "
                       f"needed {ENTAILMENT_MIN:.2f})")
    return Verdict(True, entailment, contradiction, "")
