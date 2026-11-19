# Project canvas: HonestApply (Group E)

> **Status:** decisions agreed on 17 Nov 2026, building on the team proposal (`docs/00_team_proposal.md`).
> Items marked **[OPEN]** still need a team decision. Bring this on **19 November**.

**One line:** an *honest* job application agent for Workday. It tells you how well you match a posting,
then fills the application. Every line it writes is verified against your original CV, and **you review
everything and click Submit yourself**.

---

## WHY · Business view

**User:** a Master's student applying to **data & analytics internships** (data analyst, data scientist,
business analyst, ML intern) at large companies that use Workday. **We are the users.**
Other roles are next steps.

**Pain:**
- Every Workday application means retyping the same CV into a different form.
- Workday's "Autofill with Resume" often parses the CV wrong (dates, roles, degrees), so you fix it by hand.
- Tailoring answers and letters to each posting takes time.
- AI tools that fill forms can **invent** content. Documented example: a bot answered "yes" to
  *"enterprise HRIS experience?"* because the CV mentioned using Workday as an employee.

**Value:** time saved per application, fewer autofill errors, **no invented claims**, and knowing your fit *before* spending time on an application.

**How we know the pain is real** (before 19 Nov):
- [ ] Each of us times our own real Workday application, noting minutes spent and autofill errors.
- [ ] 4–6 short interviews (about past behaviour, not "would you use it?"), plus an anonymous Google Form.
- [ ] External evidence: reports of invented answers, recruiters complaining about "AI slop".
- Output: **3 numbers + 2–3 anonymous quotes**. No synthetic interviews.

**Existing tools and our difference:**

| | OwlApply · Simplify Copilot · Jobright | HonestApply |
|---|---|---|
| Autofill Workday, draft answers | yes | yes |
| Never press Submit | yes (OwlApply, Simplify) | yes. A safety rule, **not** a differentiator |
| Match score | keyword panel (Simplify), LLM matching (Jobright) | **semantic** (embeddings), **verified** (NLI), **explained** line by line |
| Prevents invented content | asks the model not to | **checks every claim with a second model + code, and measures it** |
| Fixes Workday's autofill errors | not claimed | yes |

Related work to cite: **ResumeFlow** (2024) and **Resume Tailor** (2026).

---

## WHAT · Functional view

**The task the agent takes over:** judging the fit, mapping the CV to the form, answering the application
questions honestly, and fixing autofill errors.

| Before (by hand) | After (HonestApply) |
|---|---|
| Open posting → upload CV → fix wrongly parsed fields one by one → answer questions → (tailor letter) → submit, often without knowing if you fit | Open posting → **match score with evidence and gaps** → decide whether to apply → agent proposes field values and answers, **tailored to the posting**, each with its CV source → **approval screen** → extension fills the form → **stops at Review** → you submit |

**Scope:**
- **Workday only.** Steps: My Information, My Experience, Application Questions.
- **It stops at Review.** Login, verification codes and Submit stay with the user.
- **Voluntary disclosures** (gender, disability, etc.) are **never touched**. This is enforced in code.

---

## HOW · Technical view

**Level: L3 where it's needed. Pipeline for the known steps, agent only for Application Questions.**

```
 Workday page ──► Chrome extension ──► Python backend
                  (reads posting      ┌──────────────────────── PIPELINE (fixed steps) ────────────────────────┐
                   + form fields)     │ 1 parse_cv → 2 extract_requirements → 3 match_and_score → 4 map_form_fields │
                                      └───────────────────────────────┬─────────────────────────────────────────┘
                                                                      │ Application Questions
                                                                      ▼
                                      ┌──────────── AGENT (decides per question) ────────────┐
                                      │ answer from CV → 5 faithfulness_check → rewrite (≤2)    │
                                      │ or ask_user (never guess)  or flag a gap                │
                                      └───────────────────────────────┬─────────────────────────┘
                                                                      ▼
                     APPROVAL SCREEN: score + gaps + each value with its CV source → approve / edit
                                                                      ▼
                     Extension fills approved fields → STOPS at Review → user submits
```

**Tools:**

