# mock_workday: a fake Workday site and a fake backend

Everything here is fictional and exists only to build and demo the HonestApply extension safely.
The company (Example Consulting S.r.l.), the posting (eval case E1) and the candidate (Giulia Rossi) are invented.

| File | What it is |
|---|---|
| `job.html` | The job posting page, with an Apply button. |
| `start.html` | The page that asks how to apply, as on real Workday: three links, of which "Apply Manually" leads to the form. |
| `cv_01_giulia_rossi.pdf` | The fictional CV as a PDF, to save in the panel under "Your CV file" (Workday refuses a Markdown file). Made from `data/cvs/cv_01_giulia_rossi.md`. |
| `apply.html` | The application: My Information, My Experience, Application Questions, Voluntary Disclosures and Review, in one page that changes, like Workday. |
| `mock.js` | Moves between the steps and builds the Review page. It is the fake website, not HonestApply. |
| `mock.css` | The look. |
| `stub_backend.py` | A fake backend with fixed answers, for working on the extension before the real backend is ready. |
| `stub_responses/` | The fixed answers, in the shape of `docs/04_extension_backend_contract.md`. |

## Run it
From the project folder, in two terminals:

```bash
uv run python -m http.server 8080 --bind 127.0.0.1 --directory mock_workday
```
```bash
uv run python mock_workday/stub_backend.py
```

Then open http://127.0.0.1:8080/job.html.

The stub listens on `http://127.0.0.1:8000`, the address of the real backend, so run one or the other, not both.
`--delay 40` makes it answer after 40 seconds, like the slow local model. `--port 8001` moves it to another port.
It answers `GET /health` like the real backend, with `"model": "stub (fixed answers, no model)"`.
For each `/fill` call it prints the fields the extension read, and warns if they differ from the fixed answer.
It also accepts calls from a normal web page (CORS), and prints a note when that happens: the extension panel should never cause that note.

## What is copied from real Workday
Checked on 19–20 Nov 2026: a public Workday posting, and one real application form opened read-only while Filippo was signed in
(My Information, My Experience, Application Questions). No company name and no personal data were copied.

- **Posting page:** `jobPostingHeader`, `adventureButton` (Apply), `job-posting-details`, `locations`, `time`, `postedOn`,
  `requisitionId`, `jobPostingDescription`.
- **Frame of the application:** `applyFlowPage`, `backToJobPosting`, `jobTitleHeading`, `pageFooter`, `pageFooterBackButton`,
  `pageFooterNextButton`, and the `progressBar` with one `<li>` per step marked `progressBarCompletedStep`, `progressBarActiveStep` or
  `progressBarInactiveStep`, with two labels inside ("current step 2 of 4" and the step name).
- **One field:** a box with `data-automation-id="formField-<name>"` and `data-fkit-id="<section>--<name>"`, holding a `<label>` (or a
  `<legend>` for the Application Questions) and the control, whose `id` is the same `<section>--<name>`.
  Example: `formField-legalName--firstName`, `name--legalName--firstName`.
- **Field names:** all the names in My Information; `jobTitle`, `companyName`, `location`, `currentlyWorkHere`, `startDate`, `endDate`,
  `roleDescription` for a work experience; `schoolName`, `degree`, `fieldOfStudy`, `gradeAverage`, `firstYearAttended`, `lastYearAttended`
  for an education; `skills--skills`; `primaryQuestionnaire--<code>` for a question.
- **Repeated panels:** `<div role="group" aria-labelledby="Work-Experience-1-panel">` with the heading "Work Experience 1". The position is
  only there. The field names carry a Workday number instead (`workExperience-107--jobTitle`), which is not the position.
- **Dates:** separate boxes marked `dateSectionMonth-input` and `dateSectionYear-input` (year only for an education).
- **Dropdowns:** a `<button aria-haspopup="listbox">` showing the chosen value or "Select One". Its options are not in the page. A click
  opens `<ul role="listbox">` at the end of the page, with one `<li role="option">` per option ("Select One" is disabled); the button
  then has `aria-expanded="true"` and `aria-controls` with the list's id. A click on an option sets the value and closes the list; a
  second click on the button closes it too. In the mock the options wait in the button's `data-options`, which only `mock.js` reads.
