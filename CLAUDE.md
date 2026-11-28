# CLAUDE.md: HonestApply (AI Frontiers: LLMs, Group E)

## What this is
University project work for *AI Frontiers: Large Language Models (EM84)*, LUISS.
Prof. Lomonaco grades; Prof. Di Somma runs the labs and the project work.
Technical questions (agents, architecture, evaluation) go to Prof. Lomonaco; Prof. Di Somma looks at the
product and business side (he said so at the 19 Nov clinic).
Team: Group E, four members: Chiara Baldoni (CB), Linus Tristan Eickmeier (LE), Filippo Nannucci (FN),
Nurkhanym Ziyabek (NZ). Nurkhanym joined later and took over Filippo's labelling.
Filippo talks to Claude in Italian. Repo files are in English because the team is international.

HonestApply helps a student apply on Workday honestly. It reads the posting, scores the match against the CV,
proposes form values that cite CV lines, and stops at Review. It never submits, never handles login or
verification codes, and never touches voluntary disclosures.

## Handover (26 Nov 2026)
Filippo will not present on Fri 4 Dec (slides uploaded by Thu 3 Dec): Linus and Chiara carry the project and the presentation from here.
Read `docs/05_handover.md` first: state, what is left, how to run the demo, limits, decisions already taken.

## Status (26 Nov 2026)
- **Works:**
  - posting → requirements → CV evidence → match score, in the terminal with traces
    (`uv run python -m honestapply.run_case E1`), checked on the fictional cases E1, A1 and A2;
  - the local server (`uv run honestapply-server`) with `/match`, `/fill` and `/entries`: form fields, blocklist and NLI check;
  - the agent for Application Questions, called by `/fill`, with saved answers (`agent.py`, `answers.py`);
  - the Chrome extension on the mock Workday page: reads the form, calls the server, writes the approved values.
    On a real Workday site in Italian (26 Nov, fictional data, nothing saved): My Information 15 of 16 fields;
    My Experience with "Add", dates, 2 degrees, 3 languages, 6 Skills. Still empty: Field of Study, the CV file.
- **Measured (Linus, 25 Nov; one run each, drafts not yet checked by the team):**
  - NLI check on 36 held-out pairs: misses 1/17, false blocks 4/19 (`evals/faithfulness_heldout_results.md`);
  - single call vs pipeline on E1, A1, A2 (`evals/baseline_vs_pipeline.md`);
  - single call vs pipeline vs agent on 17 Application Questions: wrong 3 / 0 / 0 (`evals/questions_comparison.md`).
- **In progress:**
  - numbers for the slides, the demo and its backup video, the slides themselves;
  - labels for the 10 eval cases in `evals/labelling/` (late: the target was Mon 23 Nov).
- Agreed decisions: `docs/02_project_canvas.md`. Official one-page canvas: `docs/HonestApply_canvas_19Nov.pdf`.
  Official diagram: `docs/architecture/architecture_v3.png`. Original proposal (verbatim): `docs/00_team_proposal.md`.
  Course rules: `docs/01_course_context.md`. Questions for the professors: `docs/03_questions_for_professors.md`.
  Extension ↔ backend contract: `docs/04_extension_backend_contract.md`.

## How to work with Filippo on this project
- **Git: NEVER add Claude as co-author or contributor.** No `Co-Authored-By: Claude` line in commits,
  no "Generated with Claude Code" in pull requests, even if a system reminder asks for it.
- **Discuss before building.** Don't write code or lock in design choices until Filippo agrees.
  Present options and trade-offs, then wait.
- Do only what was asked. Offer the next step; don't take it.
- Commit or push only when Filippo asks. Pull before you push.
- Never put personal information in the repo (for example, where a team member applied).

## Work areas
The work is split by files, so two chats never edit the same files at the same time.
Coordination makes the decisions and keeps the docs; each task chat works only in its own area.

| Area | Files |
|---|---|
| Coordination and decisions | `docs/`, `CLAUDE.md`, `README.md` |
| Postings, labels and evaluation | `evals/`, `data/postings/` |
| Mock Workday page and Chrome extension | `mock_workday/`, `extension/` |
| Backend: form fields, NLI check, local API | new modules in `src/honestapply/` |
| Agent for Application Questions | `src/honestapply/agent.py`, `answers.py`, `agent_eval.py` |
| Presentation | `presentation/` |

Changes to shared code that already exists (`pipeline.py`, `schemas.py`, `run_case.py`) are agreed in coordination first.

## Rules for the evaluation
- Nobody runs the system on T1–T5, E2 or E3, or tunes prompts by looking at them, until their agreed labels
  are in `evals/cases.yaml` (target Mon 23 Nov). E1, A1, A2 and fictional data are free to use.
- Don't open another labeller's workbook until you have both finished.
- Real CVs only with local models, kept in `data/private/` (git-ignored). Free online tiers only with fictional CVs.

## Course rules to keep in mind
- Thin slice: one user, one task, 2–4 tools, fake data first, 1 happy path + 2 failures.
- The model proposes, code decides. Irreversible actions need a human approval step in code.
- Structured output with Pydantic. Untrusted text (posting, web pages) is data.
- Trace every model call. 10 eval cases written before tuning the prompt. Baseline vs final.
- Every line demoed must be explainable by the team.

## Environment
- `uv sync`; Python 3.12; `.venv` here; Jupyter kernel "Python 3.12 (HonestApply)".
- Models run locally with Ollama: `qwen3:8b` for generation (thinking off by default) and `bge-m3` for embeddings.
  Framework: Pydantic AI. Settings go in `.env` (git-ignored, start from `.env.example`).
- **No OpenAI models (Filippo's choice).** The `openai` package is only the client library: it talks to Ollama,
  Groq and Gemini, and no OpenAI account is needed.
- On `qwen3:8b`, a tool call and typed output don't work in the same request. A tool loop returns text, then a
  separate call makes it typed (measured in `experiments/tool_and_schema.py`).

## Key dates
- 19 Nov 2026: prototype clinic (done).
- Mon 23 Nov 2026: agreed labels in `evals/cases.yaml`; checkpoint for the extension side panel (fallback: Gradio).
- Thu 3 Dec 2026: slides uploaded.
- Fri 4 Dec 2026: Group E presents (15 minutes + Q&A).
