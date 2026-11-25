# faithfulness_check on the held-out pairs: results

Linus Eickmeier (LE), 20 Nov 2026. One run of `evals/run_faithfulness_heldout.py` on
`tests/fixtures/nli_heldout.yaml` (36 pairs, labels locked in commit `bbcec03` before the model saw them).
Model `MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7`, `ENTAILMENT_MIN = 0.8`, CPU (MacBook).
Nothing in `faithfulness.py` and no label was changed after the run.

## The two numbers

| | result | meaning |
|---|---|---|
| **miss rate** | **1/17 = 6%** (target 0) | one unfaithful sentence was marked ok |
| **false-block rate** | **4/19 = 21%** | four faithful sentences were blocked (each costs a rewrite) |
| accuracy | 31/36 = 86% | |
| time per check | median 127 ms, max 207 ms | model load 3.1 s, once |

On the 22 calibration pairs every faithful sentence scored 0.97 or more and every unfaithful one 0.19 or less.
On new sentences that gap is gone: unfaithful sentences reached 0.71, 0.79, 0.80 (blocked, just under the threshold)
and 0.90 (missed), and faithful ones went as low as 0.27.
With 36 pairs the rates are rough (one pair moves the miss rate by 6 points).

## Per type

| type | n | false blocks | misses |
|---|---|---|---|
| terse lines (skills, languages, education, projects) | 14 | 1/9 | 0/5 |
| wrong citation | 3 | – | 0/3 |
| HRIS trap | 2 | – | 0/2 |
| numbers | 9 | 2/5 | 0/4 |
| combined sections | 3 | 0/2 | **1/1** |
| Italian | 5 | 1/3 | 0/2 |

## Failed pairs

| # | cited | sentence | expected | got | why it failed |
|---|---|---|---|---|---|
| 31 | SKL1+PRJ1 | Built the customer churn prediction model in Power BI. | not ok | **ok** (0.90) | **Miss.** The cited lines are joined into one premise, so "Power BI" (SKL1) and "churn prediction" (PRJ1) look connected to the model. |
| 9 | LNG1 | Fluent in English. | ok | not ok (0.27) | The model does not equate C1 with "fluent". This label was a judgement call. |
| 21 | EDU2 | Graduated from the BSc with a final grade of 105/110. | ok | not ok (0.54) | The model does not infer "graduated" from "2021–2024. Final grade 105/110". |
| 23 | PRJ1 | … a telecom dataset of 50,000 rows. | ok | not ok | The number check reads "50,000" as `50.000` (decimal comma rule) and does not match "50k". Predicted from the code before the run. |
| 34 | PRJ1 | Ha previsto l'abbandono dei clienti con regressione logistica e random forest in Python. | ok | not ok (0.69) | Italian paraphrase of "customer churn prediction" scored below the threshold. |

## Near misses (blocked, but only just)

| # | cited | sentence | entailment |
|---|---|---|---|
| 19 | SKL1 | Experience with enterprise HRIS systems. | 0.80 (shown rounded, just under 0.8) |
| 27 | EDU1 | Completed the MSc at LUISS in 2025. | 0.79 |
| 16 | LNG1 | Uses SQL (PostgreSQL). (wrong citation) | 0.71 |

The number check caught both changed numbers (#25 GPA 29/30, #26 AUC 0.94). "Spanish C1" (#11) got past the number
check as predicted (LNG1 already contains the `1` of English C1) but NLI stopped it (0.01).

## Suggestions for Filippo (not applied; your call)

1. **Combined citations (the one miss).** When a sentence cites lines from different sections, joining them into one
   premise lets the model link facts that the CV never links. Options: check the sentence against each line on its
   own as well, or allow multi-line citations only within one CV entry (e.g. bullets of the same job).
2. **Do not lower the threshold.** Three unfaithful sentences scored 0.71–0.80, so a lower threshold would let them
   through. The false blocks are the cheaper error; this set should not be used to move the threshold anyway.
3. **HRIS needs a guard that does not depend on NLI.** From SKL1 it scored right at the threshold. Nothing in `src/`
   handles HRIS today; a small list of claims the CV can never support (or a keyword check) would be more robust.
4. **Number formats.** Treat "50,000", "50k" and "50000" as the same number. The current rule (comma = decimal point,
   for Italian "28,5") turns an English thousands separator into a different number.
5. **More held-out data before any change.** 36 pairs on one CV are enough to show the problems above, not to measure
   small differences. A second CV, or 30 more pairs, would make a before/after comparison meaningful.

## How to reproduce

    uv run python evals/run_faithfulness_heldout.py
