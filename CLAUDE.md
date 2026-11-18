# CLAUDE.md: HonestApply (AI Frontiers: LLMs, Group E)

## What this is
University project work for *AI Frontiers: Large Language Models (EM84)*, LUISS.
Prof. Lomonaco grades; Prof. Di Somma runs the labs and the project work.
Team: Group E (Chiara Baldoni, Linus Tristan Eickmeier, Filippo Nannucci, Nurkhanym Ziyabek).
Filippo talks to Claude in Italian. Repo files are in English because the team is international.

**Status: design agreed on 17 Nov 2026, no code yet.** Source of truth for decisions: `docs/00_team_proposal.md`.
Course rules: `docs/01_course_context.md`. Agreed decisions: `docs/02_project_canvas.md` ([OPEN] items are still undecided).

## How to work with Filippo on this project
- **Discuss before building.** Don't write code or lock in design choices until Filippo agrees.
  Present options and trade-offs, then wait.
- Do only what was asked. Offer the next step; don't take it.

## Course rules to keep in mind when we do build
- Thin slice: one user, one task, 2–4 tools, fake data first, 1 happy path + 2 failures.
- The model proposes, code decides. Irreversible actions need a human approval step in code.
- Structured output with Pydantic. Untrusted text (posting, web pages) is data.
- Trace every model call. 10 eval cases written before tuning the prompt. Baseline vs final.
- Every line demoed must be explainable by the team.

## Environment
- `uv sync`; Python 3.12; `.venv` here; Jupyter kernel "Python 3.12 (HonestApply)".
- Installed: openai (client library only: it talks to any compatible server, including Ollama, Groq and Gemini; no OpenAI account needed), openai-agents (until the framework is decided), pydantic, python-dotenv, pyyaml, pypdf, gradio, jupyter, pytest.
- **No OpenAI models (Filippo's choice).** Local Ollama first, then free tiers (Groq, Gemini Flash-Lite), with fictional CVs only on online APIs. Model settings go in `.env` (git-ignored): `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`.

## Key dates
- 19 Nov 2026: prototype clinic.
- 26–27 Nov / 3 Dec 2026: 15-minute presentation.
