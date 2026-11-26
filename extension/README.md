# extension: the HonestApply side panel for Chrome

A Chrome extension with no libraries and no build step: Chrome loads these files as they are.

**Status (21 Nov 2026).** On the mock site with the stub backend the panel does the whole path: it reads the posting, calls
`POST /match`, asks "Apply?", opens the application form, then on each step reads the fields, calls `POST /fill`, shows the proposals
and, with one click, fills what is left ticked:
- text and dates are written; a tick box is clicked when it has to change (real Workday accepts only a click on it);
- dropdowns are opened and the option with the same name is clicked;
- in lists you search (Skills, Field of Study) each entry is searched and the one with the same name is clicked;
- the CV file saved in the panel is attached.

For a field it cannot propose ("you decide") the user types the answer in the panel. After filling, the panel lists what is still empty.
On the mock (numbers in `TEST_REPORT.md`): 43 of 57 fields filled after one click per step, 4 more proposed for the user to check.

On a real Workday form (one step tried, 21 Nov): reading the fields, writing text and choosing in a dropdown work. Searching a list
does not: see "Known limits".

## Try it
1. Start the mock site and the stub backend (see `mock_workday/README.md`).
2. In Chrome open `chrome://extensions`, turn on **Developer mode** (top right), click **Load unpacked** and choose this `extension` folder.
3. Open http://127.0.0.1:8080/job.html and click the HonestApply icon (the puzzle piece in the toolbar lists it; pin it).
4. In the panel click **Check my fit**, wait for the answer, then answer **Apply?** with Yes. The application form opens.
5. On each step click **Propose values**, untick any value you do not want, type your answers where the panel asks
   (for example `linkedin` under "How Did You Hear About Us?"), click **Write approved values**, then click the page's
   **Save and Continue** yourself.

After changing a file, click the reload arrow of HonestApply in `chrome://extensions`, then close and reopen the panel.

## The files
| File | Where it runs | What it does |
|---|---|---|
| `manifest.json` | read by Chrome | Says what the extension is and what it is allowed to do. |
| `background.js` | in the background | One line: a click on the icon opens the side panel. |
| `sidepanel.html`, `sidepanel.css` | in the panel | The layout and look of the panel. |
| `sidepanel.js` | in the panel | The buttons, the calls to the backend, and showing the answers. |
| `page.js` | inside the web page | Eight functions: `readPosting`, `readApplyLink`, `readManualLink`, `readFields`, `addEntries`, `writeValues`, `attachFile`, `pickInFields`. |

The panel and the web page are two separate worlds. `sidepanel.js` cannot see the page. It asks Chrome to copy one function of
`page.js` into the page, run it there and bring back what it returns (`chrome.scripting.executeScript`).

## manifest.json, key by key
- `manifest_version: 3`: the current format for Chrome extensions.
- `permissions`: `sidePanel` to show a side panel, `scripting` to run a `page.js` function inside a page, `storage` to keep the
  user's CV file and saved answers in this browser.
- `host_permissions`: the only addresses the extension may touch. `127.0.0.1:8000` is the local backend; `127.0.0.1:8080` and
  `localhost:8080` are the mock site; `*.myworkdayjobs.com` is real Workday. On any other site the extension can do nothing.
- `background`: the file Chrome keeps for events, here the click on the icon.
- `side_panel`: the page shown in the panel.
- `action`: the icon in the toolbar and its tooltip.

## When the panel opens
`checkBackend` calls `GET /health` and writes under the title whether the backend is running, which model it uses and which CV it
has loaded. So the user sees whose CV the proposals will come from before anything else happens.

## What sidepanel.js does when you click "Check my fit"
1. `runInPage(readPosting)`: runs `readPosting` in the open tab. It returns the text inside `jobPostingHeader` and
   `jobPostingDescription`, or an empty text if the page is not a posting.
2. `callBackend("/match", …)`: sends `{ posting_text, posting_url }` to the backend and waits up to 120 seconds, showing the seconds.
3. `showMatch(match)`: writes the title, the two scores, each requirement with its reason, the gaps, and any text in the posting
   that looked like instructions for an AI. Under each requirement `addEvidence` writes the CV lines it rests on, id and text
   ("EXP2: Built weekly sales dashboards in Power BI for 40 stores."). The text comes from the `evidence` map of the answer.
