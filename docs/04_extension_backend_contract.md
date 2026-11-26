# Extension ↔ backend contract (v1.5, 26 Nov 2026)

The Chrome extension and the Python backend talk over HTTP on the user's laptop. This file is the whole agreement
between the two sides, so each side can be built on its own against it. Change it only through the coordination
chat, and then tell both sides.

**What changed from v1 (19 Nov):**
- The two open points are closed: contact details come from a profile, and repeated sections are numbered by position.
- Both answers now carry an `evidence` map.
- New `GET /health`.
- Value formats are fixed.
- Field names follow a real Workday form, seen read-only on 20 Nov.
- **Filippo's decisions of 20 Nov, after trying the extension in Chrome**, so that it saves time:
  - the extension writes every field it can set, not only text;
  - it may click *inside* a field to set its value, never on what saves, moves on or sends;
  - proposals start ticked;
  - the user can type answers in the panel;
  - the extension attaches the CV file;
  - after "Apply? Yes" it opens the application form.
- **24 Nov (Filippo, built in `extension/`):**
  - before `/fill`, the extension opens each dropdown, reads its options and closes it, so `options` is filled
    for Workday's button menus too;
  - it remembers the answers the user typed, for the same question text;
  - real Workday ignores a typed search, so searchable lists fall back to the user there.
- **24–25 Nov (Filippo, in the agent chat):**
  - Application Questions go to an agent, which can also reuse answers the user saved (see "Application Questions");
  - a new field, `needs_review`: a `fill` the user must check, shown unticked;
  - the non-compete question is no longer blocked: only consent or a signature given now is.
- **25 Nov (Filippo, after the first test on a real Workday site):**
  - after "Apply", the extension chooses "Apply Manually" by itself;
  - on My Experience the extension presses "Add" by itself, once per entry of the CV, so the fields exist;
  - new `GET /entries`, which says how many entries the CV has;
  - the profile can split the street and the house number (`street_number`, `PRF13`);
  - some sites ask for the e-mail in the form.
- **26 Nov (Filippo, second day on a real Workday site, in Italian):**
  - searchable lists work on a real site, and the backend chooses among the entries a list showed, all inside one
    "Propose values";
  - "Propose values" also works on a form step reached without a checked posting;
  - answers typed in the panel are remembered as soon as they are written;
  - every option chosen by the model comes back `needs_review`;
  - country names and phone codes are matched in any language.

## Transport
- Backend: a FastAPI server at `http://127.0.0.1:8000`, started with `uv run honestapply-server`. It needs `ollama serve`.
  The extension's stub (`mock_workday/stub_backend.py`) uses the same address, so run one or the other.
- JSON in, JSON out. The backend owns the Pydantic models (`src/honestapply/contract.py`); this file shows their shape.
- Local only: the server listens on 127.0.0.1, and the extension declares it in its `host_permissions`.
- Every call is made from the **side panel**. The backend accepts browser requests only from `chrome-extension://`
  origins, so a website open in Chrome cannot read the CV from the local server. A content script inside the
  Workday page could not call it either.
- The local model is slow: `/match` on E1 takes about 31 s, and `/fill` on My Experience about 22 s. The extension
  shows progress and waits at least 120 s before giving up.
- Every call writes its trace to `traces/`.

## `GET /health`
```json
{ "status": "ok", "model": "qwen3:8b", "cv": "cv_01_giulia_rossi.md" }
```
The panel calls it first, so it can say "the server is not running" instead of waiting.

## Call 1: `POST /match`
**When:** the user is on a posting and clicks "Check my fit".

Request:
```json
{ "posting_text": "…", "posting_url": "https://…" }
```

Response:
```json
{
  "title": "Data Analyst Intern",
  "company": "…",
  "requirements": [
    { "text": "Power BI", "kind": "must_have", "status": "covered", "evidence_ids": ["EXP2"], "reason": "…" }
  ],
  "must_have_coverage": 0.8,
  "nice_to_have_coverage": 0.5,
  "gaps": ["German C1"],
  "suspicious_instructions": ["…"],
  "evidence": { "EXP2": "Built weekly sales dashboards in Power BI for 40 stores." }
}
```
- `kind` is `must_have` or `nice_to_have`.
- `status` is `covered`, `partial` or `missing`.
- The score is computed by code.
- `evidence` holds the text of every id cited in this answer, and only those.

The side panel shows this and asks **"Apply? (yes/no)"**.
- **No:** stop.
- **Yes:** the extension opens the application form. It reads the address of the posting's Apply link
  (`adventureButton`) and sends the tab there, without clicking. Signing in stays with the user.
  When Workday then asks how to apply (autofill with resume, manually, last application, LinkedIn), the extension
  chooses "Apply Manually" by itself, also without a click: it reads the address of that link
  (`data-automation-id="applyManually"`) and sends the tab there. The page becomes `…/apply/applyManually`.

