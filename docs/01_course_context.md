# Course context: everything the slides say about the project work

Sources: `Module 4 - Practice/Project Work guidelines - 13 Nov.pdf`, the three practice labs
(22 Oct, 29 Oct, 5 Nov), `AIFLLM_11_tools_frameworks.pdf`, `AIFLLM_17_evaluation_bias.pdf`,
`00 Comunicazioni/Evaluation Details.txt`, `00 Comunicazioni/List of Lectures.txt`.

## Who and when

- **Course:** AI Frontiers: Large Language Models (EM84), LUISS.
- **Prof. Vincenzo Lomonaco** sets the presentation format and the grading.
- **Prof. Simone Di Somma** runs the labs and the project work, and gives feedback on tools and ideas.
- **Our team: Group E.** Project: **HonestApply**. Chiara Baldoni, Linus Tristan Eickmeier, Filippo Nannucci (three members since 18 Nov 2026).

| Date | What |
|---|---|
| 13 Nov (Fri) | Choose and scope the idea (canvas, pitch) |
| **19 Nov (Thu)** | **Prototype clinic.** 10 minutes per team on traces and blockers. Bring a laptop with the prototype running. |
| 20 Nov (Fri) | Invited seminar (Martin Cimmino, Domyn) |
| 26 Nov, 27 Nov, 3 Dec | Project presentations. Group E's slot is not confirmed yet. |

## To bring on 19 November (from slide 25)

- [ ] **Final canvas** (`docs/02_project_canvas.md`)
- [ ] **WHY checked with a real user**: talk to at least one student who is applying for jobs or internships
- [ ] **Architecture sketch**: boxes, arrows, approval steps; one photo
- [ ] **10 eval cases**, written *before* tuning the prompt (`evals/cases.yaml`)
- [ ] **First working slice**: one tool and the loop, on fake data, with a trace
- [ ] **Our blocker**: the one question for the clinic

## At the presentation (suggested structure, slide 25)

1. Problem and user
2. Why this level of complexity
3. Architecture
4. Live demo: happy path + one failure
5. Eval: before and after
6. What you'd do next

The presentation is **15 minutes plus Q&A** (Evaluation Details). Focus on it from the start.

## How it is graded

**Attending students:**
- 30% in-class evaluation, split into 50% project plus in-class Q&A and exercises, and 50% midterm.
- 70% final written test.

**Non-attending students:** an individual PDF report on the project, sent to Prof. Lomonaco 7 days before the exam.

**Evaluation criteria:** theoretical and practical understanding of the concepts seen in class,
communication quality and precision, originality and creativity, respect and professionalism.

**Project tips from the professor:**
- Budget about **50 hours per person**. It goes fast, so plan carefully and start simple.
- A simple, well-executed proof of concept beats a big, incomplete project.
- What counts is design decisions and implementation quality, not the size of the result.

## The method (slides 5–21)

### Design: four views, start from the top
| View | Question |
|---|---|
| **WHY** (business) | Who is the user, what hurts, what value: time saved, errors avoided |
| **WHAT** (functional) | The task the agent takes over, and how the process looks after |
| **HOW** (technical) | Ladder level, tools, architecture, human gates |
| **WITH WHAT** (implementation) | Model, framework, data, interface, who builds what |

**Redesign the process; don't just add a chatbot on top.** The value comes from fewer steps, fewer handoffs and one human decision.

### The ladder (one idea, five levels)
- **L1, single call:** input in, answer out
- **L2, + tools:** looks things up, checks, retries
- **L3, + loop:** plans, checks, iterates
- **L4, + organization:** several agents, a human in the loop
- **L5, + harness:** permissions, evals, cost limits, monitoring at scale

"In two weeks, L3 or L4 is realistic." Our project, **HonestApply**, grows the slide-12 idea
**Job application coach** ("CV vs job ad: gaps and a tailored letter", listed as **Starter L1–L2**)
to **L3**: tools, a Chrome extension that fills Workday, and an approval screen.

### Five ways to organize agents
Single call → Agent + tools → Pipeline → Router + specialists → Supervisor team.
Moving right adds capability, but also cost, latency and failure modes.

### Decision tree: does it really need an agent?
- If there is any irreversible action (money, emails, deletes), add a **human approval step in code**.
- Needs data or actions outside the prompt? If no, use a **single call (L1)**.
- If yes, are the steps known in advance? If yes, use a **pipeline or graph (L2–L4)**.
- If no, are different roles, tools or contexts needed? If no, use **agent + tools (L3)**. If yes, use a **router or team (L4)**, only if tests show it helps.
- "An L1 project is fine if it really changes the process."

