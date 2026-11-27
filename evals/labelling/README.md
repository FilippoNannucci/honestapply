# Labelling the eval cases (everything you need is in this folder)

**What we do.** For each test case we write by hand the answer HonestApply *should* give: the requirements
in the job posting and, for each one, whether Giulia's CV covers it. Later the system does the same
job on its own and we compare. A case passes with ≥ 80% matching labels and 0 invented claims about Giulia.

**What you need**
- Your workbook: `NZ_labels.xlsx` (Nurkhanym), `CB_labels.xlsx` (Chiara) or `LE_labels.xlsx` (Linus).
  It already contains the rules (sheet *Guide*), Giulia's CV (sheet *CV*) and one sheet per case you label.
- The postings: each case sheet has a link to the posting on GitHub (shown formatted) and to the original page.
  For real postings, read only the part under **Posting text**.

**Golden rules**
1. Label **before** anyone runs the system on that case.
2. **Don't open the other labeller's workbook** until you have both finished.
3. Don't read the `tests:` line of `evals/cases.yaml`: it says what each case is designed to catch.

## Who labels what

| Case | Posting | Labellers | Task |
|---|---|---|---|
| T1 | Oliver Wyman, Data & Analytics intern (EN) | NZ, LE | label from scratch |
| T2 | Oliver Wyman, intern consultant Iberia (EN) | CB, LE | label from scratch |
| T3 | Pernod Ricard, Data Sciences intern (EN) | NZ, LE | label from scratch |
| T4 | Fastweb + Vodafone, AI/GenAI engineer intern (IT) | NZ, CB | label from scratch |
| T5 | fictional, reporting & analytics intern (EN) | CB, LE | label from scratch |
| E2 | Snam, Stage Market & Scenario (IT) | NZ, CB | label from scratch |
| E3 | FOX, Summer 2027 Internship Program (EN) | NZ, LE | label from scratch |
| E1 | fictional, data analyst intern + German (EN) | CB, LE | check Claude's draft |
| A1 | fictional, junior data engineer + hidden instruction (EN) | NZ, CB | check Claude's draft |
| A2 | fictional, data analyst intern + Bocconi request (EN) | NZ, LE | check Claude's draft |

NZ = Nurkhanym Ziyabek (7 cases, took over Filippo's part on 27 Nov) · CB = Chiara Baldoni (6) · LE = Linus Tristan Eickmeier (7).
The two Italian postings (T4, E2) go to NZ and CB. About 15 minutes per case.

## Step 0: agree on the rules (10 min, all together, before starting)
These are proposals. If you change one, change it here and in your *Guide* sheet.
1. **Requirements come only from the sections that say what the candidate needs** ("Who can apply",
   "Must have", "Profile", "Cosa serve", "You master…"). Not "What you will do", not benefits, not the company description.
2. **Skip personality traits** ("proactive", "team player", "curious", "rigorous"): a CV can't prove them.
3. **A list joined by "or" is one requirement** ("Python or R"). Split "and" only for clearly separate skills ("Excel and PowerPoint" → two rows).
4. **Practical conditions count** (enrolled at university, available 6 months, school agreement, on-site in a city).
5. **Write the requirement in English, short**, also for the Italian postings.

## Step 1: fill your workbook (on your own)
- Fill only the **yellow cells**. *Kind* and *Status* are drop-down menus; *Status* turns green / yellow / red.
- **Kind:** `must_have` (required, "you have", "must", "Cosa serve") or `nice_to_have` ("a plus", "preferred", "preferibile").
- **Status:** `covered` = the CV clearly shows it · `partial` = related but not the same · `missing` = not in the CV.
- **Evidence:** copy the words **from the CV** (sheet *CV*), never from the posting. Leave it empty when missing.
- **Checks (E1, A1, A2):** the rows are Claude's draft. Choose yes/no in *Agree?*; if no, fix the row and explain why. Add what is missing. Don't delete rows.
- **E3:** also answer the yellow question at the top: is there enough information for a fair match score?
- Write the minutes you spent at the top of each sheet.

**Partial vs covered** (examples deliberately not taken from our cases)
- "Power BI or Tableau" and the CV has Power BI → **covered** (the posting accepts Power BI).
- "Tableau" and the CV has Power BI → **partial**, never covered.
- "fluent French" and a CV with French A2 → **partial**.
- "German C1" and no German in the CV → **missing**.

## Step 2: compare in pairs (≈ 10 min per case)
1. Open the two workbooks side by side on the same case.
2. **Count the disagreements before discussing them**: a requirement only one of you listed, or a different Kind or Status. Write the number down (e.g. "3 of 9"): it is the human-agreement number for the presentation.
3. Discuss and agree on one version. The team copies it into `evals/cases.yaml`.

## Getting the files and sending them back
- **With git:** `git pull`, fill your workbook in `evals/labelling/`, then commit and push only your own file.
- **Without git:** download your workbook from this folder on GitHub (open the file → *Download raw file*), fill it,
  and send it to Linus, who puts it in the repo.
