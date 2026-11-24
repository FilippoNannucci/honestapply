# Fields you still touch by hand: numbers from `test_panel.py`

What the extension did on the mock application (Giulia Rossi, posting E1), measured by pressing the real panel's buttons in a test
browser. No answer was typed for the user, so the table shows what HonestApply does on its own.

## With the stub backend (24 Nov 2026)

| Step | Fields | Filled by HonestApply | Answered by the user in the panel | Left to the user in the form | Blocked |
|---|---|---|---|---|---|
| My Information | 13 | 10 | 2 | 1 | 0 |
| My Experience | 22 | 19 | 1 | 2 | 0 |
| Application Questions | 6 | 0 | 5 | 0 | 1 |
| **Total** | **41** | **29** | **8** | **3** | **1** |

How to read the columns:
- **Fields:** every field of the step, plus the resume upload in My Experience.
- **Filled by HonestApply:** a proposal with its source, written or chosen after one click on "Write approved values".
- **Answered by the user in the panel:** fields the backend leaves to the user ("you decide"); the panel gives a box to type the
  answer in, and remembers it for the next application with the same question.
- **Left to the user in the form:** HonestApply could not finish them. Here: the "I have a preferred name" tick box; Field of Study,
  where Workday's list has no entry with the CV's wording; Skills, where 2 of the 4 proposed entries were found (Python, SQL) and
  2 were not (Excel, Power BI).
- **Blocked:** never touched (a voluntary-disclosure question placed among the Application Questions).

The Voluntary Disclosures step is not in the table: HonestApply refuses the whole step and reads nothing there.

## With the real backend
Not measured with this version yet. In the run of 24 Nov the real backend left Skills and Field of Study to the user, did not
recognise Phone Device Type, and proposed the phone number for Phone Extension, so its numbers would be lower and one of them wrong.
To be measured again when those are fixed.

## Limits of these numbers
One fictional CV, one posting, one mock form whose dropdowns and lists are kinder than real Workday's: on real Workday the lists you
search (Skills, Field of Study) cannot be driven by the extension. An example, not a statistic.
