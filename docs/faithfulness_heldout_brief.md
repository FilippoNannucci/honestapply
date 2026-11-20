# Task brief: held-out test set for `faithfulness_check`

Owner: Linus (LE). Agreed with Filippo on 20 Nov. Time: Fri 20 Nov, then from Tue 24 Nov evening.
Project: HonestApply, Group E, AI Frontiers: LLMs (LUISS). Read `CLAUDE.md`, `README.md` and `src/honestapply/faithfulness.py` first.

## Why

`faithfulness_check` already exists (Filippo, 20 Nov): an mDeBERTa NLI model plus a number check, threshold `ENTAILMENT_MIN = 0.8`. The threshold was set on the 22 pairs in `tests/fixtures/nli_pairs.yaml`, so those pairs are a calibration set, not a test. This task answers the question a reviewer will ask: does the check also work on sentences it was not tuned on?

## Rules (important)

1. Do not change `faithfulness.py`, `nli_pairs.yaml` or anyone else's files. Findings go into a short report; Filippo decides on changes.
2. Do not tune the threshold on this set. It is a held-out test.
3. Linus decides every `faithful` label. Claude may draft sentences, but the labels are fixed and committed before the model sees a single pair. Do not run the model on the new pairs until Linus says "labels locked".
4. Fictional CV only (`data/cvs/cv_01_giulia_rossi.md`). No network calls except the one-time model download.
5. Own branch `faithfulness-heldout`, own files, pull request at the end.

## Files to create

- `tests/fixtures/nli_heldout.yaml`: same format as `nli_pairs.yaml` (`ids`, `faithful`, `why`, `text`), plus a header saying who wrote it, when, and that it was labelled before any run.
- `evals/run_faithfulness_heldout.py`: runs `faithfulness_check` on every pair and prints a table (pair, expected, verdict, entailment, reason) and the metrics below. Reuse the existing code for loading CV lines (see how the tests build `CVLine`).
- `evals/faithfulness_heldout_results.md`: the numbers, the failed pairs with a one-line reason each, and suggestions for Filippo.

## What the set must cover (about 30 pairs)

Filippo's pairs use only experience lines (`EXP1`–`EXP6`). Cover what is missing:

- Terse lines: skills (`SKL1`, `SKL2`), languages (`LNG1`), education (`EDU1`, `EDU2`), projects (`PRJ1`, `PRJ2`). Check the exact ids in the CV or in `parse_cv`.
  - faithful paraphrases, e.g. "Uses SQL (PostgreSQL)" from SKL1, "Speaks Spanish at B1 level" from LNG1
  - level inflated: "Advanced Git" from "Basic: PySpark, Git", "Fluent Spanish" from B1
  - contradiction: "Spanish C1" when the CV says B1
- Wrong citation: a true fact, but the cited line does not contain it (e.g. Power BI cited from EDU1).
- The HRIS trap: "Experience with enterprise HRIS systems" cited from any line.
- Numbers the regex might mishandle: "GPA 28.5/30", "AUC 0.84", "50k rows" vs "50,000 rows", "105/110", dates "2025–2027".
- Combining lines from different sections (skill + project).
- A few Italian sentences (the model is multilingual).
- Roughly half faithful, half not, so both error rates can be measured.

## Metrics

- false-block rate: faithful sentences marked not ok (costs a rewrite)
- miss rate: unfaithful sentences marked ok (target 0, this is the one that matters)
- results per type (terse lines, wrong citation, numbers, Italian, ...)
- time per check

## Plan

Fri 20 Nov: plan, draft the pairs, Linus reviews and fixes every label, commit "labels locked", push the branch.
Tue/Wed: script, one run, results report, pull request, short message to Filippo with the two numbers.
