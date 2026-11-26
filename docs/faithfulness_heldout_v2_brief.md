# Task brief: second held-out set for faithfulness_check (old code vs new code)

Owner: Linus (LE). Branch: `faithfulness-heldout-v2`. Linus is the user of this session: where CLAUDE.md says
"Filippo" for approvals and commits, read "Linus" for this task.
Read first: `CLAUDE.md`, `src/honestapply/faithfulness.py`, `tests/fixtures/nli_heldout.yaml`,
`evals/run_faithfulness_heldout.py`, `evals/faithfulness_heldout_results.md`, `docs/faithfulness_heldout_brief.md`,
and the message of commit `1073c70`.

## Why

Commit `1073c70` changed `faithfulness_check` after the first held-out test: a sentence citing several CV entries
must now be supported by one entry alone, and numbers are compared by value ("50k" = "50,000"). Filippo ran the old
set again, but that set has now been seen, so it cannot give a clean before/after. This task builds a **new set the
code has never seen** and runs both versions of the check on it.

## Steps

1. **Draft the pairs (no model run).** Write `tests/fixtures/nli_heldout_v2.yaml` in the same format as
   `nli_heldout.yaml`: about 40 pairs on Giulia's CV (`data/cvs/cv_01_giulia_rossi.md`), each with `ids`, `type`,
   `text`, and **empty** `faithful:` and `why:` fields. Linus fills those two himself.
   - Same types as v1 (`terse`, `wrong_citation`, `hris`, `numbers`, `combined`, `italian`), about half the pairs
     meant to be faithful and half not. Put more weight on what changed: `combined` (citations across two or three
     entries, some supported by one entry, some only by joining them) and `numbers` (50k / 50,000 / 50.000, 28,5 / 28.5,
     wrong numbers in the right format).
   - New sentences only: no sentence from `nli_heldout.yaml` or `nli_pairs.yaml`, reworded or not.
   - Do not run `faithfulness_check`, the NLI model or any test on these sentences while drafting.
   - Header comment as in v1: owner, date, "sentences drafted with an AI assistant; every label decided by LE",
     and the rule that the threshold is not tuned on this set.
2. **Stop and hand over.** Tell Linus the file is ready to label. He fills `faithful` and `why` for every pair and may
   change or delete sentences. Then commit only this file: `Lock labels of held-out set v2`. Nothing runs before
   this commit.
3. **Script.** `evals/compare_faithfulness_versions.py` runs the check of two code versions on the same pairs:
   - "old" = `faithfulness.py` as of `1073c70^` (load it from `git show 1073c70^:src/honestapply/faithfulness.py`
     into a temporary module, do not change the file in `src/`), "new" = the current file.
   - Reuse what `run_faithfulness_heldout.py` does (load CV lines, warm up the NLI model, time each check).
   - Per pair: expected, old verdict, new verdict, entailment, reason. Totals per version and per type: miss rate
     (unfaithful marked ok, target 0) and false-block rate (faithful marked not ok).
   - `--pairs` to point at another file; default the v2 file.
4. **Run once** with `HF_HUB_OFFLINE=1`, after the lock commit.
5. **Report** `evals/faithfulness_heldout_v2_results.md`: model, threshold, date, commit of the "new" code, the
   locked labels commit, the totals table (old vs new), every pair where the two versions differ, every error of the
   new version, and a short list of what the results suggest. Mark that paragraph as a draft by LE.
6. **Commit** the script and the report on the branch, without any co-author line. Linus pushes and opens the PR.

## Rules

- New files only: `tests/fixtures/nli_heldout_v2.yaml`, `evals/compare_faithfulness_versions.py`,
  `evals/faithfulness_heldout_v2_results.md`. Do not change `faithfulness.py`, the v1 set, or any other file.
- Labels are Linus's. Never fill or "suggest" a `faithful` value.
- Do not tune `ENTAILMENT_MIN` or anything else on this set. One run, reported as it comes out.
- Fictional CV only. NLI model from the local cache (`HF_HUB_OFFLINE=1`).

## Done when

The labels commit comes before the first run in `git log`, the report has old vs new on the same pairs, and
`git status` shows only the three new files.
