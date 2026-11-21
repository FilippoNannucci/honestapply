# extension: the HonestApply side panel for Chrome

A Chrome extension with no libraries and no build step: Chrome loads these files as they are.

**Status (20 Nov 2026).** On the mock site with the stub backend the panel does the whole path:
it reads the posting, calls `POST /match`, asks "Apply?", then on each step reads the fields, calls `POST /fill`, shows the proposals
and, with one click, writes the ones left ticked: text, dates, tick boxes and dropdowns. In the lists you search (Skills, Field of
Study) it searches each proposed entry and picks the one with exactly the same name. On the mock that is 10 of 13 fields in
My Information, and 18 of 21 in My Experience plus 2 of the 4 proposed skills.
After Yes to "Apply?" it opens the application form by itself. For a field it cannot propose ("you decide"), the user can type the
answer in the panel and it is written with the rest. The user can save a CV file in the panel once; it is attached where a step asks
for a resume. After writing, the panel lists what is still empty in the step.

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
| `page.js` | inside the web page | Six functions: `readPosting`, `readApplyLink`, `readFields`, `writeValues`, `attachFile`, `pickFromLists`. |

The panel and the web page are two separate worlds. `sidepanel.js` cannot see the page. It asks Chrome to copy one function of
`page.js` into the page, run it there and bring back what it returns (`chrome.scripting.executeScript`).

## manifest.json, key by key
- `manifest_version: 3`: the current format for Chrome extensions.
- `permissions`: `sidePanel` to show a side panel, `scripting` to run a `page.js` function inside a page, `storage` to keep the
  user's CV file in this browser.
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
   The button itself is not clicked. On real Workday that address is the "Start Your Application" page: choosing how to apply and
   signing in stay with the user.

## What happens when you click "Propose values"
1. `runInPage(readFields)`: in the page, `readFields` finds the open step from the progress bar, then every visible box marked
   `formField-…`. For each it returns the name (`field_id`), the question, the kind of field, its options, whether it is required and
   what is in it now. It also returns `targets` (the fields whose value can be set without a click) and `lists` (the lists you search).
2. `callBackend("/fill", …)`: sends `{ step, posting_text, fields }`.
3. `showProposals`: one line per proposal, by `state`:

| state | What the panel shows | Can it be written? |
|---|---|---|
| `fill`, on text, date, tick box, or dropdown with its options in the page | the value, the CV line or profile fact it comes from (id and text), a ticked box | yes, unless unticked |
| `fill`, on a list you search | the entries, "search and pick", a ticked box | searched and picked, unless unticked |
| `fill`, on a dropdown that opens only with a click (real Workday) | the value with "copy by hand" | no |
| `ask_user` | "you decide", the note, and a box to type the answer in | yes, what the user typed |
| `gap` | "not in your CV" and the note | no |
| `blocked` | "not touched" and the note | no |

## What happens when you click "Write approved values"
`writeApproved` collects the lines still ticked and calls `runInPage(writeValues, …)`. In the page, `writeValues` sets each value and
tells the page it changed:
- text: the value;
- date: `06/2024` goes into the month box and the year box, `2025` into a year box;
- tick box: ticked for `"true"`, unticked for `"false"`;
- dropdown: the option with exactly that text. If there is none, nothing is chosen.

Answers typed in the panel are written in the same click. For a dropdown, `pickOption` turns what was typed into one of the options:
the same text, or the only option that contains it (`linkedin` becomes "Job Board - Linkedin"). If no option fits, or more than one,
nothing is written and the panel says so. Typed answers go only from the panel to the form: they are not sent to the backend.

Then the panel says how many values were written, and how many could not be. `showWhatIsLeft` reads the step again and lists the
fields that are still empty (`*` marks the required ones; blocked fields are not listed). The user fills those, checks the rest and
clicks Save and Continue.

## Lists you search (Skills, Field of Study)
Workday has its own dictionary of skills and fields of study: the user types, presses Enter, and clicks an entry in the results.
`pickFromLists` does the same for each proposed entry ("Python, SQL, Excel, Power BI" is four entries):
1. it types the name in the field's search box and sends Enter;
2. it waits for the results, up to 3 seconds;
3. it clicks the entry whose name is **exactly** the proposed one (capital letters do not matter);
4. if there is no such entry it picks nothing. "Excel" is not "Microsoft Excel": the panel says which entries it did not find, and the
   user chooses.