4. The gate: **Apply? Yes / No**. `decide` records the answer. With No, HonestApply stops.
   With Yes, `readApplyLink` reads the address the posting's Apply button leads to, and `chrome.tabs.update` sends the tab there.
   Workday then asks how to apply (with the resume, manually, with the last application): each choice is a link. `readManualLink`
   reads the address of "Apply Manually" (`applyManually`, the same name in every language) and the tab goes there too.
   Nothing is clicked. If the form opens at once, or no such link shows up within 10 seconds, the panel leaves the page as it is.
   Signing in, where a site asks for it, stays with the user: HonestApply never handles a login.

## What happens when you click "Propose values"
1. `runInPage(readFields)`: in the page, `readFields` finds the open step from the step's container (`applyFlowMyInfoPage`,
   `applyFlowMyExpPage`: the same name in every language; the English name in the progress bar is only a fallback), then every visible box marked
   `formField-…`. For each it returns the name (`field_id`), the question, the kind of field, whether it is required and what is in
   it now. It also says how each field can be filled:
   - `targets`: fields that are **written** (text, dates);
   - `picks`: fields where a value is **chosen** by clicking inside the field (dropdowns, lists you search).
2. For each dropdown, `pickInFields` is asked to open it, read its options and close it again, without choosing anything. The
   options go into the field's `options`, so the backend can propose a value that really is one of them. This takes about half a
   second per dropdown.
3. `callBackend("/fill", …)`: sends `{ step, posting_text, fields }`.
4. `showProposals`: one line per proposal, by `state`:

| state | What the panel shows | What "Write approved values" does |
|---|---|---|
| `fill` | the value, the CV line or profile fact it comes from (id and text), a ticked box | fills it, unless unticked |
| `fill` with `needs_review: true` | the same, plus the mark "check this" and the note that says why; the box is **not** ticked | fills it only if the user ticks it |
| `ask_user` | "you decide", the note, a box to type the answer in | fills what the user typed, if anything |
| `gap` | "not in your CV" and the note | nothing |
| `blocked` | "not touched" and the note | nothing |

A list you search (Skills, Field of Study) cannot show its options, so its `options` stay empty.

## What happens when you click "Write approved values"
`writeApproved` collects the proposals still ticked and the answers typed in the panel, then:
1. `writeValues` (in the page) sets the values that are written, and tells the page they changed:
   - text: the value;
   - date: `06/2024` goes into the month box and the year box, `2025` into a year box;
   - tick box: not written. `pickInFields` clicks it when `"true"` / `"false"` is not what it shows already.
2. `attachFile` attaches the CV file, if the step asks for one.
3. `pickInFields` chooses the values of dropdowns and lists (next section).
4. The panel says how many values were written, how many were chosen, and which ones had no option with the same name, with what
   the field showed instead ("not among its 7 options", "the list showed: Excel Macros, Microsoft Excel", "the list showed nothing").
   `showWhatIsLeft` then reads the step again and lists the fields still empty (`*` marks the required ones; blocked fields are not
   listed). The user fills those, checks the rest and clicks Save and Continue.

**Where is the approval?** The values appear in the panel with their source before anything touches the form. One click on
"Write approved values" approves the ticked ones. Nothing is saved until the user clicks Save and Continue, and nothing is sent until
the user clicks Submit: HonestApply clicks neither.

## Dropdowns and lists you search: `pickInFields`
On Workday these fields cannot be written: a value is chosen by clicking.
- **A dropdown** is a button. `pickInFields` clicks it, the list of options appears at the end of the page and the button points to it
  (`aria-controls`). It clicks the option with the proposed name. If there is none, it clicks the button again to close the list and
  leaves the field as it was.
- **A list you search** (Skills, Field of Study) has Workday's own dictionary behind it. For each proposed entry
  ("Python, SQL, Excel, Power BI" is four entries) it types the name in the search box, sends Enter, waits up to 3 seconds for the
  results and clicks the entry with that name. An entry that is already chosen is left alone.

**The name must be exactly the same** (capital letters do not matter). "Excel" is not "Microsoft Excel", "Mobile" is not
"Pers Mobile": nothing is chosen, the panel says so, and the user chooses. There is one exception: an answer the **user** typed in the
panel may be a part of the name, if only one option contains it (`linkedin` for "Job Board - Linkedin", `yes` for "Yes").