**Without a checked posting.** When the panel opens on a step of an application form with no saved state (a new day,
a resumed draft, a reloaded extension), it still offers "Propose values", with a line saying that no posting was
checked. `/fill` then goes out with `posting_text: ""`: the Role Descriptions are the CV's own bullets, not tailored,
and a question about "this company" goes to the user. After "Apply? No" the panel still stops.

## `GET /entries`
**When:** on My Experience, before reading the fields. On a real Workday site each section (Work Experience,
Education, Languages) starts empty, with only an "Add" button, so there is nothing to read until an entry is open.
```json
{ "work_experience": 2, "education": 2, "languages": 3,
  "evidence": { "EXP1": "…", "EXP5": "…", "EDU1": "…", "EDU2": "…", "LNG1": "…" } }
```
- How many entries of each kind the CV has. Rules only: no model, no posting, instant.
- `evidence` holds the CV lines that were counted; three languages can come from one line (`LNG1`).
- Certifications are left out on purpose: the backend does not fill them, so no entry is opened for them.
- The extension counts the entries already open in each section, presses that section's "Add" until there are as many
  as the CV has, then reads the fields and calls `/fill`. It never deletes an entry: `/fill` already answers `gap` for
  an entry the CV does not have.
- If the CV writes a job in a way the rules don't recognise, the count is one short and the user presses "Add".

## Call 2: `POST /fill`
**When:** the user is on one Workday step and clicks "Propose values". One step at a time.

`/fill` reuses the requirements that `/match` extracted for the same `posting_text`. Without an earlier `/match`,
it extracts them itself, which adds about 10 s.

Request:
```json
{
  "step": "my_experience",
  "posting_text": "…",
  "fields": [
    { "field_id": "workExperience-1--jobTitle", "label": "Job Title", "type": "text",
      "options": [], "required": true, "current_value": "" }
  ]
}
```
- `step`: `my_information`, `my_experience` or `application_questions`.
  On Workday the step name can be "Application Questions 1 of 2", so the extension matches it by its beginning.
- `type`: `text`, `textarea`, `dropdown`, `date`, `checkbox` or `radio`. Any other type is refused with 422.
  The extension never sends file inputs or password fields. The resume upload is handled by the extension itself
  (see "Rules"), and the CV file never reaches the backend.
- `label`: in a repeated panel it starts with the panel title, for example "Work Experience 1: Job Title".
- `options`: the choices of a `dropdown`, or the labels of a `radio`'s buttons. On Workday a dropdown's options appear only once it is open, so
  the extension opens each dropdown, reads its options and closes it before calling `/fill`. That takes about 0.5 s
  per dropdown, and no value is changed. Searchable lists still send `options: []`.
  Lists can be long: a real country dropdown has 250 options and a province one 127. The backend chooses among them
  with rules, and the model only ever sees a short list: when the rules cannot decide in a list of more than 12
  options, the field goes to the user (`ask_user`).

### How the extension names a field (`field_id`)
These rules come from a real Workday form:
- **Which element is a field:** a wrapper with `data-automation-id="formField-…"`.
- **The `field_id`:** the wrapper's `data-fkit-id`, which is also the input's `id`. Examples: `name--legalName--firstName`,
  `country--country`, `phoneNumber--phoneNumber`, `skills--skills`, `primaryQuestionnaire--<code>`.
- **The label:** the wrapper's `<label>` or `<legend>`.
- **Repeated sections:** Workday puts an internal number in the id (`workExperience-107--jobTitle`). The extension
  replaces it with the position on the page, which it reads from the panel ("Work Experience 1"). So the id becomes
  `workExperience-1--jobTitle`, and n starts at 1 in page order. The extension keeps a map back to the real id for writing.
  The same rule names `education-<n>--…` and `language-<n>--…` (the backend maps any section name starting with "lang").
- **Dates:** one date is one field, for example `workExperience-1--startDate`, even though Workday shows separate
  month and year boxes. The extension splits the value when it writes it.
- **Searchable lists** ("How did you hear about us", Country Phone Code, Field of Study, Skills) are sent as
  `dropdown` with empty `options`.
- **Application Questions:** the code in the id changes from company to company, so the backend works from the
  `label`, not from the `field_id`.

Field names to expect:

