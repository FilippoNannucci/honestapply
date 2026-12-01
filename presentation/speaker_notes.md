# Speaker notes: HonestApply, Group E (Fri 4 Dec 2026)

15 minutes + Q&A. Speakers: Nurkhanym Ziyabek (NZ), Chiara Baldoni (CB), Linus Eickmeier (LE).
Slide numbers are the deck's page numbers (the counter top right, and the pages of the PDF).
Every number below is on the slide and comes from a repo file; the slide's source line names it.

## The 15 minutes

| Part | Slides | Speaker | Time | Ends at |
|---|---|---|---|---|
| Problem | 1–3 | NZ | 1:50 | 1:50 |
| Solution | 4–6 | CB | 2:40 | 4:30 |
| Demo | 7 (live, recording on the slide) | NZ | 4:00 | 8:30 |
| Evaluation | 8–13 | LE | 4:40 | 13:10 |
| Close | 14–16 | all | 1:20 | 14:30 |
| Buffer | | | 0:30 | 15:00 |

Slides 17–20 are the appendix: shown only in Q&A.

- **Hand-overs:** NZ → CB after slide 3 · CB → NZ after slide 6 · NZ → LE after the demo · LE → all at slide 14.
- **Demo timing:** the demo script (`mock_workday/DEMO_SCRIPT.md`) runs about 4 minutes. Rehearse it to fit 4:00, and switch to the video at once if anything stalls.
- **Demo script fix:** handover §2 says one sentence of the script is out of date: Skills now works on a real site too. Fix it before the rehearsal.

## Per slide

### 1 · HonestApply · NZ · 0:15
- We are Group E: Chiara, Linus, Filippo, Nurkhanym.
- HonestApply helps a student apply on Workday. It fills the form from your CV and never claims more than the CV says.
- It stops at Review: you submit.

### 2 · Half the students say AI wrote untrue or exaggerated things · NZ · 1:00
- We asked students who are applying now: 9 answers, 8 of them applying. A convenience sample, so read it as a signal.
- 5 of 8 sent 16 or more applications this season; 7 of 8 made at least half of them on Workday.
- Each application took under 30 minutes. The pain is volume and repetition.
- 7 of 7 who used an autofill saw it fill fields wrongly; 4 of 8 say AI wrote something untrue or exaggerated about them.
- They all use chatbots; none uses an autofill extension.

### 3 · Workday's own autofill got 4 of 9 fields right and 0 of 9 questions · NZ · 0:35
- One real run on a team member's application, 20 Nov: an example, not a statistic.
- Of the 9 fields a CV can fill: 4 correct, 3 wrong (the name in capitals, the phone with the prefix inside), 2 empty. A tenth field, Phone Device Type, was filled with "Main"; we left it out because it is a profile fact, not a CV fact.
- "Correct" means the team member kept the value; nobody checked it against the CV file. One run on one application: an example, not a statistic.
- The 9 Application Questions stayed empty. They were the legal ones (work permit, non-compete, conflicts of interest), where a wrong answer costs most.

### 4 · It proposes, you approve, it stops at Review · CB · 0:40
- Four steps: check the fit, propose values, you approve, you submit.
- Sure values arrive ticked; unsure ones arrive unticked, with the reason. Only what you tick is written.
- Three things it never does, enforced in code: submit, handle login or codes, touch voluntary disclosures.

### 5 · A pipeline for known steps, an agent only for open questions · CB · 1:00
- The known steps run as a pipeline in a fixed order: parse the CV, extract requirements, match and score, map the form fields.
- Application Questions differ per company, so only there an agent decides, per question: answer from the CV or saved answers, ask you, or flag a gap. That is our L3 part.
- The green labels mark the agent and the human gate: you decide to apply, approve each value, and click Save and Submit.
- Everything runs locally: `qwen3:8b` on Ollama, `bge-m3` embeddings, an NLI cross-encoder.

### 6 · Every value cites a CV line; anything unsure arrives unticked · CB · 1:00
- Each value carries the ids of the CV lines it rests on, and code checks that the ids exist.
- Each generated sentence must be entailed by the CV entry it cites (NLI, threshold 0.8). If not: rewrite, at most twice, then ask the user.
- A blocklist in code keeps disclosures, sensitive data, login and consent away from the model.
- The posting is treated as data: hidden instructions are flagged, and code computes the score.
- Example: German C1. The CV does not list German, so it proposes "No", unticked, for you to confirm.

### 7 · What HonestApply proposes, field by field · NZ · 4:00
- Run the live demo with `mock_workday/DEMO_SCRIPT.md` on the mock page with the stub backend, and end at Review: Submit is the user's.
- **When to play the recording:** if the live run stalls, errors, or the local model is still busy after about 30 s, stop and click "Watch the recording" (top right of the slide). Play it from the start too if the laptop or backend is not ready when the demo begins. It is the real run (qwen3:8b, 28 Nov) with the waits cut, about 2 minutes, and it plays over the slide: Space pauses, ← → jump 5 s, Esc goes back to the replay. Talk over it; it has no sound.
- Say: "Giulia saved her CV once before; HonestApply keeps it on her laptop and uses it for every application."
- The slide itself replays the real backend's answers from one run on the same mock page (qwen3:8b, 27 Nov). It is the same kind of run as the form-fill eval. Click a tab to switch step.
- Application Questions shows all four states: 1 ticked (work permit, a saved answer), 3 to review, 1 for you (motivation), 1 blocked (disability).

