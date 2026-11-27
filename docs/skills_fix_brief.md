# Task brief: Skills keeps the names inside brackets

Owner: Linus (LE). Branch: `skills-brackets` (already created from an up-to-date `main`; merged later by pull request).
Linus is the user of this session: where CLAUDE.md says "Filippo" for approvals and commits, read "Linus".
Read first: `CLAUDE.md`, `src/honestapply/cv_entries.py`, `_skills_field` in `src/honestapply/form_fields.py`,
`docs/04_extension_backend_contract.md` (Skills), `evals/form_fill_results.md`, `evals/form_fill/expected.yaml`
(read only), `tests/test_cv_entries.py`, `tests/test_workday_fields.py`.

## Why

The form-fill eval (`evals/form_fill_results.md`) shows Skills as **incomplete** in all 3 runs: the first round
proposes "Python, SQL, Excel, Power BI, PySpark, Git" and leaves out pandas, scikit-learn, matplotlib and PostgreSQL.
Cause: `cv_entries.py` keeps only the text before a bracket (`item.split("(")[0]`), so
"Python (pandas, scikit-learn, matplotlib)" becomes "Python" and "SQL (PostgreSQL)" becomes "SQL". Those names are in
the CV, so leaving them out costs the user time for no reason.

## What to change

1. In `cv_entries.py`, a skill written as `Name (a, b, c)` gives `Name` **and** `a`, `b`, `c` as skills, each with the
   same CV line and the same qualifier ("Basic" still applies to everything on the "Basic:" line). Order: the name,
   then the names in its bracket. No duplicates.
2. By rule only, no model. Do not change how the second round chooses among list entries, the threshold for
   `needs_review`, or anything else in `_skills_field`, unless a test shows it is needed; then say why.
3. Check every other user of `CVEntries.skills` (grep) and say whether its behaviour changes.

## Tests

- A new test in `tests/test_cv_entries.py` for Giulia's CV: the skills are Python, pandas, scikit-learn, matplotlib,
  SQL, PostgreSQL, Excel, Power BI, PySpark, Git, with PySpark and Git marked "Basic".
- Update existing tests only where they encode the old behaviour, and list each one you changed.
- Run the fast tests (`uv run pytest`) and the slow ones that touch this (`-m nli`, `-m ollama` if they cover Skills).

## Measure

After the tests pass, rerun the locked form-fill eval: `HF_HUB_OFFLINE=1 uv run python evals/form_fill_eval.py --runs 3`
(Ollama running). Do not touch `evals/form_fill/expected.yaml`: it is locked. Report before vs after:
"Incomplete lists", "WRONG, TICKED" (must stay 0), "FILLED WHAT IT SHOULD NOT", time per run. Keep the HAND-WRITTEN
block of the report; if the numbers change, add one line under it saying the rerun followed this fix and its commit.

## Rules

- Change only `cv_entries.py` (and `form_fields.py` only if strictly needed), the tests, and the regenerated
  `evals/form_fill_results.md`. Nothing else.
- Fictional data only. No tuning of anything on the eval results.
- Work only on `skills-brackets`; check with `git branch --show-current` before any change.
- Don't commit or push: show the diff and the before/after table; Linus commits, pushes and opens the PR.