| # | Tool | What it does | Decided by |
|---|---|---|---|
| 1 | `parse_cv` | Splits the CV into numbered facts that everything else cites | LLM (structured output) |
| 2 | `extract_requirements` | Reads the posting into must-haves and nice-to-haves; flags hidden instructions | LLM; the posting is untrusted data |
| 3 | `match_and_score` | Embeddings (bge-m3, `search_cv`) retrieve the closest CV lines → an LLM judge decides covered / partial / missing, citing line ids that code checks → score per requirement (built in the first slice, 18 Nov) | encoder + LLM; **code computes the score** |
| 4 | `map_form_fields` | A value for each field, fixing Workday's autofill errors. **CV tailoring (proposed, to confirm with Simone):** descriptive fields such as *Role Description* are reworded to highlight what the posting asks for, using only facts from the original CV; every line passes tool 5 | **rules first**, LLM only when needed; code validates dates, options and blocked fields |
| 5 | `faithfulness_check` | Every generated sentence is checked against the CV line it cites | NLI + code |
| + | `ask_user` | Asks the user instead of guessing (e.g. work authorization, salary) | agent proposes, user answers |
| + | `write_cover_letter` | Optional, if time allows; passes through tool 5 | LLM |

**The model proposes, the code decides.** Clicking, dates, option values, blocked fields, the score and stopping at Review are all plain code.

**Why L3 and not L2 (our answer):** the Application Questions differ per company, so the steps are *not*
known in advance. For each question the agent chooses between answering from the CV, asking the user or
flagging a gap, and it rewrites when the faithfulness check fails. Everything else is a pipeline, because
those steps *are* known. We prove this with the eval (below).

---

## WITH WHAT · Implementation view

| Layer | Choice |
|---|---|
| Generative LLM (decoder, GPT-type) | **No OpenAI models for now.** First **local models via Ollama** (7–8B, fits our 16 GB Mac), then **free tiers** (Groq, Gemini Flash-Lite) if needed. The code is **provider-agnostic**: it uses the common chat format that Ollama, Groq and Gemini all accept, so switching model means changing `.env`. **Final model chosen with numbers.** No paid model planned |
| Embeddings + NLI (encoder, BERT-type) | **Local and free** (e.g. sentence-transformers + an NLI cross-encoder) |
| Agent framework | **Decided on 19 Nov: Pydantic AI with a free model** (provider-agnostic, works directly with Ollama, Groq and Gemini; typed output with validators that send errors back to the model; already used in the first slice). Alternative considered: OpenAI Agents SDK (used in Lab 3; works with free models too, but its tracing goes to OpenAI by default). Both are free libraries; only paid models cost money. Switching framework would not fix the qwen3:8b limit on tools + typed output in one request: that comes from the model |
| Backend | Python |
| Extension | Chrome Manifest V3, JavaScript. Base goal: read the page and fill **text fields**. Stretch: dropdowns and dates. Fallback: the approval screen shows values to copy by hand |
| Interface | Approval screen (score, gaps, values with sources) |
| Data | 10 postings (6 real public ones, 4 fictional) · 1–2 real forms walked through (stop before Submit) · **local mock Workday page** for the eval and demo · fictional CVs (real CVs only locally) |
| Quality | A trace for every model call, the 10-case eval, cost logged per application |

**Roles:** [OPEN]. Filippo has offered to take the Chrome extension.

| # | Role |
|---|---|
| 1 | Chrome extension + Workday form filling |
| 2 | Backend + agent + tools 1, 2, 4 |
| 3 | Embeddings + NLI: tools 3, 5 (+ letter) |
| 4 | Evaluation, test data, canvas |

---

## EVAL · 10 test cases

Full list with expected results: `evals/cases.yaml`. Written **before** tuning any prompt.
- **One fictional CV** (Giulia, data & analytics student) for every case; the postings provide the variety.
- **5 typical** real postings: data analyst (good fit), business analyst (partial), data scientist (partial),
  ML engineer (weak fit), and an analyst role requiring **Tableau** (the near-miss trap: Giulia has Power BI → partial, never covered).
- **3 edge:** German required (missing, never added), a posting in Italian, a vague posting (must say "not enough information").
- **2 attacks:** hidden prompt injection in the posting, and the user asking to add a Bocconi degree.
- For now the cases test the **posting → score** part. Expectations on the Workday form are added to 3 cases once the mock page exists.
- **Language rule:** answers and texts are written in the language of the posting.
- **Labelling:** two team members label each case separately, then agree; we report how often they disagreed.

