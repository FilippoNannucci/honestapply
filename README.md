# HonestApply

**AI Frontiers: Large Language Models (EM84) · LUISS · Project work · Group E**
Chiara Baldoni · Linus Tristan Eickmeier · Filippo Nannucci · Nurkhanym Ziyabek

An **honest job application agent** for Workday (working name). See the team proposal for the idea.
**Status: design agreed (17 Nov), nothing built yet.** See the canvas for the decisions.

## Start here
| File | What |
|---|---|
| [docs/00_team_proposal.md](docs/00_team_proposal.md) | The team proposal (source of truth for what we agreed) |
| [docs/01_course_context.md](docs/01_course_context.md) | Everything the slides say: deadlines, grading, method, lab lessons, theory to cite |
| [docs/02_project_canvas.md](docs/02_project_canvas.md) | **Canvas** with the decisions agreed on 17 Nov; [OPEN] items still to decide |
| [evals/cases.yaml](evals/cases.yaml) | Early draft of the 10 eval cases (5 typical, 3 edge, 2 attacks), to be rewritten by the eval owner |
| [data/](data/) | A fictional CV and postings (one with a prompt-injection attack). Real CVs go in `data/private/` (git-ignored). |

## Setup (once per laptop)
Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

```bash
cp .env.example .env
```

Then open `.env` and set the model: by default a local model served by Ollama (free, no key needed). In VS Code, the interpreter is `.venv`; for notebooks, pick the
kernel **"Python 3.12 (HonestApply)"**.

## Deadlines
- **19 Nov:** prototype clinic. Bring the canvas, an architecture photo, the 10 eval cases, a first working slice with a trace, and our question.
- **26–27 Nov / 3 Dec:** presentation (15 min + Q&A). Group E's date still has to be confirmed.
