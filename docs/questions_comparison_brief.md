# Task brief: three-way comparison on the Application Questions (single call · pipeline · agent)

Owner: Linus (LE). Branch: `questions-comparison`.
Project: HonestApply, Group E, AI Frontiers: LLMs (LUISS). Read `CLAUDE.md`, `src/honestapply/agent.py`, `src/honestapply/agent_eval.py`, `tests/fixtures/application_questions.yaml` and `evals/baseline_vs_pipeline.md` first.

## Why

The canvas promises one comparison for the presentation: single call vs pipeline vs pipeline + agent, our answer to "why L3?". The agent only works on the Application Questions, so the comparison has to be made there, on the same questions:

- `agent_eval.py` already runs the agent (`--mode agent`) and the fixed version (`--mode pipeline`) on the 17 questions in `application_questions.yaml` and grades each answer right / safe / wrong.
- What is missing: a **single-call** version for the same questions, and one report that puts the three side by side.

`evals/baseline_vs_pipeline.md` already compares a single call with the pipeline on the matching step (posting → score). This task does the same for the questions step, where the agent lives.

## What the single call is

For each question, one LLM call, nothing else:

- Input: the question (label and options, same `question_prompt` as the agent), the whole CV with ids, and all saved answers with ids (`cv_01_giulia_rossi.answers.yaml`).
- Output (typed): `state` (fill / ask_user / gap), `value`, `evidence_ids`, `needs_review`, a one-sentence `note`.
- No tools, no search, no output validator, no `decide()` step, no NLI check, no retries that check ids. Same model and settings as the agent (`chat_model()`, `settings_for(...)`). Same rules in the prompt as the agent's (only facts the CV or a saved answer states; ask the user rather than guess; "No" from what the CV does not list needs review). A fair prompt, not a strawman.
- Questions with more than `MAX_OPTIONS` options go to the user, as in the agent, so the three are compared on the same footing.

## Rules

1. New files only: `src/honestapply/questions_baseline.py`, `evals/compare_questions.py`, `evals/questions_comparison.md`. Do not change `agent.py`, `agent_eval.py`, `application_questions.yaml` or any other existing file. Import and reuse (`grade`, `Sources`, `AnswerIndex`, `load_answers`, `load_cv`, `CVIndex`, `Trace`, `question_prompt`, `MAX_OPTIONS`).
2. Do not change the expected outcomes and do not tune any prompt on the results. Write the single-call prompt once, run once, report.
3. Fictional data only. Local model via Ollama (`qwen3:8b`), NLI model from the cache (`HF_HUB_OFFLINE=1`).

## Comparison script: `evals/compare_questions.py`

Runs the three versions on every question in `application_questions.yaml` and reports per question and in total:

| metric | how |
|---|---|
| right / safe / wrong | `grade()` from `agent_eval.py`, unchanged; **wrong** (a ticked fill that is not the expected one) is the number that matters |
| invented evidence | cited ids that are not in the CV or the saved answers |
| claims beyond the CV | a fill "Yes" where the expected answer is "No" (e.g. Q1 German, Q4 Tableau) |
| LLM calls and seconds | per question and in total |

Print a table in the terminal and write `evals/questions_comparison.md` with: model and date, the table (rows = question, columns = the three versions), totals, one line for each question where the versions differ, and a short "what this says about L3" paragraph between `<!-- HAND-WRITTEN: start -->` / `<!-- HAND-WRITTEN: end -->` markers that a re-run keeps.

## Plan

1. Plan first, no code. Confirm what can be imported from `agent.py` and `agent_eval.py`.
2. Write `questions_baseline.py`, test it on Q1 and Q4, show the output.
3. Write `compare_questions.py`, run it once on all 17 questions (expect several minutes).
4. Write the report, show it to Linus before committing.
5. Commit the three files on `questions-comparison` (no co-author line). Linus pushes via GitHub Desktop and opens the PR.