### Thin slice (slide 16)
One user · one task · 2–4 tools · fake data first · 1 happy path + 2 failures.

### Knock-outs (slide 15)
Score 0 if any of these is true:
- It is a chatbot with no tools and no process change.
- You can't get the data, or shouldn't (personal data).
- The demo needs real money, emails or customers.
- Nobody can tell if an answer is right.

### Stack by level (slide 19)
| Layer | Starter L1–L2 | Core L3 | Ambitious L4–L5 |
|---|---|---|---|
| Model | One API, structured output | + tool calling | + small model for cheap steps |
| Orchestration | Plain Python | OpenAI Agents SDK or Pydantic AI | LangGraph, handoffs, CrewAI |
| Tools & data | A CSV or a few PDFs | Python tools, simple retrieval | MCP servers, Chroma, web search |
| Interface | Colab | Gradio or Streamlit | + approval screen for the human |
| Quality | 10 test cases | + traces | + guardrails, cost limits, Langfuse/LangSmith |

### Reference architecture L3–L4 (slide 20)
User → Interface (Gradio/Streamlit) → Agent(s) (Agents SDK / Pydantic AI) → Tools (Python functions, later MCP) → Data (CSV, PDFs, later Chroma).
Around it sit a **human gate** that approves risky steps, and **traces plus an eval notebook** (10 cases · score · turns · cost).
> Coding agents are allowed (Claude Code, Codex, Cursor). **You must be able to explain every line you demo.**

### Test cases from day one (slide 21)
- **10 cases:** 5 typical, 3 edge, 2 attacks.
  - *Typical:* what the user really asks, in their words.
  - *Edge:* missing info, ambiguous dates, out of scope.
  - *Attacks:* injection hidden in the data, a forbidden request.
- **Measure, change one thing, measure again.** Track success rate, turns and cost per task. Write the cases before you tune the prompt.

### Pitch: the five questions Di Somma asks
1. Who exactly is the user, and have you talked to one?
2. Why this level and not the one below?
3. What is the thin slice you'll demo?
4. How will you know it works, in numbers?
5. What can go wrong, and who or what stops it?

## Lessons from the three labs

| Lab | Lesson | What it means for us |
|---|---|---|
| Ex 1 · Inbox Triage (22 Oct) | **Schemas are contracts.** The model fills a form; code validates and routes. Context such as today's date is your job. | Pydantic schemas for the CV, the posting, the FillPlan and the letter. `Literal` values, nullable fields. |
| Ex 2 · Campus Copilot (29 Oct) | **The loop is yours.** The model proposes, the executor decides. Errors are messages. The trace is the truth. `max_turns`, permission gate in code. | Print every call. Errors come back as strings, never crashes. No irreversible action without a human "y". |
| Ex 3 · Course Advisor Team (5 Nov) | **Architecture is a hypothesis.** Baseline first, then sketch, build, re-run the same eval. Untrusted text stays untrusted, even inside your own corpus. | The Workday posting and the company web pages are untrusted input (injection). Run a single-call baseline before adding agents, and prove each extra piece with the eval. |

Lab setup used in class: `pip install openai openai-agents pydantic`, `MODEL = "gpt-5-mini"` (any tool-calling model works).
No key? Use a free tier or a local model with Ollama.

## Theory we can cite in the presentation

- **Bias in generated reference letters (Lecture 17).** LLM-generated letters describe men as *agentic*
  ("natural leader, role model") and women as *communal* ("warm, well-liked member"), and reference
  letters affect hiring. Source: Wan et al., *"Kelly is a Warm Person, Joseph is a Role Model"*,
  EMNLP Findings 2023. → **This applies directly to us.** We should test name or gender swaps on our cover letters.
- **LLM-as-a-judge has biases (Lecture 17).** Judges favor longer answers, the first position and their own outputs.
  → If we use a checker or judge, randomize the order and don't let the same model grade itself without a code check.
- **Allocational harm (Sheng et al., 2021).** A system that works worse for some groups can become a gatekeeper. Hiring is exactly this case.
- **Extraction vs generation (Lecture 14).** Our pipeline does both: extraction (CV, posting and form fields to structured data) and generation (the letter).
- **Evaluation metrics (Lecture 17).** Overlap metrics (BLEU, ROUGE) are blind to meaning. For the letter, use rule checks plus a judge rubric, not ROUGE.