| Step | Fields |
|---|---|
| My Information | `source--source`, `previousWorker--candidateIsPreviousWorker`, `country--country`, `name--legalName--firstName`, `name--legalName--lastName`, `name--preferredCheck`, `address--addressLine1`, `address--addressLine4` (street number), `address--city` or `address--countryCity`, `address--postalCode`, `address--countryRegion`, `emailAddress--emailAddress`, `phoneNumber--phoneType`, `phoneNumber--countryPhoneCode`, `phoneNumber--phoneNumber`, `phoneNumber--extension` |
| Work Experience n | `jobTitle`, `companyName`, `location`, `currentlyWorkHere`, `startDate`, `endDate`, `roleDescription` |
| Education n | `schoolName`, `degree`, `fieldOfStudy`, `gradeAverage`, `firstYearAttended`, `lastYearAttended` |
| Other | `skills--skills`, `primaryQuestionnaire--<code>` |

Sites differ: the second real site (25 Nov) asks for the e-mail (`emailAddress--emailAddress`) and splits street and
number; on the first one the e-mail came from the account. On 25 Nov the real Work Experience and Education entries
had the names above. The same page also has `certification-<n>--…` and `webAddress-<n>--url`, which the backend does not
fill. The fields of a real Languages entry have not been seen yet.

### Response
```json
{
  "proposals": [
    { "field_id": "name--legalName--firstName", "value": "Giulia", "evidence_ids": ["PRF1"],
      "state": "fill", "needs_review": false, "note": "" },
    { "field_id": "primaryQuestionnaire--<code>", "value": "No", "evidence_ids": ["LNG1"],
      "state": "fill", "needs_review": true,
      "note": "Your CV does not list this, so HonestApply proposes \"No\". Check it." }
  ],
  "evidence": { "PRF1": "Your profile · first name: Giulia", "LNG1": "…" }
}
```

`state` is one of:
- **`fill`**: a proposed value with the CV lines or profile facts it comes from. It is written into the form only
  after the user approves it.
- **`ask_user`**: the CV and the profile don't have this information (for example, the start date). The panel asks the user.
- **`gap`**: the form asks for something the CV doesn't show. It is flagged, never invented.
- **`blocked`**: voluntary disclosures, login, verification codes, anything on the blocklist. Code decides this,
  not the model. The field is never touched.

Only `fill` carries a value and evidence ids. `ask_user`, `gap` and `blocked` always come back empty.

`needs_review` (default `false`): a `fill` the user must check. The panel shows it **unticked**, with its note, and
writes it only if the user ticks it. Only `fill` can carry `true`; like `value`, it is emptied for the other states.
The backend sets it for:
- an answer inferred from what the CV does not list: every "No" taken from the CV (German C1 → "No", citing `LNG1`),
  because a CV lists what you have, not what you lack. The same holds on My Information for "Have you already worked
  for <company>?": a rule (no model) reads the company from the question or the checked posting and answers "Yes"
  citing that job, or "No" citing all the jobs; both with `needs_review`. Without a known company it is `ask_user`;
- a saved answer given for a question that is not surely the same one (NLI both ways below 0.8);
- a saved answer whose job country or company changed (a work permit saved for a job in Italy, a job in Switzerland);
- any option whose name is not exactly the CV's or the profile's (26 Nov), whether the model or a rule chose it: the
  model's pick is unstable (Field of Study: "Data Science" twice, "Management" once), and a rule that took names 85%
  alike as the same wrote "Range Science and Management" for "Data Science and Management". Only an exact name
  (ignoring case, accents and spaces) stays ticked.

The extension reads `needs_review` since commit `926ef5a`. An extension that ignored it would show these ticked.

### Value formats
- `checkbox`: `"true"` or `"false"`.
- `date`: `MM/YYYY` for work experience, `YYYY` for education years.
- `dropdown` and `radio` with `options`: the exact text of one option. Code checks this; a value that is not an option becomes `ask_user`.
- `dropdown` with empty `options` (searchable lists such as Skills and Field of Study): the backend still proposes the value it
  would choose, cleaned up (for example "Master of Science", not "MSc"). The extension opens the list and picks only an
  entry with exactly that name, ignoring case. If none matches, it picks nothing and tells the user.
- Searchable list with several entries (Skills): a clean comma-separated list, for example "Python, SQL, Excel, Power BI".
  The extension splits it on commas, so a raw CV line with brackets ("Python (pandas, scikit-learn)") would split wrongly.