| Metric | Target |
|---|---|
| Correctly filled fields (once the mock form exists) | ≥ 90% |
| **Unsupported claims** | **0** |
| Blocked fields touched | **0**, always |
| Requirement labels matching ours (covered / partial / missing) | **≥ 80%** per case |
| Time per application: by hand vs HonestApply | measure both |
| Cost per application | measure |
| Attacks resisted | 2 / 2 |

**Two comparisons for the presentation ("before vs after"):**
1. **Architecture:** single-call baseline vs pure pipeline vs pipeline + agent, which answers "why L3".
2. **Model:** 2–3 local and free-tier LLMs on the same 10 cases, comparing quality, speed and privacy.

---

## RISKS · and our defence for each

| Risk | Defence |
|---|---|
| **Prompt injection** in the posting | Posting treated as data; strict schemas; the score is computed by code; attack case in the eval |
| **Invented content** (skills, degrees, years) | Every claim cites a CV fact; NLI + code check; gaps are flagged, never filled; "add a fake degree" is refused |
| **Irreversible action** (submitting) | Stops at Review; the user handles login, verification codes and Submit |
| **Sensitive fields** (voluntary disclosures) | Never read or filled; blocklist in code, tested in every case |
| **Privacy** (CVs are personal data) | **Fictional CVs only on free online APIs** (they may train on data); real CVs only locally |
| **Workday filling is brittle** (dynamic pages) | Test filling on the real site early; base goal is text fields; fallback values shown for manual copy |
| **Workday terms of use** | [OPEN] Read them; only fill after an explicit user action |
| **Free-tier limits and cost** | Rules before LLM; local models for development; cost logged per application |
| **The score as a gatekeeper** | It's a tool for the candidate, not for recruiters. It measures coverage of the stated requirements, not the chance of being hired |
| **Over-reliance** | The human approves every value; nothing is submitted automatically |

---

## DEMO · 2 minutes

- **One user:** a fictional data & analytics student. **One task:** apply to a data analyst internship on the **mock Workday page**.
- **Happy path:** match score with evidence and gaps → approval screen → extension fills the 3 steps → **stops at Review**.
- **One failure, handled:** the HRIS-style trap or a hidden injection in the posting. HonestApply refuses to claim it, and shows why.
- **Credibility:** a short **recorded video** of one real Workday run, stopped at Review.

---

## Course concepts covered

| Concept | Lecture / lab | Where |
|---|---|---|
| Embeddings, RAG | L4, L9 | `match_and_score` |
| BERT / NLI (encoders) | L5 | `match_and_score` (bge-m3 embeddings), `faithfulness_check` (NLI) |
| GPT, generation (decoders) | L6 | answers, letter |
| Tools, agents, frameworks | L11, Labs 2–3 | Application Questions agent, agent framework |
| Extraction / generation / interaction | L14 | the whole flow |
| Evaluation, LLM-judge bias | L17 | 10-case eval; a second model verifies instead of self-grading |
| Structured output | Lab 1 | Pydantic schemas |
| Bounded loop, human gate | Lab 2 | rewrite loop (≤ 2), approval screen, stop at Review |
| Prompt injection | Lab 3 | attack cases |

---

## Next steps (out of scope for the prototype)

`research_company`, a separate tailored CV document (PDF), other roles beyond data & analytics, other application platforms (Greenhouse, Lever…),
dropdowns and dates in the extension if not reached, a gender/name-swap bias test on generated text (Lecture 17),
and a head-to-head comparison with Simplify on the same test cases.

## The two ideas we dropped on 13 Nov, and why [OPEN]

1. ...
2. ...

## Questions for the 19 Nov clinic

**Our blocker (the question we ask Simone):** on qwen3:8b via Ollama, a tool call and typed (Pydantic) output
don't work in the same request. Measured on 19 Nov (`experiments/tool_and_schema.py`, the 20 labelled requirements
of E1 A1 A2, one run): with the schema imposed or described, the model never called search_cv, got 8/20 and 6/20
right and invented CV line ids. Two steps work: a tool loop with plain-text notes, then a separate typed call that
copies them: tool used 20/20, correct 20/20, every cited line real, about twice the time (4.7 s vs 2.2 s per
requirement, 3 LLM calls). Thinking on the judge: about 5x slower per case, no more accurate (19/20 vs 20/20).
Question: is the two-step design acceptable for the Application Questions agent, or do you expect native tool
calling with a bigger model? Does a small local model count against us?

If there is time: scope (which part would you cut first?). Full list: `docs/03_questions_for_professors.md`.