## Opening the entries of the CV: `addEntries`
On a real Workday site My Experience starts empty: Work Experience, Education and Languages show only an "Add" button, so there is
no field to fill until an entry is open. When "Propose values" is clicked on that step:
1. `openEntries` (panel) asks the backend `GET /entries`: how many jobs, degrees and languages the CV has. Rules only, no model.
2. `addEntries` (page) finds the three sections by their title, in English or in Italian ("Work Experience" / "Esperienza
   lavorativa", "Education" / "Istruzione", "Languages" / "Lingue"), counts the entries already open in each, and presses that
   section's "Add" until there are as many as the CV has. After each press it checks that the new entry is of the right kind
   (its fields start with `workExperience-`, `education-`, `language-`); if not, it stops.
3. The panel says what was pressed ("2 in Work Experience, 2 in Education, 3 in Languages"), reads the fields again and calls `/fill`.

It never deletes an entry, never presses "Add" in another section (Certifications, Websites) and never more than the CV has.
On a site in another language the sections are not recognised: nothing is pressed and the panel asks the user to press Add.

## When a list names things differently: `lookInLists`
Workday's lists have their own names: "Microsoft Excel", not "Excel". A value is chosen only when the list has an entry with
exactly its name. So the panel finds out what the list calls things **before** it shows the proposals, in the same
"Propose values":
1. after the first `POST /fill`, `lookInLists` takes the proposals for lists you search (Skills, Field of Study);
2. `pickInFields` runs with `look: true`: for each proposed name it searches the list and reads what comes back, and chooses
   nothing. A name the list has as it is needs nothing more. For the others it keeps the entries the list offers (up to 15 each);
3. when the list has nothing at all for a name (a field of study in the CV's words), `readWholeList` opens the list with a click
   on its search box and reads all of it by scrolling, if it has at most 400 entries (on a real site the fields of study were
   323, read in about 6 seconds; Skills and cities are far longer and are not read). Two degrees share one list: it is read once;
4. a second `POST /fill` goes out with only those fields and those entries as `options`; a `fill` answer takes the place of the
   first proposal. The backend marks what it chose with `needs_review`, so it is shown unticked with its reason.

The user then sees one set of proposals, ticks what is right and clicks "Write approved values" once.

**What looking costs, said openly.** On real Workday, when only one entry fits the text of a search, the list chooses it by
itself. During a look this would put an entry in the form before the user approved it, so `pickInFields` takes it out again at
once (a click on the entry's x) and checks that it is gone; if it is not, the panel says which entry stayed. The form is the
same before and after "Propose values", but for a moment an entry can appear in it. It also makes "Propose values" slower on
My Experience. An entry whose name has a comma cannot be chosen this way.

Tried on a real site on 26 Nov: one "Propose values", one "Write approved values", and My Experience was complete but for one
field the CV says nothing about. No entry was left behind by the look.

## The two places where HonestApply clicks
There are two, each with its own guard: `clickInField` (inside one field, below) and `clickAdd` (a section's "Add" button, above).
On real Workday "Add" is a button of type submit, like "Save and Continue"; `clickAdd` accepts only a button marked `add-button`
inside one of the three sections, and refuses anything in the page's footer.

Since 26 Nov it also clicks one of a field's own round buttons: a Yes / No question such as "Have you already worked for this
company?" is read as a field of type `radio`, with the buttons' labels as its options, and is set by clicking the button whose
label has exactly the approved name.

One thing is not a click but is said here for honesty: after a search in a list, `closeResults` presses the mouse down
(a `mousedown` event, no click) on the page's empty background, because that is how real Workday closes the list of results.
It is on no button and no field. Without it the list stays open and the next search reads the old rows.

`clickInField`, inside `pickInFields` in `page.js`, holds the only `.click(` of the extension (search the folder to check).
It clicks an element only if it is one of these, and visible:
- the field's own dropdown button (to open or close its list);
- an option of the list that this button opened;
- a row of the results of the field's own search list.

It refuses anything inside the bar with Back / Save and Continue / Submit (`pageFooter`) and any button that sends a form.
So HonestApply can choose a value inside a field, and cannot save, move on or send.

The same helper is used to read a dropdown's options before asking the backend: open, read, close. That changes no value. It is
done for every dropdown of the step, also for one the backend will then mark as blocked: its options are read, its value is never set.

## Saved answers
Some Application Questions are left to the user by the backend ("you decide"). They come back from one application to the
next, so the panel can remember them. This is the panel's own memory. The backend's agent has a second one, a file of saved
answers that it matches by meaning and cites as `ANS1`, `ANS2`, …: those arrive as normal proposals, ticked or to check.
- **By itself:** when the user typed an answer in one of the panel's boxes, "Write approved values" ends by calling `saveAnswers`,
  so the answer is remembered without another click. What is kept is what the form holds after writing: "linkedin" typed in the
  panel is remembered as the entry that was chosen ("Job Board - Linkedin"). An answer that found no entry is not kept.
- **Save my answers on this page** (`saveAnswers`), for answers given in the form by hand: reads the step again and keeps, for each field that was left to the user
  ("you decide"), the question and the answer that is in the form now, with today's date. It does not matter whether the answer was
  typed in the panel or given in the form. They are kept in `chrome.storage.local`, in this browser.
- Next time, when a "you decide" question has **the same text** (capital letters and spaces aside, see `questionKey`), its answer
  box arrives filled with the saved answer and says from which date. The user can change it. "Write approved values" then fills it
  like any typed answer.
- **Forget saved answers** deletes them all.

It never saves a blocked field, a tick box, a file or a password, and nothing goes to the backend. It has no model: two questions that
ask the same thing in different words are two questions. An answer can depend on the job ("a work permit in the country where this
position is based"): this is why the saved answer is shown, with its date, before anything is written.

## The CV file
Under "Your CV file" the user chooses a file once. `saveCv` keeps its name and content in `chrome.storage.local`, which lives in this
browser on this computer. Only a PDF or a DOCX is kept (`isPdfOrDocx`): a real Workday site answered "Invalid File Type" to a Markdown file. When a step has a resume upload that is still empty, the panel adds a line "Resume/CV file", ticked.
"Write approved values" then runs `attachFile` in the page: it rebuilds the file from the saved content and hands it to the upload box,
the same way the browser does when the user chooses a file. The file goes from the panel to the form only: never to the backend.

**Where is the approval?** The values appear in the panel with their source before anything touches the form. One click on
"Write approved values" approves the ticked ones. Nothing is saved until the user clicks Save and Continue, and nothing is sent until
the user clicks Submit: HonestApply clicks neither.

## How a field gets its name
The box's `data-fkit-id`, for example `name--legalName--firstName`. In a panel that repeats, Workday's number is replaced by the position
of the panel: `workExperience-107--jobTitle` inside "Work Experience 1" becomes `workExperience-1--jobTitle`. The question then gets the
panel's title in front: "Work Experience 1: Job Title".

## Trying it without clicking
`test_panel.py` loads the extension in a test browser and presses the panel's buttons itself: Check my fit, Yes, then Propose values
and Write approved values on each step. It prints what the panel answered. To let it aim the panel at the right tab, `sidepanel.js`
has one line for tests: opened as a normal tab with `?tab=<number>` in its address, the panel works on that tab instead of the
one in front. In the real side panel there is no `?tab=`, so nothing changes. How to run it is written at the top of the file.

## Closing and reopening the panel
After `/match`, and again after the answer to "Apply?", `saveState` keeps the posting, the match and the decision in
`chrome.storage.session`, which lasts until the browser is closed. When the panel opens, `restoreState` shows them again, so a panel
closed by mistake loses nothing. The proposals of a step are not kept: click "Propose values" again.

## Arriving on the form without a checked posting
A user can open the panel when the tab is already on the application form: a draft taken up again, a new day, the extension
reloaded. Nothing is remembered then, and "Check my fit" cannot work on a form. So `openOnForm` asks the page which step is open
(`readFields`): if it is a step of an application form, part 2 opens anyway, with a yellow line saying that no posting was checked
and that the job descriptions will not be adapted to the job. `/fill` is then called with an empty `posting_text`. It runs when the
panel opens with nothing to restore, and when "Check my fit" is clicked on a form. The "Apply?" question still comes first for a
user who starts from the posting; a user already on the form has made that choice.

## While the backend works
`callBackend` gets the button that was pressed. Every second it writes "Working… 12 s" on that button, and the line at the bottom
says that the local model can take about a minute. When the answer is here the button gets its name back. The button is disabled
during the wait on purpose: a second press would ask the model the same thing again.

## Voluntary Disclosures
`readFields` reads fields only on the three steps HonestApply works on. On any other step it returns no field at all. When the step
is Voluntary Disclosures the panel says so in a grey line ("HonestApply does not work on this step…") and shows no button to write.

## Rules kept in the code
- The extension clicks in two places only: inside a field to set its value, and on the "Add" button of Work Experience, Education
  and Languages to open the entries of the CV (see above). It never clicks Save and Continue, Submit or Back, and it never
  deletes an entry.
- Only a `fill` proposal gets a tick box. For `ask_user` the only thing that can be filled is what the user typed.
  `gap` and `blocked` get neither, so nothing can reach them. A tick box of the form is never answered from the panel.
- A proposal is chosen in a dropdown or a list only if an option has exactly its name. It never picks "the closest one".
- `writeValues` checks again: only a visible field of the open step, never a file, a password, a dropdown or a searchable list.
- `readFields` skips file and password fields: they are never read, so they are never sent to the backend. For the resume upload it
  only reports whether a file is there. Outside My Information, My Experience and Application Questions it reads no field at all.
- The one time the extension moves the page is after Yes to "Apply?": it opens the posting's Apply address. It never saves or sends.
- Part 2 opens only after Yes to "Apply?". A new "Check my fit" closes it again.
- Text from the posting and from the backend is put on screen with `textContent`, never as HTML, so it can never run as code.
- The backend address is one constant at the top of `sidepanel.js`. The stub and the real backend use the same address.

## Known limits
- **Real Workday, what was tried** (21 Nov, My Information, with the same functions run in the page, not through the panel):
  `readFields` read the 13 fields correctly; a text value was registered by Workday; a dropdown was opened, an option that does not
  exist was refused and the list closed, an option that exists was chosen. The form was put back as it was.
- **Lists you search on real Workday** (26 Nov, one real site in Italian, the My Information step, fictional data, nothing saved):
  they work. Three things were needed: Enter sent as key down and key up (Workday starts the search on key up); the results closed
  with a mouse-down on the page background; and an entry that Workday chooses by itself, when only one fits, counted as chosen.
  On that step the panel filled 15 of 16 fields: the lists City, Country Phone Code and "How did you hear about us?", three
  dropdowns, the Yes / No question and seven text boxes. Only the optional phone extension was left.
  A name is still chosen only when it is exactly the proposed one, so Skills can still miss entries that Workday names differently.
- **My Experience on the same real site** (26 Nov, fictional data, nothing saved): the extension pressed "Add" (1 + 1 + 2, on
  top of the entries the user had opened), wrote the dates and the two degrees, chose three languages with their levels, and,
  after the second click, six Skills in the list's own wording ("Microsoft Excel", "Structured Query Language (SQL)", …).
  Field of Study: that site's list has 323 entries in English and none with the CV's wording; the panel read the whole list and
  the backend proposed "Computer and Information Science" and "Economics", both unticked, each with its reason.
  Left to the user there: the place of a job the CV gives no place for.
- **Also seen on that real site** (26 Nov, a second application started from zero): the CV attached as a PDF is accepted
  ("upload successful", where a Markdown file had given "Invalid File Type"), and a tick box is ticked by the panel's click.
- **Not tried on real Workday yet:** the Review step; a site in a language other than English or Italian; a site that asks to
  sign in before the form.
- **The real backend** (tried on 24 Nov with the same requests, sent from the shell): it accepts the field names and, now that the
  dropdown options are sent, proposes Country, Province, Country Phone Code and Degree with an exact option. Still to fix on its side:
  it proposes the phone number for "Phone Extension", it does not recognise "Phone Device Type", and it leaves Skills and Field of
  Study to the user. The panel and the real backend were then run together with `test_panel.py`: the three steps work end to end.
- **Reading the options on real Workday** has not been tried. Opening and closing a dropdown there works (tried on 21 Nov).
- If the browser is closed, the posting is forgotten: click Check my fit again. The saved CV file and the saved answers stay.

## Messages you can see
| Message | Meaning |
|---|---|
| This page is not a job posting… | The page has no `jobPostingDescription`. |
| HonestApply cannot read this page… | The site is not in `host_permissions`. |
| HonestApply does not work on this page… | The open step is not one of the three (for example Review), or the page is not a form. |
| The HonestApply backend is not running… | Nothing answers on `127.0.0.1:8000`. |
| No answer after 120 seconds… | The backend is there but the model did not finish. |
