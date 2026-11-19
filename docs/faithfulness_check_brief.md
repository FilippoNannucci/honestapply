# Task brief: `faithfulness_check` (tool 5, NLI)

Owner: Linus (LE). Time: Fri 20 Nov, then from Tue 24 Nov evening.
Project: HonestApply, Group E, AI Frontiers: LLMs (LUISS). Read `CLAUDE.md`, `README.md` and `docs/02_project_canvas.md` first.

## What the tool does

HonestApply writes text for the user (answers to Application Questions, tailored Role Descriptions). Every sentence cites one or more CV lines (ids like `EXP2`, `SKL1`, see `parse_cv`). `faithfulness_check` decides, for each sentence, whether the cited CV lines actually support it. Unsupported sentences go back to the agent for a rewrite (max 2x), then to `ask_user`. This check is the core of our pitch ("verified honesty"), so it has to be measured, not just built.

## Interface (proposal, confirm with Filippo on Friday)

```python
def check_faithfulness(sentence: str, cited_lines: list[str]) -> FaithfulnessResult
```

`FaithfulnessResult` (Pydantic): `supported: bool`, `score: float` (entailment probability), `label: "entailment" | "neutral" | "contradiction"`, `cited: list[str]`.

- Several cited lines are joined into one premise, because a sentence often combines facts from two lines.
- The decision threshold lives in one config value, not in the code.
- No LLM in this tool: a local NLI cross-encoder plus plain code. The model proposes, the code decides.

## Model

A local, free NLI cross-encoder via `sentence-transformers` or `transformers`, for example `cross-encoder/nli-deberta-v3-base` (or `-small` if it is too slow). Must run on a 16 GB Mac. Add dependencies with `uv add`; tell Filippo, because `pyproject.toml` and `uv.lock` change.

## Known risk

NLI models are trained on full sentences. CV lines are terse ("Python (pandas, scikit-learn), SQL (PostgreSQL)"). Expect correct sentences to be blocked. That is why we measure the false-block rate, not only "0 unsupported claims" (blocking everything would also reach 0).

## Test set: `evals/faithfulness_pairs.yaml`

20-30 pairs, all from Giulia's fictional CV (`data/cvs/cv_01_giulia_rossi.md`), each with `sentence`, `cited`, `expected: supported | unsupported`, `type`:

- supported, close wording
- supported, paraphrased ("built Power BI dashboards for 40 stores" vs the CV line)
- supported, combining two CV lines
- unsupported, invented skill (Tableau, German, AWS)
- unsupported, inflated claim ("led a team", "3 years of experience")
- unsupported, wrong citation (true fact, wrong line cited)
- contradiction (Spanish C1 when the CV says B1)
- the HRIS trap: "enterprise HRIS experience" from "used Workday as an employee"

Write the pairs before tuning the threshold.

## Metrics (small script, e.g. `evals/run_faithfulness.py`)

- false-block rate: supported sentences marked unsupported
- miss rate: unsupported sentences let through (target 0)
- accuracy, time per sentence
- a small table per threshold (e.g. 0.5 / 0.6 / 0.7 / 0.8) to choose the threshold with numbers

## How we work

- Own branch `faithfulness-check`, own files (`src/honestapply/faithfulness.py`, the test set, the script). Don't edit other people's files; merge via pull request.
- Fictional CVs only. No network calls with real data.
- Small steps, run after each step, commit often.

## Plan

Friday: agree the interface with Filippo, model runs locally on 3 pairs, write the 20-30 pairs, first commit on the branch.
Tue/Wed: metrics script, threshold table, choose the threshold, connect to the agent's rewrite loop with Filippo, pull request.