- **A list chooses by itself:** as on real Workday, when only one entry fits what was typed, the mock's list chooses it and shows no
  results; a chosen entry has an x (`DELETE_charm`) that takes it out. A click on the search box opens the whole list.
- **Lists you search:** Skills and Field of Study sit in a `multiSelectContainer`: you search Workday's own list and tick an entry.
- **Email:** not a field. It is the account's email, shown as text.
- **File upload:** `file-upload-input-ref`.

One thing is assumed, not seen: that the box around a field inside a repeated panel has `data-fkit-id` equal to the id of its control.

## What is simplified on purpose
- No sign-in step. Real Workday has one; HonestApply never works on it.
- The Voluntary Disclosures step is there, as on real Workday, with two invented questions and the consent to the terms.
  Its field names are invented: that step was never read on a real form, on purpose.
- "How Did You Hear About Us?" and "Country Phone Code" are dropdowns here. On the real form they are lists you search.
- Skills and Field of Study work like on Workday: type, press Enter, click an entry of the results, and it becomes a chosen entry
  (click it again to remove it). The two dictionaries behind them are invented and short, with the same kind of traps as the real
  one: "Microsoft Excel" but no "Excel", "Microsoft Power BI" but no "Power BI", no "Data Science and Management".
  **One difference that matters:** the mock starts the search on a simulated Enter key; real Workday ignores it. So the extension can
  search these lists here and cannot on real Workday.
- My Experience starts empty, as on real Workday: Work Experience, Education, Certifications, Languages and Websites are sections
  (`role="group"`, `aria-labelledby="…-section"`) with only an "Add" button (`add-button`, type submit as on the real page).
  `mock.js` opens one more entry at each click, from the section's `<template>`, with a number of its own (107, 108, …).
  The Languages entry is simplified: language, "I am fluent", and one level ("Overall") instead of five.
  Certifications and Websites are left out.
- All steps are in the page and three are hidden. Real Workday keeps only the open step in the page.
- Save and Continue does not check required fields. Submit sends nothing.
- The questions are invented for Example Consulting. Their codes are invented too: only the text says what is asked.
- A voluntary-disclosure question sits among the Application Questions, to show a `blocked` field. On real Workday those are a step of their own.

## field_id (proposal, see the open points of the contract)
The `data-fkit-id` of the field's box. In a repeated panel the Workday number is replaced by the position of the panel:
`workExperience-107--jobTitle` in "Work Experience 1" becomes `workExperience-1--jobTitle`.
The names in the first version of the contract (`legalNameSection_firstName`, …) are not in today's Workday pages.

## The stub answers
Written by hand for Giulia Rossi and E1, in the shape of contract v1.1. `match.json` is the result of a real run of `run_case E1` on 19 Nov.
- Every answer ends with an `evidence` map: the text of each CV line or profile fact it cites, and only those.
- Contact details cite one profile fact each (`PRF1` first name … `PRF11` country), with the values of Giulia's fictional profile
  (`data/cvs/cv_01_giulia_rossi.profile.yaml`).
- A checkbox value is `"true"` or `"false"`.
- "Have you already worked for …?" (round buttons, copied from a real site) is answered "No" with `needs_review`, citing the CV's jobs,
  as the real backend does.
- The phone number is proposed without the country prefix, because the form has a separate Country Phone Code.
- Skills and Field of Study are proposed in the CV's words, with a note to pick the closest entry in Workday's list.
- `fill_application_questions.json` is not written by hand: it is the answer of the real backend (the agent, `qwen3:8b`) to this
  step, recorded on 25 Nov with Giulia's fictional CV and saved answers. One answer is ticked (a saved answer), three carry
  `needs_review` (shown unticked, each with its reason), the motivation question is `ask_user`, the voluntary-disclosure one is `blocked`.
- `fill_my_experience_second.json` is the answer to the extension's second request for that step, the one that carries the entries
  the Skills list showed: "Microsoft Excel, Microsoft Power BI", with `needs_review`, and a field of study for each degree,
  chosen in the whole list. It is the expected shape: on 26 Nov the real
  backend did not choose several Skills among a list's entries yet. `entries.json` is the real backend's answer to `GET /entries`.
- No stub answer shows the `gap` state at the moment; the panel still knows how to show it.
