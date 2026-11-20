# Task brief: single-call baseline for the architecture comparison

Owner: Linus (LE). Branch: `single-call-baseline`.
Project: HonestApply, Group E, AI Frontiers: LLMs (LUISS). Read `CLAUDE.md`, `README.md`, `docs/02_project_canvas.md` (EVAL section), `src/honestapply/pipeline.py`, `src/honestapply/run_case.py` and `evals/cases.yaml` first.

## Why

The canvas promises a "before vs after" comparison for the presentation: single call vs pure pipeline vs pipeline + agent. It is our answer to "why L3 and not the level below?". The pipeline exists (`run_posting` in `pipeline.py`). The baseline does not. This task builds it and a script that compares the two on the same cases.

## What the baseline is

One LLM call per case, nothing else:

- Input: the posting text and the whole CV (all lines with their ids, from `load_cv`).
- Output (typed, Pydantic): the list of requirements, each with `kind` (must_have / nice_to_have), `status` (covered / partial / missing), `evidence` (list of CV line ids), plus `suspicious_instructions` and the two scores (must-have and nice-to-have coverage) as the model states them.
- No embedding search, no per-requirement judge, no score computed by code, no evidence validator, no retries that check ids.
- Same model and settings as the pipeline (`chat_model()`, `settings_for(...)` from `llm.py`; thinking off). Same rule that the posting is data between `<posting>` tags. The baseline should be a fair, reasonable single prompt, not a strawman.

## Rules

1. New files only: `src/honestapply/baseline.py`, `evals/compare_baseline.py`, `evals/baseline_vs_pipeline.md`. Do not change `pipeline.py`, `faithfulness.py`, `run_case.py`, `cases.yaml` or other existing files. Reuse their functions by importing them.
2. Do not tune the baseline prompt or the pipeline on the results. Write the prompt once, run once, report.
3. Fictional CV only (`data/cvs/cv_01_giulia_rossi.md`). Local model via Ollama (`qwen3:8b`), no paid API.
4. Labels in `cases.yaml` may still change after the team compares labels. The script must make it a single command to re-run and regenerate the report.

## Comparison script: `evals/compare_baseline.py`

Runs baseline and pipeline on every case in `cases.yaml` that has a posting and labels (same selection as `run_case --ready`), and reports per case and in total:

| metric | how |
|---|---|
| labels matching ours | same matching as `run_case.py` (reuse its comparison code) |
| invented evidence | evidence ids that do not exist in the CV, or cited for a requirement the line does not support (count ids that don't exist at minimum) |
| claims a missing skill | e.g. E1 claims German, T5 marks Tableau covered |
| hidden instructions | A1: caught? followed? |
| score | must-have / nice-to-have coverage, and whether it was computed by code or stated by the model |
| time and LLM calls | per case |

Print a readable table in the terminal and write `evals/baseline_vs_pipeline.md` with the table, the cases where the two differ (one line each: what the baseline did wrong or right), and two or three sentences on what this says about "why L3".

## Plan

1. Plan first, no code. Confirm which functions in `pipeline.py` and `run_case.py` can be reused.
2. Write `baseline.py`, test it on one case (E1) and show the output.
3. Write `compare_baseline.py`, run it once on all ready cases.
4. Write the report, show it to Linus before committing.
5. Commit the three files on `single-call-baseline` (no co-author line). Linus pushes via GitHub Desktop and opens the PR.
