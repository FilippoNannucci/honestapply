# HonestApply

**AI Frontiers: Large Language Models (EM84) · LUISS · Project work · Group E**
Chiara Baldoni · Linus Tristan Eickmeier · Filippo Nannucci · Nurkhanym Ziyabek

An **honest job application agent** for Workday. See the team proposal for the idea.
**Status (26 Nov):**
- **Working:**
  - the posting → requirements → CV evidence → match score pipeline;
  - a local server with `/match`, `/fill` and `/entries` (form fields, blocklist, NLI check);
  - an agent for Application Questions that can reuse the user's saved answers;
  - the Chrome extension on the mock Workday page and on a real Workday site (My Information: 15/16 fields, My Experience with dates, degrees, languages and skills).
- **Measured:**
  - form-fill on mock Workday: 43/59 right and ticked, 0 wrong (3 runs);
  - NLI faithfulness check: 0 misses on 19 supported claims, 8/21 false blocks (held-out v2);
  - Application Questions: agent 13/17 correct vs single call 8/17;
  - label agreement (CB, LE): 2/23 disagreements, Cohen's kappa 0.90.
- **In progress:** the presentation (Fri 4 Dec; slides uploaded by Thu 3 Dec); labels for 7 of 10 eval cases (waiting for FN).

## Start here
| File | What |
|---|---|
| [docs/05_handover.md](docs/05_handover.md) | **Start here (26 Nov):** where things stand, what is left before 4 Dec (slides uploaded by Thu 3 Dec), how to run the demo |
| [docs/00_team_proposal.md](docs/00_team_proposal.md) | The team proposal (source of truth for what we agreed) |
| [docs/01_course_context.md](docs/01_course_context.md) | Everything the slides say: deadlines, grading, method, lab lessons, theory to cite |
| [docs/02_project_canvas.md](docs/02_project_canvas.md) | **Canvas** with the decisions agreed on 17 Nov |
| [docs/HonestApply_canvas_19Nov.pdf](docs/HonestApply_canvas_19Nov.pdf) | The one-page canvas (official) |
| [docs/architecture/architecture_v3.png](docs/architecture/architecture_v3.png) | The architecture diagram (official) |
| [docs/03_questions_for_professors.md](docs/03_questions_for_professors.md) | Our questions for the professors, and the answers we got |
| [docs/04_extension_backend_contract.md](docs/04_extension_backend_contract.md) | **Contract** between the Chrome extension and the backend: calls, field names, value formats |
| [evals/cases.yaml](evals/cases.yaml) | The 10 eval cases (5 typical, 3 edge, 2 attacks) |
| [evals/labelling/](evals/labelling/) | **Labelling the eval cases:** guide, one Excel workbook per labeller, agreement report |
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

```bash
ollama pull bge-m3
```

`bge-m3` makes the embeddings that search the CV.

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

## Run the backend server

```bash
uv run honestapply-server
```

Starts the local API on `http://127.0.0.1:8000`: `GET /health`, `POST /match`, `POST /fill`, `GET /entries`. It needs `ollama serve`
running. The calls are described in `docs/04_extension_backend_contract.md`. The extension's stub
(`mock_workday/stub_backend.py`) uses the same address, so run one or the other.

The first `/fill` that writes a Role Description downloads the NLI model (about 1.1 GB, once). After a `git pull`,
run `uv sync` again: the server added `fastapi`, `uvicorn`, `transformers`, `torch`, `sentencepiece` and `babel`.

Tests:

```bash
uv run pytest
```

Plain code, under a second. `uv run pytest -m nli` also runs the NLI model; `uv run pytest -m ollama` runs the end-to-end tests with the local model (about a minute).

### Local model: what we learned (18 Nov)
- Qwen3 "thinks" before answering, which makes a trivial request take 30–70 s. Turn it off in the code with
  `OpenAIChatModelSettings(openai_reasoning_effort="none")`: answers then take about 1 s. Writing `/no_think` in the prompt does not work.
- With thinking off, typed output works with `NativeOutput` or `PromptedOutput`, not with the default tool-based output.
- Tools and typed output **in the same request** don't work on this model: it skips the tool and guesses.
  Use text output when the agent needs tools, then a separate typed call.

## Deadlines
- **19 Nov:** prototype clinic (done).
- **23 Nov:** agreed labels in `evals/cases.yaml` (3/10 done, 7 waiting for FN).
- **Thu 3 Dec:** slides uploaded.
- **Fri 4 Dec:** Group E presents (15 min + Q&A).
