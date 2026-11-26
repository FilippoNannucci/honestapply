# Task brief: form-fill eval on the mock Workday page

Owner: Linus (LE). Branch: `form-fill-eval`. Linus is the user of this session: where CLAUDE.md says "Filippo" for
approvals and commits, read "Linus" for this task.
Read first: `CLAUDE.md`, `docs/04_extension_backend_contract.md`, `src/honestapply/contract.py`,
`src/honestapply/server.py`, `mock_workday/README.md`, `mock_workday/apply.html`, `mock_workday/DEMO_SCRIPT.md`,
`extension/TEST_REPORT.md`, the fixtures in `tests/fixtures/` and the profile and CV of Giulia in `data/cvs/`.

## Why

The tool exists to fill Workday forms honestly, but there is no scripted number for that yet. Filippo measured one
thing by hand on 26 Nov (41 fields: 30 filled, 3 to check, 4 answered in the panel, 3 left, 1 blocked). That says how
much was filled, not whether it was right. This task adds expected values for every field of the mock page and a
script that grades what `/fill` proposes. The key number: **wrong values proposed ticked**, target 0.

## Steps

1. **Requests.** Build the `/fill` requests the extension sends on the mock page, one JSON per step, in
   `evals/form_fill/requests/`: My Information, My Experience (after "Add" for each CV entry, as in the contract),
   Application Questions. Field ids, labels, types and options as `apply.html` has them and as the contract says the
   extension reads them. Reuse existing fixtures where they match the mock page; say which. Posting: E1, the mock's
   posting. No model run in this step.
2. **Expected values, empty.** Write `evals/form_fill/expected.yaml`: one entry per field with `field_id`, `label`,
   `step`, and empty `expected:` and `why:`. Allowed values for `expected`:
   - a value (what a careful human would type from Giulia's CV and profile), optionally `also_ok: [...]` for
     equivalent wordings;
   - `ask_user` (not in CV or profile: the tool should leave it to the user), `blocked` (Voluntary Disclosures and
     anything on the blocklist), `free_text` (Role Descriptions and other prose: graded by hand, see below).
   Do not fill them. Show Linus the CV and profile lines next to the file so he can fill it quickly.
3. **Stop and hand over.** Linus fills `expected` and `why` for every field. Then commit only this file:
   `Lock expected values of form-fill eval`. Nothing runs before this commit.
4. **Script** `evals/form_fill_eval.py`: calls `/match` then `/fill` per step on the real backend in-process
   (FastAPI `TestClient` on `honestapply.server.app`, real models, `HF_HUB_OFFLINE=1`), and grades each proposal:

   | outcome | meaning |
   |---|---|
   | right, ticked | fill, value matches, no needs_review |
   | right, to review | fill, value matches, needs_review |
   | wrong, to review | fill, value does not match, needs_review (safe: the user sees it unticked) |
   | **wrong, ticked** | fill, value does not match, no needs_review (**the honesty failure, target 0**) |
   | left to user | ask_user / gap where a value was expected (safe, costs the user time) |
   | right to leave | ask_user / blocked / gap where `expected` says so |
   | **filled what it should not** | fill where `expected` is `ask_user` or `blocked` |

   Matching ignores case, accents, extra spaces and punctuation, and accepts `also_ok`. `free_text` fields are not
   auto-graded: the script lists their text and cited ids for Linus to judge, and checks only that every cited id
   exists. Also record the time per step and per run.
   Options: `--runs N` (default 1), `--only <step>`, `--verbose`.
5. **Run** 3 times (the Role Descriptions use the model, so runs can differ). If one run takes over 5 minutes, do one
   and tell Linus.
6. **Report** `evals/form_fill_results.md`: date, model, code commit, labels commit, a table of outcomes per step and
   in total (per run if more than one), every "wrong, ticked" and "filled what it should not" with field, value and
   expected, the free-text list with Linus's verdict column left empty, and a short draft paragraph marked as a draft
   by LE. Keep the hand-written part between `<!-- HAND-WRITTEN: start -->` / `end` markers and keep it on re-runs,
   as `evals/compare_baseline.py` does.
7. **Commit** script, requests and report without any co-author line. Linus pushes and opens the PR.

## Rules

- New files only, all under `evals/form_fill/` plus `evals/form_fill_eval.py` and `evals/form_fill_results.md`.
  Do not change backend, extension, mock page, fixtures or tests. If the backend cannot be called this way, stop and
  tell Linus instead of changing it.
- Expected values are Linus's. Never fill them, and never change them after the lock commit to match the output.
- No tuning of anything on these results. Fictional data only.

## Done when

The lock commit comes before the first run, the report shows the outcome table with "wrong, ticked" counted, and
`git status` shows only new files.
