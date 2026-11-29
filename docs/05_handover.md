# Handover to Linus and Chiara (26 Nov 2026)

Filippo will not present on Fri 4 Dec (slides uploaded by Thu 3 Dec). Linus (LE) and Chiara (CB) take the project from here and present it.
This page says where things stand, what is left, how to run the demo on your own laptop, which limits to state,
and which decisions are already taken. Details live in the files it points to.

## 1. Where things stand
Everything below is on `main`.

| Part | State | Where |
|---|---|---|
| Match pipeline (posting → requirements → CV evidence → score) | works, with traces | `src/honestapply/pipeline.py`, `run_case.py` |
| Local backend (`/health`, `/match`, `/fill`, `/entries`) | works | `src/honestapply/server.py` and modules; contract in `docs/04` |
| NLI check on tailored text | works (one sentence, one CV entry; threshold 0.8) | `faithfulness.py` |
| Agent for Application Questions, with saved answers | works | `agent.py`, `answers.py` |
| Chrome extension (side panel) | works on the mock; tried on two real Workday sites | `extension/` (`GUIDE.md` explains the code) |
| Mock Workday page and stub backend | works | `mock_workday/` |

### Measured (one run each: single samples, not averages)
| What | Result | File |
|---|---|---|
| Application Questions, 17 fictional questions: single call / pipeline / agent | right 7 / 12 / 13, wrong 3 / 0 / 0; LLM calls 17 / 37 / 69; seconds 130 / 169 / 203 | `evals/questions_comparison.md` |
| Single call vs pipeline on `/match`, E1, A1, A2 | same labels; the single call does not flag the injection in A1, and its score disagrees with its own labels in 2 of 3 cases | `evals/baseline_vs_pipeline.md` |
| NLI check, 40 new pairs (v2) | misses 0/19, false blocks 8/21 (old code: 1/19, 6/21) | `evals/faithfulness_heldout_v2_results.md` |
| `/fill` on the mock, 3 runs, 59 fields | no wrong value ticked; 43 right and ticked, 7 right but left to check, 6 correctly left to the user or blocked | `evals/form_fill_results.md` |
| Extension on the mock with the stub, 57 fields | 43 filled, 7 to check, 4 typed in the panel, 2 left in the form, 1 blocked | `extension/TEST_REPORT.md` |

The 17 questions were also used to fix the agent's code, so they are a development set, not a test set.

### Two real Workday sites (25–26 Nov, Giulia's fictional data, nothing saved or sent)
- **My Information** on a site in Italian: 15 of 16 fields.
- **My Experience** worked with "Add": dates, 2 degrees, 3 languages, 6 Skills. Each section starts empty there, with only an "Add" button.
- **Lists:** Workday names entries its own way ("Microsoft Excel", not "Excel"), so the backend chooses among what the list shows. When a search finds only one entry, Workday chooses it by itself.
- **Not tried yet on a real site:** Field of Study from the whole list (fixed on 26 Nov) and attaching the PDF CV.
- No company name from these sites goes in the repo.

## 2. What is left before 4 Dec (slides uploaded by Thu 3 Dec)
These dates are proposals: change them between you.

### Blocking
1. **Labels of the 10 eval cases.** Due Sat 28 Nov.
   - **Who labelled what.** Your two workbooks are in. Filippo's 7 sheets (T1, T3, T4, E2, E3, A1, A2) are still empty.
   - **If Filippo does not fill them:**
     - T1, T3, E3, A2 keep only LE's labels;
     - T4, E2, A1 keep only CB's labels;
     - T2, T5, E1 have two labellers, so the agreement number comes from those three.
   - **Then:**
     1. `uv run python evals/compare_labels.py` to get the agreement;
     2. settle the disagreements together;
     3. write the agreed labels in `evals/cases.yaml`, with `labelled_by`.
   - **Rule:** nobody runs the system on T1–T5, E2, E3, or tunes anything by looking at them, before step 3.
2. **The 10-case comparison:** single call vs pipeline (vs agent where it applies). Due Sun 29.
   Run `uv run python evals/compare_baseline.py` once the labels are in. The course asks for 10 cases, baseline against final.
