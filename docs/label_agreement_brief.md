# Task brief: script to compare the labellers' workbooks

Owner: Linus (LE). Branch: `label-agreement`. Linus is the user of this session: where CLAUDE.md says "Filippo" for
approvals and commits, read "Linus" for this task.
Read first: `CLAUDE.md`, `evals/labelling/README.md`, `evals/cases.yaml` (format and rules at the top; do not read
the `tests:` lines), and the structure (not the content) of the three workbooks in `evals/labelling/`.

## Why

Each eval case is labelled by two people. Step 2 of the labelling README asks to count the disagreements per case
("3 of 9") before discussing them: that is the human-agreement number for the presentation. Then the agreed version
goes into `evals/cases.yaml`. Doing this by hand for 10 cases is slow and error-prone. Right now only `LE_labels.xlsx`
is filled; `CB_labels.xlsx` and `FN_labels.xlsx` are still templates. The script is built and tested now, and run for
real when the other two are done.

## Workbook format (checked)

Sheets `Guide`, `CV`, then one per case (LE: T1 T2 T3 T5 E3 E1 A2; CB: T2 T4 T5 E2 E1 A1; FN: T1 T3 T4 E2 E3 A1 A2).
In a case sheet, row 4 holds "Minutes spent", row 8 the headers `# | Requirement | Kind | Status | Evidence | Notes`,
row 9 an example row (`e.g.`) to skip, rows 10+ the labels. The check cases (E1, A1, A2) have two more columns,
`Agree?` and `Why / correction`. E3 has an extra question at the top. Read cells by header name, not by fixed
position, and fail with a clear message if a header is missing.

## What to build

`evals/compare_labels.py`:

1. Read every case sheet of the three workbooks. A sheet with no requirement row counts as **not labelled yet**.
   For a case, compare only when **both** labellers have finished it; otherwise print "T4: waiting for CB" and show
   nothing of the other sheet (README rule: don't look at the other labeller's work before both have finished).
2. **Align the rows** of the two labellers, because each wrote the requirement in their own words. Propose a
   one-to-one alignment by meaning with the project's embeddings (`honestapply.search.embed`, bge-m3; local,
   `HF_HUB_OFFLINE=1`), greedy by highest cosine similarity, above a threshold. Write the proposal to
   `evals/labelling/alignment.yaml` (per case: pairs of row numbers with their text and similarity, plus the rows
   left alone). If that file already has an entry for a case, **use it as it is**: humans correct the alignment by
   editing it, and their version wins.
3. **Count disagreements** as the README defines them: a requirement only one labeller listed, or the same
   requirement with a different Kind or Status. Per case "k of n" (n = aligned pairs + unpaired rows), and in total.
   Also Cohen's kappa on Status over the aligned pairs, all cases together, with a note that it is small-sample.
4. **Check cases (E1, A1, A2):** rows are Claude's draft. A row with `Agree? = no` counts as a disagreement with the
   draft and goes to the discussion list with its `Why / correction` text. Count it separately from the
   labeller-vs-labeller number.
5. **Outputs:**
   - `evals/labelling/agreement.md`: per case "k of n", minutes spent per labeller, the list of disagreements to
     discuss (both versions side by side), total and kappa.
   - `evals/labelling/agreed_draft.yaml`: per finished case, the requirements in the format of `cases.yaml`
     (`text`, `kind`, `status`, `evidence`), filled where both agree, and marked `# TODO: agree` where they don't.
     **Do not edit `evals/cases.yaml`**: the team copies the agreed version in after the discussion.
6. Options: `--case T1`, `--threshold 0.75`, `--dry-run` (print only, write no file).

`tests/test_compare_labels.py`: fast tests that do not touch the real workbooks of CB and FN. Build small workbooks
in a temp folder (openpyxl): two labellers with one renamed requirement, one different status, one row only one of
them has; a "not labelled yet" sheet; a check sheet with an `Agree? = no` row; an `alignment.yaml` override.
Mock the embedding function in tests so they run without the model.

## Steps

1. Plan first, no code. Show Linus the plan.
2. Build the script and the tests; run the tests.
3. Run the script on the real folder with `--dry-run`. Expected now: every case "waiting for CB" or "waiting for FN",
   because only LE has labelled. That is the check that rule 1 works.
4. Commit script and tests without any co-author line. Do not commit `alignment.yaml`, `agreement.md` or
   `agreed_draft.yaml` yet: they are made when the other labels are in. Linus pushes and opens the PR.

## Rules

- New files only: `evals/compare_labels.py`, `tests/test_compare_labels.py`. No change to the workbooks,
  `cases.yaml` or any other file. Open the workbooks read-only.
- If openpyxl is not a dependency of the project, ask Linus before adding it.
- Never print or summarise the content of a workbook whose case the other labeller has not finished.