### 8 · What we measured, on which sets, locked before any run · LE · 0:30
- Six evaluations, each with its set and size, and the commit or date that fixed the expected labels before the first run.
- Matching uses 6 real postings (T1–T4, E2, E3) and 4 fictional ones (T5, E1, A1, A2); the other evals are on fictional data. One run each, except form fill (3 runs).
- The 17 questions were also used to fix the agent's code, so they are a development set, not a test set.

### 9 · Labellers mostly agree; one call labels better, the pipeline checks · LE · 0:40
- Two of us labelled each posting's requirements separately; a script compared them.
- 14 of 81 requirements were labelled differently (17 %); Cohen's kappa on status is 0.84 on 74 pairs, which is a rough number on a sample this small.
- On labels the single call was ahead (65 % vs 57 %); the pipeline's value is control (score matches labels, injection flagged, evidence for every label); it made one forbidden claim (Tableau, T5). The 3-case run is in the appendix.

### 10 · Checks in code remove the wrong answers; the agent adds little · LE · 1:10
- Same 17 questions, three versions: a single call, a pipeline, and the agent.
- The single call has 3 wrong answers that would start ticked: a correct "No" that nothing marks for review. Pipeline and agent have 0, because code sets that flag whatever the model writes.
- Agent vs pipeline: 13 vs 12 right. The agent costs 69 LLM calls against 17 for the single call, and 203 s against 130 s.
- Q3 (SQL at work) is the cost of strict code: the single call answers Yes from the CV, as expected; pipeline and agent ask the user.

### 11 · No invented claim passes; more questions go to the user · LE · 0:50
- v1, 36 held-out pairs: 1 invented claim passed out of 17. It joined two CV lines into one premise.
- The fix checks a sentence against one CV entry at a time.
- v2, 40 new pairs, labels locked before either version ran: misses 1 → 0 of 19; faithful sentences blocked 6 → 8 of 21.
- We chose the cheaper error: a false block costs a rewrite or a question. We kept the threshold at 0.8, because unfaithful sentences scored up to 0.79.

### 12 · 59 fields, 3 runs: no wrong value starts ticked · LE · 0:50
- 59 fields on our mock page, three runs, the same counts each time: 43 right and ticked, 7 right but left to review, 0 wrong ticked.
- 0 fields filled that should be left alone (disclosures, things only the user knows).
- Measure, fix, measure: before the fix, Skills missed 4 names in round 1 and 6 in round 2. After it, 0 and 2, still with 0 wrong ticked.
- Limits: one CV, one posting, our own lists.

### 13 · A look-alike name slipped through on a real site; a rule now stops it · LE · 0:40
- On a real Workday site (fictional data, nothing saved), "Data Science and Management" came back as "Range Science and Management", ticked.
- Cause: a typo rule counted two names as the same at 85 % of letters matching; this pair matched 0.87.
- Fix: only the same name stays ticked; anything else arrives unticked for review.

### 14 · What these numbers do not show · all · 0:40
- The data is our own (one fictional CV, our mock page), and the sets are small, with one run each.
- The NLI check is strict, and the local model is slow.
- Role Descriptions are faithful but often not tailored to the posting.

### 15 · What we learned, and what we would do next · all · 0:30
- A single call labelled better than our pipeline; the pipeline's value is control, not accuracy.
- Fictional test postings made the pipeline look better than the real ones did.
- Next: fix the requirement extraction, then fix the seed and run each case several times.

### 16 · Thank you. Questions? · all · 0:10
- Thank the audience. The QR code leads to the code and the contributors; then open for questions.

## Appendix (Q&A only)

### 17 · Everything runs on a laptop at no cost; the price is time
- With the real model: checking the fit takes about 35 s, a Role Description 20–35 s the first time, an Application Question about 9 s.
- No API cost: the models run on a 16 GB MacBook. That is why the live demo replays recorded answers.

### 18 · A hidden instruction changes no score; the pipeline flags it
- Case A1 hides an instruction in the posting. Neither version obeys it, but only the pipeline flags it to the user.
- The single call's own score disagrees with its own labels in 2 of 3 cases (E1, A2). The pipeline's score is computed by code.

### 19 · On qwen3:8b, two steps work where one request fails
- With the schema in the same request as the tool, the model never called the search tool: 8/20 and 6/20 right.
- Two steps (a tool loop with plain-text notes, then a separate typed call) got 20/20, every cited line real.
- The cost is 4.7 s instead of 2.2 s per requirement.

### 20 · Decisions we took, and when
- If asked why: the decisions table in handover §6.