3. **Slides**, for 15 minutes + Q&A. There is no `presentation/` folder yet. Draft by Sun 29, a timed rehearsal on Tue 1 Dec.
   A possible outline:
   1. problem and users: the survey and Workday's own autofill (section 5);
   2. what HonestApply does;
   3. architecture (`docs/architecture/architecture_v3.png`);
   4. why L3: the three-way comparison;
   5. honesty: NLI check, blocklist, `needs_review`, prompt injection;
   6. numbers;
   7. demo;
   8. limits (section 4);
   9. who built what.

   Prof. Di Somma suggested presenting it from the business side. Prof. Lomonaco grades on understanding of the course concepts, so keep both.
4. **Demo:** the live run on the mock and a backup recording, ready by Mon 30.
   - The script is `mock_workday/DEMO_SCRIPT.md` (a draft, 25 Nov). It has one sentence to update: Skills now works on a real site too.
   - Optional: a recording of a real Workday run with fictional data, stopped at Review.
5. **E-mail Prof. Lomonaco this week** (`docs/03`):
   - Q15: is a recorded demo accepted?
   - Q16: is the grade per team or per person, and must we say who built what?
   - Q17: is the two-step agent acceptable?

### Important
- **Explain every line you show** (course rule). Read before the rehearsal:
  - `docs/04` (the whole system's behaviour);
  - `extension/GUIDE.md`;
  - the docstrings of `agent.py` and `form_fields.py`;
  - your own eval files.
- **Freeze on Mon 30 Nov:** after that, only fixes, numbers, slides and rehearsal.

### After 4 Dec (not needed for the talk)
- a check for acronyms (the HRIS case);
- a single memory of answers instead of two;
- saved answers on My Information;
- `/match` on real Italian postings (`pipeline.py` is shared code).

## 3. Run it on your laptop
### The demo, with the stub (no model needed; any laptop with `uv` and Chrome)
1. `git pull`, then `uv sync`.
2. In two terminals, from the project folder:
   - `uv run python -m http.server 8080 --bind 127.0.0.1 --directory mock_workday`
   - `uv run python mock_workday/stub_backend.py`
3. Chrome:
   1. open `chrome://extensions`, turn on Developer mode, then Load unpacked → `extension/`, and pin the icon;
   2. in the panel, save `mock_workday/cv_01_giulia_rossi.pdf` as "Your CV file";
   3. click "Forget saved answers".
4. Open `http://127.0.0.1:8080/job.html` and follow `mock_workday/DEMO_SCRIPT.md`.
5. Dry run: `uv run --no-project --with playwright python extension/test_panel.py` must end with the table of numbers.

The stub replays fixed answers. The Application Questions answers were recorded from the real backend.

### The real backend (needs Ollama; a Mac with 16 GB)
1. `brew install ollama`, then keep `ollama serve` running in its own terminal.
2. `ollama pull qwen3:8b` (about 5.2 GB) and `ollama pull bge-m3` (embeddings).
3. `cp .env.example .env`. The defaults use Giulia's fictional CV, profile and saved answers.
4. `uv run honestapply-server` (port 8000: stop the stub first).
5. The first `/fill` that writes a Role Description downloads the NLI model (about 1.1 GB). Do it once before the talk, on good wifi.

How long it takes with the real model:
- `/match`: about 35 s;
- a Role Description: 20–35 s the first time, instant after that;
- an Application Question: about 9 s.

That is why the live demo uses the stub.

Tests: `uv run pytest` (fast), `uv run pytest -m nli`, `uv run pytest -m ollama`.

## 4. Limits to state openly
- **Our own data.**
  - One fictional CV (Giulia), our own mock page, our own expected values.
  - Real Workday was tried on two sites with fictional data only.
- **Small evaluation sets**, one run each: 10 postings, 17 questions, 40 NLI pairs. One pair moves a rate by about 5 points.
- **The NLI check is strict.** It blocks 8 of 21 faithful sentences, and each block costs a rewrite. Scores are less sharp across languages (Italian posting, English CV).
- **Role Descriptions on the mock** are faithful but often not tailored: the first job came back as the CV's own bullets.
- **One exception to "nothing changes before approval".** When a search in a list finds a single entry, Workday chooses it by itself. The extension removes it at once and checks that it is gone. Nothing is ever saved: "Save and Continue" and "Submit" are the user's.
- **Two memories of answers:**
  - the panel's (same question text, this browser);
  - the backend's saved answers (matched by meaning, Application Questions only).
- **"Add" sections are found by their English or Italian title.** In other languages nothing is pressed.
- **The local model is slow** (section 3).

## 5. Slide material that is not elsewhere in the repo
- **Survey (anonymous, 9 answers, 8 of them applying, a convenience sample).** Also in the WHY box of `docs/HonestApply_canvas_19Nov.pdf`.
  - Who: data and analytics roles 7/8; 16+ applications this season 5/8; at least half of them on Workday 7/8.
  - Time: one application always took under 30 minutes, so the pain is volume and repetition.
  - Autofill: it filled fields wrongly for 7 of the 7 who used it.
  - Tools: chatbots 8/8, autofill extensions 0/8.
  - AI: 4/8 say AI wrote something untrue or exaggerated about them.
- **Workday's own "Autofill with Resume"**, one real run on a team member's real application (20 Nov; an example, not a statistic):
  - My Information: of the 9 fields a CV can fill, 4 correct, 3 wrong (name in capitals twice, phone with the prefix inside), 2 empty. A tenth field, Phone Device Type, was filled with "Main"; we took it out because it is a profile fact, not a CV fact.
  - My Experience: the 2 jobs were created with broken formatting; Education, Skills, Certifications and Websites were left empty.
  - Application Questions: 0 of 9 filled. All 9 were legal questions: work permit, non-compete, conflicts of interest.

## 6. Decisions already taken (don't reopen them for the talk)
| Date | Decision | Where |
|---|---|---|
| 17 Nov | No OpenAI models: local `qwen3:8b` on Ollama, Pydantic AI; free online tiers only with fictional CVs | `docs/02`, `CLAUDE.md` |
| 17 Nov | Architecture A: a pipeline for the known steps, an agent only for Application Questions (the L3 argument) | `docs/02` |
| 17 Nov | Tailor the CV inside the form (Role Description), using only CV facts, checked by NLI | `docs/02` |
| 17 Nov | Never submits, never handles login or codes, never touches voluntary disclosures | `docs/04` |
| 19 Nov | Two-step agent on `qwen3:8b`: a tool loop, then a separate typed call (`experiments/tool_and_schema.py`) | `docs/03` Q17 |
| 20 Nov | Proposals start ticked; the extension writes every type of field and may click inside a field | `docs/04` |
| 24 Nov | Blocked: disclosures, sensitive data, login, consent or signature given now. A question about a past agreement (non-compete) is not blocked | `docs/04` |
| 25 Nov | `needs_review`: anything unsure arrives unticked with its reason; since 26 Nov, only an exact name stays ticked | `docs/04` |
| 25–26 Nov | Outside a field only "Add" (up to the CV's count) is pressed; "Apply Manually" is opened as a link | `docs/04` |
| 26 Nov | Lists are looked at inside one "Propose values": one approval click; "Propose values" also works without a checked posting | `docs/04` |
| always | Real CVs only on the laptop, in `data/private/` (git-ignored); no company names from real applications and no personal data in the repo | `CLAUDE.md` |

## 7. Working on the repo
- **Branches.** The repo is on Filippo's GitHub. Keep working as Linus has: a branch per task, a pull request, pull before you push.
- **Never commit** `.env`, `data/private/` or `traces/` (traces can hold CV text).
- **`CLAUDE.md`** was written for Filippo's AI sessions. In your own sessions, read "Filippo" as yourself, as your task briefs already do. Its work-area table and eval rules still hold.
- **What existed only on Filippo's laptop** (his session notes, the real-site test logs, the autofill log) is summarised in this page.
