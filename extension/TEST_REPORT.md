# Fields you still touch by hand: numbers from `test_panel.py`

What the extension did on the mock application (Giulia Rossi, posting E1), measured by pressing the real panel's buttons in a test
browser. No answer was typed for the user, so the table shows what HonestApply does on its own.

## With the stub backend (26 Nov 2026)

| Step | Fields | Filled by HonestApply | Proposed, for the user to check | Answered by the user in the panel | Left to the user in the form | Blocked |
|---|---|---|---|---|---|---|
| My Information | 14 | 10 | 1 | 2 | 1 | 0 |
| My Experience | 37 | 32 | 0 | 1 | 4 | 0 |
| Application Questions | 6 | 1 | 3 | 1 | 0 | 1 |
| **Total** | **57** | **43** | **4** | **4** | **5** | **1** |

The stub answers for My Information and My Experience are written by hand. Those for Application Questions are a recording of the
real backend (the agent, `qwen3:8b`, 25 Nov, 58 s for the six questions), replayed by the stub.

How to read the columns:
- **Fields:** every field of the step, plus the resume upload in My Experience.
- **Filled by HonestApply:** a proposal with its source, written or chosen after one click on "Write approved values".
- **Proposed, for the user to check:** a proposal the backend marks `needs_review`. The panel shows it unticked with the mark
  "check this" and the reason; it is written only if the user ticks it. Here: an answer saved for a question worded differently,
  an answer saved for another company, a "No" the CV does not state (German C1), and on My Information "Have you already
  worked for this company?", answered "No" because the CV lists no job there.
- **Answered by the user in the panel:** fields the backend leaves to the user ("you decide"); the panel gives a box to type the
  answer in, and remembers it for the next application with the same question.
- **Left to the user in the form:** HonestApply could not finish them. Here: the "I have a preferred name" tick box; Field of Study
  of the two degrees, where Workday's list has no entry with the CV's wording; Skills, where 2 of the 4 proposed entries were found
  (Python, SQL) and 2 were not (Excel, Power BI); and "I am fluent in this language" for English, which the backend leaves to the
  user (the CV says C1).

My Experience starts empty, as on a real site. Before proposing, HonestApply asked the backend how many entries the CV has
(`GET /entries`: 2 jobs, 2 degrees, 3 languages) and pressed "Add" seven times: 2 in Work Experience, 2 in Education, 3 in Languages.
It pressed nothing in Certifications and Websites, and a second "Propose values" added nothing more.

The table counts what one click on "Write approved values" did. After it, the panel asked the backend to choose among the entries
the Skills list had shown for "Excel" and "Power BI"; the stub answered "Microsoft Excel, Microsoft Power BI", shown unticked.
Ticked and written with a second click, Skills ended with four entries: Python, SQL, Microsoft Excel, Microsoft Power BI.
That second answer is the stub's: the real backend does not choose several Skills among a list's entries yet.
- **Blocked:** never touched (a voluntary-disclosure question placed among the Application Questions).

The Voluntary Disclosures step is not in the table: HonestApply refuses the whole step and reads nothing there.

## With the real backend
Not measured on the whole form with this version yet (only the Application Questions step above is a real answer). In the run of 24 Nov the real backend left Skills and Field of Study to the user, did not
recognise Phone Device Type, and proposed the phone number for Phone Extension, so its numbers would be lower and one of them wrong.
To be measured again when those are fixed.

## Limits of these numbers
One fictional CV, one posting, one mock form. An example, not a statistic.

## On a real Workday site (26 Nov 2026, by hand, not by `test_panel.py`)
One real site in Italian, the My Information step, the real backend, Giulia's fictional data; nothing was saved or sent.
After "Propose values" and one click on "Write approved values" the panel reported "7 value(s) written, 7 chosen in dropdowns and
lists", and the page, read back, had 15 of its 16 fields filled: seven text boxes, three dropdowns, three lists you search (City,
Country Phone Code, "How did you hear about us?", this one typed by the user in the panel), and the Yes / No question after the
user ticked it. Left empty: the optional phone extension.

My Experience on the same site, same day: the user had opened one entry in each section; the extension pressed "Add" for the rest
(sections ended with 2 jobs, 2 degrees, 3 languages; Certifications and Websites untouched). First click: "23 value(s) written,
22 chosen". Second click, after the backend chose among the entries the Skills list had shown: "0 written, 4 chosen". Read back:
6 Skills, all dates with month and year, no error message. Left to the user: Field of Study of both degrees, the place of the
second job (not in the CV), the CV file (none saved as PDF in the panel). Voluntary Disclosures and Review were not opened.
