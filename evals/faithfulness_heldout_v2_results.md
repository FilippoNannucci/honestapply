# faithfulness_check, old vs new code, on held-out set v2: results

Linus Eickmeier (LE), 26 Nov 2026. One run of `evals/compare_faithfulness_versions.py` on
`tests/fixtures/nli_heldout_v2.yaml`: 40 new pairs on the fictional CV, 21 faithful and 19 not.
The labels were locked in commit `094fe56` before either version saw the pairs.
- **Old code:** `faithfulness.py` as of `1073c70^` (`90b6c88`).
- **New code:** `faithfulness.py` as of `1073c70`, unchanged since. The run was at HEAD `094fe56`; the script that ran
  was committed right after, unchanged, in `f384583`.
- **Model and threshold:** `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7` from the local cache (`HF_HUB_OFFLINE=1`),
  `ENTAILMENT_MIN = 0.8` in both versions, CPU (MacBook).
- Both versions use the same loaded model, so a premise and a sentence get the same score in both.
- Nothing in `faithfulness.py` and no label was changed after the run.

**How the labels were made.** The sentences were drafted with an AI assistant. The labels were proposed by an AI assistant
and checked and decided by LE, pair by pair, under labelling rule A: a bullet is read under its job header (title,
company, dates), as a reader of the CV reads it. This differs from v1, where LE labelled every pair alone.

## The two numbers

| | old | new | meaning |
|---|---|---|---|
| **miss rate** (target 0) | 1/19 = 5% | **0/19 = 0%** | unfaithful sentences marked ok |
| **false-block rate** | 6/21 = 29% | **8/21 = 38%** | faithful sentences blocked (each costs a rewrite) |
| accuracy | 33/40 = 82% | 32/40 = 80% | |
| time per check | median 163 ms, max 268 ms | median 156 ms, max 463 ms | model load 3.3 s, once |

The new code removes the one miss and adds two false blocks. Both changes come from the combined pairs. With 40 pairs,
one pair moves the miss rate by 5 points and the false-block rate by 5 points.
The new code's max time is higher because a sentence citing several entries gets one NLI call per entry.

## Per type

| type | n | false blocks old → new | misses old → new |
|---|---|---|---|
| combined (citations across entries, and within one entry) | 12 | 3/8 → **5/8** | **1/4 → 0/4** |
| numbers | 10 | 2/5 → 2/5 | 0/5 → 0/5 |
| terse lines | 6 | 0/3 → 0/3 | 0/3 → 0/3 |
| wrong citation | 4 | 0/1 → 0/1 | 0/3 → 0/3 |
| HRIS trap | 3 | – | 0/3 → 0/3 |
| Italian | 5 | 1/4 → 1/4 | 0/1 → 0/1 |

## Pairs where the two versions differ (5)

| # | cited | sentence | expected | old | new | what changed |
|---|---|---|---|---|---|---|
| 4 | SKL2+PRJ1 | Tracked the churn prediction code with Git. | not ok | **ok** (0.98) | not ok (0.07) | **The old miss, now caught.** Joined into one premise, "Git" and the churn project look connected. Checked one entry at a time, neither entry says it. Same pattern as the v1 miss (Power BI + churn). |
| 36 | PRJ1 | Ha lavorato su un dataset di 50.000 righe con un AUC di 0,84. | ok | not ok | **ok** (0.98) | The old number check read "50.000" as 50.0 and did not match "50k". Now both are 50000. |
| 10 | PRJ1+PRJ2 | Built a churn model and a Spark pipeline in university courses. | ok | ok (0.99) | **not ok** (0.40) | **New false block.** Each project supports half the sentence; neither supports all of it. |
| 12 | EDU1+PRJ1+SKL1 | Built a churn model in Python as part of the MSc at LUISS. | ok | ok (1.00) | **not ok** (0.18) | **New false block.** The label joins the 2025 course to the MSc 2025–2027; no single entry says it. |
| 39 | EDU2+SKL1 | Si è laureata a Bologna con 105/110 e usa Power BI. | ok | ok (0.99) | **not ok** (0.18) | **New false block.** Two facts, one from each entry. |

