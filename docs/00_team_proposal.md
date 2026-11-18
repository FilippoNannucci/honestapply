# Team proposal (original message to Group E, 13 Nov 2026)

> Kept verbatim as the source of truth for what the team agreed on. The canvas (`02_project_canvas.md`) builds on it.

Hi all! Here is my proposal for our project, based on Simone's guidelines from today.

**IDEA:** an honest job application agent (working name: HonestApply)
A Chrome extension: you upload your CV once, open a job posting on Workday, and the agent reads the role, tailors your CV, writes a cover letter and fills in the application form. You review everything and click Submit yourself.

**WHY**
We are all applying for internships right now, so we are the users and can test it ourselves. Workday is used by around 40% of Fortune 500 companies, and each application takes ages.

**HOW WE ARE DIFFERENT FROM OWLAPPLY (existing extension)**
1. It never invents: every line of the tailored CV and the cover letter is linked to the original CV. Missing skills are flagged as gaps, not added.
2. It researches the company before writing the cover letter, so the letter mentions real facts.
3. It checks and fixes the fields Workday auto-parses from your CV (often wrong).

**SCOPE (thin slice, 2 weeks)**
- Workday only, steps: My Information, My Experience, Application Questions
- The agent stops at the Review page: login, verification codes and Submit stay with the user
- Voluntary disclosures (gender, disability etc.) are never touched

**ARCHITECTURE (level L3 in Simone's ladder)**
Chrome extension (reads the page, fills fields) > Python backend with the agent (Agents SDK or Pydantic AI) > tools: parse CV, extract job requirements, match skills, company research, write cover letter, map form fields, faithfulness check > approval screen for the user.
The model proposes, the code decides: clicking, dates and validation are plain code.

**EVALUATION**
10 test cases on saved Workday pages: 5 typical postings, 3 edge cases (skill not in the CV, posting in Italian, vague posting), 2 attacks (hidden prompt injection in the posting, user asking to add a fake degree). Metrics: correctly filled fields, unsupported claims, time per application. Before vs after.

**PROPOSED ROLES**
1. Chrome extension + Workday form filling
2. Agent backend + tools
3. CV tailoring, cover letter, faithfulness check
4. Test cases, evaluation and canvas (I can take this one)

**NEXT STEPS (for the prototype clinic on 19 Nov)**
- One-page canvas
- Architecture sketch
- 10 test cases written before tuning the prompt
- First working slice: one tool + the agent loop on a saved Workday page, with a trace
- Our question for Simone

Presentations are at the end of November. Let me know what you think, and which role you'd like!
