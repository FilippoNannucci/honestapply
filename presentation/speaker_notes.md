# Speaker notes: HonestApply, Group E (Fri 4 Dec 2026)

15 minutes + Q&A. Speakers: Nurkhanym Ziyabek (NZ), Chiara Baldoni (CB), Linus Eickmeier (LE).
Slide numbers are the deck's page numbers (the counter top right, and the pages of the PDF).
Draft, 27 Nov: the bullets are finished in step 5, once the slides hold their numbers.

## The 15 minutes

| Part | Slides | Speaker | Time | Ends at |
|---|---|---|---|---|
| Problem | 1–3 | NZ | 1:50 | 1:50 |
| Solution | 4–6 | CB | 2:40 | 4:30 |
| Demo | 7 (live, backup video ready) | NZ | 4:00 | 8:30 |
| Evaluation | 8–13 | LE | 4:40 | 13:10 |
| Close | 14–16 | all | 1:20 | 14:30 |
| Buffer | | | 0:30 | 15:00 |

Slides 17–20 are the appendix: shown only in Q&A.

Hand-overs: NZ → CB after slide 3 · CB → NZ after slide 6 · NZ → LE after the demo · LE → all at slide 14.
The demo script (`mock_workday/DEMO_SCRIPT.md`) runs about 4 minutes; rehearse it to fit 4:00, and switch to the
video at once if anything stalls.

## Per slide

### 1 · Title · NZ · 0:15
- Group E, the four of us; HonestApply in one line: it fills Workday applications from your CV and never claims more than the CV says.

### 2 · Survey · NZ · 1:00
- Who we asked: 9 students, 8 of them applying; a convenience sample, so read it as a signal.
- Volume: most apply to many jobs, most of them on Workday; one application takes under 30 minutes, so the pain is repetition.
- Autofill filled fields wrongly for everyone who used it.
- 4 of 8 say AI already wrote something untrue or exaggerated about them.

### 3 · Workday autofill · NZ · 0:35
- One real run on a real application, 20 Nov: an example, not a statistic.
- 4 of 10 fields right; names in capitals, phone with the prefix inside.
- 0 of 9 Application Questions filled: those are the legal ones, where a wrong answer costs most.

### 4 · What it does · CB · 0:40
- Four steps: check fit, propose values, you approve, you submit.
- The last two belong to the user, by code.
- Never submits, never handles login or codes, never touches voluntary disclosures.

### 5 · Architecture · CB · 1:00
- Pipeline for the known steps: parse the CV, extract requirements, match and score, map the form.
- Agent (L3) only for Application Questions: they differ per company, so per question it chooses to answer, ask the user or flag a gap.
- Human gates: apply or not, approval, Save and Continue, Submit.
- Everything local: `qwen3:8b` on Ollama, `bge-m3`, an NLI model.

### 6 · Honesty mechanisms · CB · 1:00
- Each value cites CV ids; code checks they exist.
- NLI check: a generated sentence must be entailed by the entry it cites (≥ 0.8), else rewrite, then ask.
- Blocklist in code; `needs_review` for what the CV implies but does not state; posting text is data.
- Walk through the German example.

### 7 · Demo · NZ · 4:00
- Follow `mock_workday/DEMO_SCRIPT.md` on the mock page with the stub backend.
- Say that the Application Questions answers were recorded from the real backend.
- Stop at Review: Submit is the user's.
- If live fails: the backup video. The slide also replays the answers field by field: click a tab to switch step.
- Say what the slide shows: Application Questions were recorded from the real backend; the other two tabs are the stub's hand-written answers.

### 8 · Evaluation overview · LE · 0:30
- What we measured, on which set, how big, and that labels were locked before any run.
- The 17 questions are a development set.

### 9 · Labels and matching · LE · 0:40
- Two labellers on the same cases: agreement and kappa (TBD until all labels are in).
- Baseline vs pipeline on the 10 cases (TBD).

### 10 · Why L3 · LE · 1:10
- Single call 3 wrong ticked answers, pipeline and agent 0: `decide()` sets the review flag in code.
- Agent vs pipeline: 13 vs 12 right; it costs about 4× the LLM calls of the single call.
- Q3 shows the cost of strict code: the pipeline asks the user where the single call was right.

### 11 · NLI check · LE · 0:50
- v1: one miss in 17 unfaithful sentences; the fix checks one CV entry at a time.
- v2, 40 new pairs: misses 0/19, false blocks up from 6 to 8 of 21. We chose the cheaper error.

### 12 · Form fill · LE · 0:50
- 59 fields, 3 runs, same counts each run: 0 wrong values ticked.
- Measure → fix → measure: Skills names missing before the fix, complete after, still 0 wrong ticked.

### 13 · Real Workday · LE · 0:40
- On a real site the degree came back as "Range Science and Management".
- Cause: names taken as equal from 85 % letter match; this pair 0.87.
- Fix: exact name only, otherwise to review.

### 14 · Limits · all · 0:40
- Our own data, small sets, one run each; strict NLI; slow local model.

### 15 · Lessons and next steps · all · 0:30
- TBD (the team writes it).

### 16 · Team · all · 0:10
- Who built what (TBD).

## Appendix (Q&A only)
- 17 · A1 Cost and latency
- 18 · A2 Prompt injection (case A1)
- 19 · A3 Two-step agent on `qwen3:8b`
- 20 · A4 Key decisions