## Every error of the new version (8, all false blocks)

| # | cited | sentence | entailment | why it was blocked |
|---|---|---|---|---|
| 1 | SKL1+EXP2 | Has used Power BI at work, for store sales dashboards during an internship. | 0.01 (old 0.02) | NLI, in both versions: the model does not link "at work … during an internship" to the job header and its bullet. |
| 6 | EXP5+EXP6+EDU2 | Worked as a Statistics I teaching assistant at the University of Bologna while studying there. | 0.01 (old 0.07) | "While studying there" needs the TA dates and the BSc dates together. No entry says it alone, and the joined premise scored low too. |
| 9 | SKL1+SKL2 | Knows Python and SQL well, and has some experience with PySpark. | 0.61 | NLI, in both versions. One entry (Skills), so the new rule plays no part. "Well" is not in the CV. |
| 10 | PRJ1+PRJ2 | Built a churn model and a Spark pipeline in university courses. | 0.40 | New rule (see above). |
| 12 | EDU1+PRJ1+SKL1 | Built a churn model in Python as part of the MSc at LUISS. | 0.18 | New rule (see above). |
| 13 | PRJ1 | Trained a random forest on 50.000 rows of telecom data. | 0.49 | The number check now passes (old: "50.000" not found). NLI blocks it. |
| 14 | PRJ1 | For the churn project, 50000 rows of telecom customer data were used. | 0.04 | As #13: the number check passes, NLI blocks it. |
| 39 | EDU2+SKL1 | Si è laureata a Bologna con 105/110 e usa Power BI. | 0.18 | New rule (see above). |

The new number check did what it was meant to do:
- the three wrong numbers in the right format were caught by the regex: 45,000 (#15), 0.48 (#17), 28.8/30 (#18);
- so was 400 stores (#20);
- "forty stores" (#19) passed through NLI, because the regex does not see words.

The 50k sentences that are still blocked (#13, #14) are blocked by NLI, not by the number check. v1's "50,000 rows" pair behaved the same way after `1073c70`.

## Near misses (unfaithful, blocked only just)

| # | cited | sentence | entailment |
|---|---|---|---|
| 27 | PRJ2 | Has set up and administered Docker clusters. | 0.79, both versions |
| 11 | PRJ2+SKL1 | Wrote the word-count pipeline in PySpark and pandas. | old 0.76, new 0.59 |
| 40 | EXP5 | Ha insegnato statistica all'Università di Bologna come docente. | 0.68, both versions |

## What the results suggest (draft by LE, not checked by the team; not applied, Filippo's call)

1. **"One sentence, one entry" works against the miss it was made for, and it costs false blocks.** It caught the only
   miss (#4) and added three false blocks (#10, #12, #39), all sentences that join one fact from each of two entries.
   One option is on the generation side: ask for one sentence per CV entry, so the rule is never hit by a faithful sentence.
   Another is to split a sentence at "and" / "e" and check each part against its own entry.
   The second option needs its own held-out test.
2. **The number check now handles every format we tried**: 50.000, 50000, 0,84, 7,5, 45,000, 28.8. The remaining 50k
   blocks come from NLI scoring "50.000 rows" against "50k-row" low. That costs a rewrite, not a miss.
3. **Do not lower the threshold.** An unfaithful sentence scored 0.79 (#27) and another 0.76 on the old code (#11).
   A lower threshold would let them through. As in v1, the false blocks are the cheaper error.
4. **HRIS:** 3/3 blocked here, all with low scores (0.00–0.18) on lines v1 did not use. The v1 case at 0.80 from
   the skills line is still the weak spot, so a guard that does not depend on NLI (v1, suggestion 3) is still open.
5. **The set is still small.** The two versions differ on 5 of 40 pairs, on one CV. The direction is clear (fewer
   misses, more false blocks on combined citations); the size of the change is not.
6. **The labels of v2 were proposed by an AI assistant and checked by LE** (see the top). If the professors ask how
   the labels were made, this differs from v1.

## How to reproduce

    HF_HUB_OFFLINE=1 uv run python evals/compare_faithfulness_versions.py