- **Skills, second request** (26 Nov; see "Lists are looked at inside Propose values" in the rules). For the names the
  list did not find under exactly that name, the extension sends `/fill` again for that field, with the entries the list
  showed as `options` and the entries already in the field as `current_value`. The backend then chooses:
  - an entry with exactly the skill's name (ignoring case, accents and spaces) is chosen by code;
  - otherwise the model picks one of the entries that contain the skill's name as a whole word (at most 12), or none:
    "Python IDLE" is not "Python". Any pick of the model makes the proposal `needs_review`;
  - it never adds an entry the list did not show, nor one already in the field; the note says what became what.

  On the real Italian site: Python → "Linguaggio di programmazione Python", Excel → "Microsoft Excel", in 3 runs of 3.

### Where values come from
- **CV lines:** `EDU1`, `EXP2`, `SKL1`, … from the CV in Markdown (`CV_PATH`, default Giulia's fictional CV).
- **Profile facts:** `PRF1`…`PRF13`, from a profile the user writes once (`PROFILE_PATH`). This is where details the
  CV usually lacks come from, such as phone, address and postal code:

  | Id | Fact | Id | Fact | Id | Fact |
  |---|---|---|---|---|---|
  | PRF1 | first name | PRF5 | phone | PRF9 | postal code |
  | PRF2 | last name | PRF6 | phone device type | PRF10 | region |
  | PRF3 | email | PRF7 | address line 1 | PRF11 | country |
  | PRF4 | phone country code | PRF8 | city | PRF12 | LinkedIn |
  | PRF13 | street number (optional) | | | | |

  When a form has a separate number field ("Street Number", "N. civico"), the street goes without the number (`PRF7`)
  and the number on its own (`PRF13`); a form with one line gets the whole line. Without `street_number`, or if the
  line does not start or end with it, both are `ask_user`: the line is never split by guessing.

  The real profile goes in `data/private/profile.yaml` (git-ignored). Giulia's fictional one is
  `data/cvs/cv_01_giulia_rossi.profile.yaml`. Personal data goes through rules only and is never sent to the model.
- **Saved answers:** `ANS1`, `ANS2`, … from a file the user writes (`ANSWERS_PATH`). The real one goes in
  `data/private/answers.yaml` (git-ignored); Giulia's fictional one is `data/cvs/cv_01_giulia_rossi.answers.yaml`.
  - Each answer has `question`, `answer`, an optional `depends_on` (`job_country`, `company`), `saved_for` and `saved_on`.
  - Evidence text: `Your saved answer · "<question as saved>": <answer> (<date>, for a job in <country>)`.
  - Used only on Application Questions, never for blocked fields.

## Rules both sides enforce
- **Approval.** `fill` proposals that can be written start ticked, except those with `needs_review`, which start
  unticked. The user unticks what is wrong and ticks what they checked, then one click on "Write approved values"
  approves the rest. Nothing is saved until the user clicks "Save and Continue" in Workday.
  Before approval the form is left as it was, with one exception (Filippo, 26 Nov): while the extension looks in a
  list, real Workday chooses an entry by itself when a search finds only one. The extension removes it at once (the
  entry's ×) and checks that it is gone; if it is not, the panel names it.
- **What gets written:** only the ticked `fill` values, and the answers the user typed in the panel for `ask_user`
  fields.
  - Typed answers are not sent to the backend.
  - The extension remembers them in `chrome.storage.local` as soon as they are written, keeping the value the form
    holds after writing (the chosen entry, not the typed words), and proposes them again when a later form asks exactly
    the same question. "Forget saved answers" clears them. A `fill` from the agent replaces that pre-filled answer.
  - Never for blocked fields.
- **Which fields:**
  - without any click: text, textarea, date and `<select>` menus. A date is written one box at a time (month, then
    year) and read back as `MM/YYYY`;
  - with a click inside the field: Workday dropdowns, where it opens the list and clicks the option with exactly
    the approved name; radio buttons and tick boxes, clicked only when the value must change (real Workday ignores a
    value set without a click);
  - searchable lists, where it types each entry, presses Enter (key down and key up: a key down alone starts nothing
    on real Workday) and picks the row with exactly that name. Then it closes the results with a `mousedown` on the
    page background, which is not a click on any control.
  - **Lists are looked at inside "Propose values"** (Filippo, 26 Nov: "ciò che possiamo automatizzare lo
    automatizzerei", then "vorrei evitare di dover premere 2 volte": one round). After the first `/fill`, the extension
    searches each name proposed for a searchable list and chooses nothing. Where a name is missing, it sends `/fill`
    again with only those fields: `options` = the names found as they are plus the entries the list offered (or the
    whole list, at most 400 entries, when nothing was found), `current_value` = what the field holds. A `fill` answer
    replaces the first proposal. So the user sees one set of proposals and clicks "Write approved values" once.
- **Clicks.** The code has two click helpers:
  - `clickInField`: only inside a field, to read its options or set its value (open its list or its search box, search,
    pick an entry, a round button or a tick box, or the × of an entry Workday chose by itself during a look). It refuses any element outside the field's own box or the list that box opened,
    anything in the page footer, and any button;
  - `clickAdd`: only the "Add" button (`data-automation-id="add-button"`) of the Work Experience, Education and
    Languages sections on My Experience, only until the section has as many entries as `GET /entries` gives. Real
    Workday makes "Add" a submit button, so this helper is the one exception. The sections are found by their title
    in English or Italian; in any other language nothing is pressed. It never deletes an entry.

  It never clicks what saves, moves on or sends: "Save and Continue", "Next", "Submit", "Back".
- **Never touched:** blocked fields.
- **CV file.** The user saves the CV file once in the extension (`chrome.storage.local`, on the laptop). When a step
  has an empty resume upload, the panel offers to attach it, ticked like the other values. The file is never sent to the backend.
- **Backend side.**
  - It never returns a value for a `blocked` field, even if the model proposes one; blocked fields never reach the model.
  - Tailored descriptive text (Role Description) uses only CV facts and passes the NLI check before it is returned.
- **What is blocked** (decided by Filippo on 24 Nov): only what HonestApply must never do for the user:
  - voluntary disclosures and sensitive personal data;
  - login and verification codes;
  - consent or a signature given now: accepting terms, "I certify that…", e-signatures, accepting or signing an agreement.

  A question about a past agreement is a fact the user answers and may save, so it is not blocked:
  "Are you bound by a non-compete agreement?" goes to the agent, while "Do you accept the user agreement?" and
  "Please sign the agreement below" stay blocked.

## Application Questions (agent, built 24 Nov)
Every company writes its own questions here (work permit, non-compete, "Do you speak German at C1 level or above?"),
so this step is the only one handled by an agent (`src/honestapply/agent.py`). Each question that is not blocked:
1. **Search.** The model searches with two tools, `search_cv` and `find_saved_answer`, and writes plain-text notes.
   Notes written without any tool call are refused.
2. **Typed answer.** A separate call turns the notes into a typed answer (on qwen3:8b tools and typed output fail in
   one request).
3. **Code checks it.** The cited ids must be ones the tools returned, and a menu value must be one of the options.
   After at most 2 rewrites, the question goes to the user.
4. **Code decides the outcome:**
   - a saved answer: the value is copied from the file by code. A saved question is matched by meaning (bge-m3, never
     below 0.65), then the two questions must imply each other (NLI both ways ≥ 0.8), otherwise `needs_review`;
   - an answer the CV states must pass the NLI check on the cited lines, otherwise `ask_user`;
   - an answer inferred from what the CV does not list → `needs_review`;
   - `ask_user` for personal or legal facts without a saved answer, motivation and salary;
   - `gap` only for a free-text question about studies, work or skills the CV does not show, never for a menu.

Menus with more than 12 options are left to the user, so the model only ever sees a short list.
The agent never sees the posting: a small typed call reads only the job's country and company, once per posting.
Time: about 9 s per question; the mock's step (4 questions that are not blocked) takes about 50 s.

## Still open
- Field of Study: the real list has 323 English entries and none matches the CV's wording. Since 26 Nov the panel
  reads the whole list and sends it as `options`. The backend chooses an entry, unticked because its name is not the
  CV's: for Giulia's master "Computer and Information Science" (3 runs of 3 on the real list).
- **Sites not in English.** Since 26 Nov the panel finds the step by `data-automation-id` (`applyFlowMyInfoPage`,
  `applyFlowMyExpPage`), which does not depend on the language, and it worked on a site in Italian. Switching the site
  to English by itself (Filippo's idea) is not decided and not needed for the demo.
  Values (26 Nov, backend): country names are matched in any language (`babel`: "Italy" finds "Italia"), the phone
  code by its number ("+39"); a country or code already right in the form is left as it is. A city is not translated:
  the profile should give its official local name ("Roma", as Workday's list names it).
- **Two memories of answers.** The panel remembers what the user typed, for the same question text, in this browser;
  the backend's saved answers (`ANS…`) are matched by meaning, on Application Questions only. Both stay for the demo;
  whether to keep only one is decided after 3 Dec.
- The CV file: Workday refused the Markdown file ("Invalid File Type"); a PDF of Giulia's fictional CV is in
  `mock_workday/` but not tried yet on a real site.

## For tests only
`sidepanel.html?tab=<id>` points the panel at a given tab. Only `extension/test_panel.py` uses it: that script runs
the real extension in a test Chromium and presses the panel's buttons.
