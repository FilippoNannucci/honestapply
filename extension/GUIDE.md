# How to explain the extension, function by function

A study sheet for the presentation. Read it next to the code. For each function: what it does, why it is written that way,
and a question you may get.

## The idea in three sentences
An extension has two worlds that cannot touch each other: the **panel** (`sidepanel.js`) and the **web page** (`page.js`).
The panel talks to the user and to the backend. To read or change the page it asks Chrome to copy one function of `page.js` into
the page and run it there (`chrome.scripting.executeScript`), which is why every function in `page.js` is complete on its own.

## manifest.json and background.js
- `permissions`: `sidePanel` (show the panel), `scripting` (run a function in a page), `storage` (keep the CV file and saved answers).
- `host_permissions`: the only addresses it may touch: the local backend, the mock site, Workday.
- `background.js`: one line, a click on the icon opens the panel.
- *Why a side panel and not a popup?* A popup closes when you click the page; the panel stays open while you look at the form.

## page.js (runs inside the page)
| Function | What it does | Worth knowing |
|---|---|---|
| `readPosting` | Returns the title and text of the posting, or "" | It looks for `jobPostingHeader` and `jobPostingDescription`, Workday's own names. |
| `readApplyLink` | Returns the address of the Apply button | The panel opens that address. The button is not clicked. |
| `readManualLink` | Returns the address of "Apply Manually" on the page that asks how to apply | Same idea: the panel opens the link's address, no click. |
| `readFields` | Returns the open step and its fields | A field is a box marked `formField-…`; its name is the box's `data-fkit-id`. It skips files and passwords. |
| `writeValues` | Sets text and dates, one date box at a time | After setting a value it sends the page an `input` and a `change` event, as typing would. Tick boxes are not set here: Workday only accepts a click, so `pickInFields` clicks them. |
| `attachFile` | Hands the saved CV to the upload box | It rebuilds the file from its saved content with `DataTransfer`, the browser's own way to pass files. |
| `pickInFields` | Chooses in dropdowns and lists you search | It holds one of the two clicks of the extension, in `clickInField`. |
| `addEntries` | Presses "Add" on My Experience until each section has as many entries as the CV | The other click, in `clickAdd`: only a section's own `add-button`. |

**Inside `readFields`, in order:** (1) the step, from the step's container (`applyFlowMyInfoPage`…: the same in every language;
the progress bar's English name is the fallback); (2) the name, replacing Workday's number with the panel's
position (`workExperience-107--jobTitle` → `workExperience-1--jobTitle`); (3) the question and whether it has a `*`; (4) the kind of
field, by what is inside the box. It returns `targets` (fields that are written) and `picks` (fields where a value is chosen).

**Inside `pickInFields`:** `findByName` looks for an option with exactly the proposed name; `clickInField` clicks only the field's
own dropdown button, an option of the list it opened, or a row of the field's own results, and refuses the bar with Back / Save and
Continue / Submit. For a dropdown: open, click the option, or close again if there is none. For a list: type, Enter, wait, click.
With no value to choose it only opens a dropdown, reads its options and closes it: `proposeValues` uses this before calling
`/fill`, because a Workday dropdown keeps its options out of the page until it is opened.

## sidepanel.js (runs in the panel)
| Function | What it does |
|---|---|
| `checkBackend` | Calls `GET /health` and shows the model and the CV in use. |
| `runInPage` | Runs one `page.js` function in the open tab and returns its result. |
| `callBackend` | Sends JSON to the backend, shows the seconds on the pressed button, turns errors into plain sentences. Waits up to 120 s. |
| `addItem`, `addText`, `addEvidence` | Put text on screen. Always with `textContent`. |
| `showMatch` | Shows the answer of `/match`: scores, requirements, CV lines, gaps, suspicious instructions. |
| `checkFit` | The "Check my fit" button: `readPosting` → `/match` → `showMatch`. |
| `showDecision`, `decide` | The answer to "Apply?". Yes opens part 2 and the application form; No stops. |
| `saveState`, `restoreState` | Keep the posting, the match and the decision while the browser is open, so a closed panel loses nothing. |
| `loadCv`, `saveCv`, `isPdfOrDocx` | Keep the CV file in the browser, only if it is a PDF or a DOCX (Workday refuses other kinds). |
| `showProposals` | Shows the answer of `/fill`, one line per field, by state. |
| `questionKey`, `loadAnswers`, `saveAnswers`, `forgetAnswers` | The saved answers: same question text, same answer offered. |
| `showWhatIsLeft` | After filling, lists the fields still empty. |
| `openEntries` | Asks `GET /entries` and runs `addEntries` in the page; returns the sentence shown in the panel. |
| `lookInLists` | Before the proposals are shown: looks in the lists for the proposed names (choosing nothing), sends the backend what the lists offer instead, and takes its answer in place of the first proposal. |
| `proposeValues` | The "Propose values" button: `readFields` → read the dropdowns' options → `/fill` → `showProposals`. |
| `asPick`, `writeApproved` | The "Write approved values" button: `writeValues`, `attachFile`, `pickInFields`, then the summary. |

## The four states of a proposal
`fill`: a value with its source, ticked, filled on click. `ask_user`: a box for the user's own answer. `gap`: the CV does not show it,
nothing is filled. `blocked`: never touched, decided by code in the backend.

A `fill` can carry `needs_review: true`: the backend has a value but is not sure of it (for example "No" to "Do you speak German at
C1?", because the CV does not list German). `showProposals` then leaves the box unticked and adds the mark "check this". It is one
line: `checkbox.checked = !toCheck`. The value is written only if the user ticks it, so nothing unsure is approved by default.

**Round buttons (a Yes / No question).** `readFields` sends them as type `radio` with the labels as options. `pickInFields` finds the
label with the approved name and clicks the button it points to, through `clickInField` like every other click.

## Voluntary Disclosures
`readFields` returns no field on a step that is not one of the three. On Voluntary Disclosures the panel shows one grey line and no
button to write. *Why?* Those answers are personal and voluntary: a tool that fills them would be deciding for the user.

## Questions you may get
- **What if I open the panel on the form, without "Check my fit"?** `openOnForm` sees that the tab is on a form step and opens part 2,
  with a line saying no posting was checked. Values still come from the CV; the job descriptions are just not adapted to the job.
- **How does it remember "How did you hear about us?"** After writing, if the user typed an answer in the panel, `saveAnswers` reads the
  form again and keeps question and answer in `chrome.storage.local`. Next time the same question arrives with the box already filled.
- **Where does the human approve?** Values are shown with their source before anything touches the form; one click fills the ticked
  ones; nothing is saved until the user clicks Save and Continue, and HonestApply cannot click it (`clickInField` refuses it).
- **Can text from a posting attack the panel?** It is always written with `textContent`, so it stays text. The backend also lists
  instructions it found in the posting, and the panel shows them as a warning.
- **Why exact names only in dropdowns and lists?** "Excel" is not "Microsoft Excel". Choosing "the closest one" would be inventing.
  Only the user's own typed answer may be a part of the name.
- **Does it work on real Workday?** Tried on one real site, on the My Information step, with fictional data and nothing saved:
  15 of 16 fields filled, lists you search included. Those needed three fixes found on the real page (Enter as key down and up,
  closing the results, an entry Workday chooses by itself). The other steps of a real site are not measured yet.
- **Where does personal data go?** The CV file and the saved answers stay in the browser. Only the posting text and the form's
  questions go to the backend, which runs on the same laptop with a local model.