An entry that is already chosen is left alone. At the end the search box is emptied and the results are closed.

## The one place where HonestApply clicks
`clickResultRow`, inside `pickFromLists` in `page.js`, holds the only `.click(` of the extension (search the folder to check).
Before clicking it checks that the element is a visible row of results (`promptLeafNode`), that it belongs to the field's own list, that
it is not inside the bar with Back / Save and Continue / Submit (`pageFooter`), and that it is not a button. Anything else is refused.
So HonestApply can choose a value inside a field, and cannot save, move on or send.

## The CV file
Under "Your CV file" the user chooses a file once. `saveCv` keeps its name and content in `chrome.storage.local`, which lives in this
browser on this computer. When a step has a resume upload that is still empty, the panel adds a line "Resume/CV file", ticked.
"Write approved values" then runs `attachFile` in the page: it rebuilds the file from the saved content and hands it to the upload box,
the same way the browser does when the user chooses a file. The file goes from the panel to the form only: never to the backend.

**Where is the approval?** The values appear in the panel with their source before anything touches the form. One click on
"Write approved values" approves the ticked ones. Nothing is saved until the user clicks Save and Continue, and nothing is sent until
the user clicks Submit: HonestApply clicks neither.

## How a field gets its name
The box's `data-fkit-id`, for example `name--legalName--firstName`. In a panel that repeats, Workday's number is replaced by the position
of the panel: `workExperience-107--jobTitle` inside "Work Experience 1" becomes `workExperience-1--jobTitle`. The question then gets the
panel's title in front: "Work Experience 1: Job Title".

## Rules kept in the code
- The extension clicks in one place only, and only rows of a field's own results list (see above). It never clicks a button of the
  page: not Save and Continue, not Submit, not Back, not Add.
- Only a `fill` proposal gets a tick box. For `ask_user` the only thing that can be written is what the user typed.
  `gap` and `blocked` get neither, so nothing can be written into them. A tick box in the form is never answered from the panel.
- The one time the extension moves the page is after Yes to "Apply?": it opens the posting's Apply address. It never saves or sends.
- In a list it picks only an entry with exactly the proposed name. It never picks "the closest one".
- A real Workday dropdown (a button that opens a list) is still "copy by hand": not built yet.
- `writeValues` checks again: only a visible field of the open step, never a file or a password, and never a dropdown value that is
  not one of the options.
- `readFields` skips file and password fields: they are never read, so they are never sent to the backend. For the resume upload it
  only reports whether a file is there.
- Part 2 opens only after Yes to "Apply?". A new "Check my fit" closes it again.
- Text from the posting and from the backend is put on screen with `textContent`, never as HTML, so it can never run as code.
- The backend address is one constant at the top of `sidepanel.js`. The stub and the real backend use the same address.

## Known limits
- **Real Workday.** Reading follows the structure seen on a real form, but only the mock has been tried. Writing sets the value the plain
  way; real Workday pages may ignore that, and need the value set the way their own code expects. Not tried.
- **Dropdowns on real Workday** are buttons: an option can be chosen only by clicking. The mock uses plain `<select>` elements, so here
  they can be set. On real Workday they are still "copy by hand"; the rule now allows clicking inside a field, but it is not built.
- **Lists on real Workday.** `pickFromLists` follows what was seen on a real form (search box, Enter, rows, chosen entries), but it has
  only run on the mock. Real pages may need the text typed the way their own code expects.
- **The real backend** still uses the field names of the first contract. Until the contract is updated, use the stub.
- If you close the panel, the posting is forgotten: click Check my fit again. The saved CV file stays.
- Attaching the CV file is tried only on the mock. Real Workday's upload box is expected to react the same way, but it has not been tried.

## Messages you can see
| Message | Meaning |
|---|---|
| This page is not a job posting… | The page has no `jobPostingDescription`. |
| HonestApply cannot read this page… | The site is not in `host_permissions`. |
| HonestApply does not work on this page… | The open step is not one of the three (for example Review), or the page is not a form. |
| The HonestApply backend is not running… | Nothing answers on `127.0.0.1:8000`. |
| No answer after 120 seconds… | The backend is there but the model did not finish. |
