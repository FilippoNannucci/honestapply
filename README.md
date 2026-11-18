# HonestApply

**AI Frontiers: Large Language Models (EM84) · LUISS · Project work · Group E**
Chiara Baldoni · Linus Tristan Eickmeier · Filippo Nannucci

An **honest job application agent** for Workday (working name). See the team proposal for the idea.
**Status: design agreed (17 Nov), nothing built yet.** See the canvas for the decisions.

## Start here
| File | What |
|---|---|
| [docs/00_team_proposal.md](docs/00_team_proposal.md) | The team proposal (source of truth for what we agreed) |
| [docs/01_course_context.md](docs/01_course_context.md) | Everything the slides say: deadlines, grading, method, lab lessons, theory to cite |
| [docs/02_project_canvas.md](docs/02_project_canvas.md) | **Canvas** with the decisions agreed on 17 Nov; [OPEN] items still to decide |
| [evals/cases.yaml](evals/cases.yaml) | Early draft of the 10 eval cases (5 typical, 3 edge, 2 attacks), to be rewritten by the eval owner |
| [evals/labelling/](evals/labelling/) | **Labelling the eval cases:** guide + one Excel workbook per team member (FN, CB, LE) |
| [data/](data/) | A fictional CV and postings (one with a prompt-injection attack). Real CVs go in `data/private/` (git-ignored). |

## Setup (once per laptop)
Requires [uv](https://docs.astral.sh/uv/) and, for the local model, [Homebrew](https://brew.sh/) on a Mac.

**1. Python environment**

```bash
uv sync
```

```bash
cp .env.example .env
```

**2. Local model (free, private): Ollama + qwen3:8b, about 5.2 GB**

```bash
brew install ollama
```

```bash
ollama serve
```

Leave `ollama serve` running in its own terminal, then in another one:

```bash
ollama pull qwen3:8b
```

If your laptop has less than 16 GB of RAM, use a free online tier instead (Groq or Gemini, see `.env.example`),
**with fictional CVs only**.

**3. Editor:** in VS Code the interpreter is `.venv`. To use the notebooks kernel:

```bash
uv run python -m ipykernel install --user --name honestapply --display-name "Python 3.12 (HonestApply)"
```

## Run the eval cases

```bash
uv run python -m honestapply.run_case E1
```

Runs one case: prints the trace step by step, compares the result with our labels in `evals/cases.yaml`,
asks "Apply? (y/n)" and saves the trace in `traces/`. To run every case that has a posting and labels:

```bash
uv run python -m honestapply.run_case --ready --no-gate
```

### Local model: what we learned (18 Nov)
- Qwen3 "thinks" before answering, which makes a trivial request take 30–70 s. Turn it off in the code with
  `OpenAIChatModelSettings(openai_reasoning_effort="none")`: answers then take about 1 s. Writing `/no_think` in the prompt does not work.
- With thinking off, typed output works with `NativeOutput` or `PromptedOutput`, not with the default tool-based output.
- Tools and typed output **in the same request** don't work on this model: it skips the tool and guesses.
  Use text output when the agent needs tools, then a separate typed call.

## Deadlines
- **19 Nov:** prototype clinic. Bring the canvas, an architecture photo, the 10 eval cases, a first working slice with a trace, and our question.
- **26–27 Nov / 3 Dec:** presentation (15 min + Q&A). Group E's date still has to be confirmed.
