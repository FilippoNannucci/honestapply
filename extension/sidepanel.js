// HonestApply side panel.
//   Part 1: check the fit for a posting (POST /match) and ask "Apply?".
//   Part 2: for one step of the form, propose values (POST /fill) and write the text values the user approved.
// This file runs in the panel. To read or write the web page it asks Chrome to run a function of page.js inside the page.

const BACKEND = "http://127.0.0.1:8000";   // the local Python backend (or the stub)
const TIMEOUT_MS = 120000;                 // the local model is slow: wait up to 120 seconds

let postingText = "";                      // the posting we checked, kept for the next steps
let lastMatch = null;                      // the answer of /match for that posting
let approvals = [];                        // one entry per value the user can approve: { checkbox, boxName, value }
let answers = [];                          // one entry per question the user can answer in the panel: { input, boxName, pick, label }
let choices = [];                          // one entry per proposal to choose in a dropdown or a list: { checkbox, pick, value, label }
let blockedIds = [];                       // the fields of this step HonestApply must not touch or mention
let fileTick = null;                       // the tick box of the "Resume/CV file" line, when there is one
let savedCv = null;                        // the CV file the user saved in the panel: { name, type, base64 }
let savedAnswers = {};                     // the user's own answers, kept by question: { "the question": { answer, date } }
let askedIds = [];                         // the fields of this step that were left to the user ("you decide")

const checkFitButton = document.getElementById("checkFit");
const statusLine = document.getElementById("status");
const matchBox = document.getElementById("match");
const fillBox = document.getElementById("fill");
const proposeButton = document.getElementById("propose");
const proposalsList = document.getElementById("proposals");
const writeButton = document.getElementById("write");
const writeResult = document.getElementById("writeResult");
const leftTitle = document.getElementById("leftTitle");
const leftList = document.getElementById("leftList");
const cvFileInput = document.getElementById("cvFile");
const cvSaved = document.getElementById("cvSaved");
const savedInfo = document.getElementById("savedInfo");

function showStatus(text) {
  statusLine.textContent = text;
}

// Ask the backend if it is there (GET /health) and show which model and which CV it uses.
async function checkBackend() {
  const line = document.getElementById("backend");
  try {
    const response = await fetch(BACKEND + "/health", { signal: AbortSignal.timeout(3000) });
    const health = await response.json();
    line.textContent = "Backend ready · model: " + health.model + " · CV: " + health.cv;
  } catch (error) {
    line.textContent = "HonestApply cannot reach the backend on " + BACKEND + ". Start it with: uv run honestapply-server";
  }
}

// For tests only: when this page is opened as a normal tab with ?tab=<number> at the end of its address, it works on the tab
// with that number instead of the tab in front. In the side panel there is no ?tab=, so nothing changes.
const testTabId = Number(new URLSearchParams(location.search).get("tab")) || null;

// Run one function of page.js inside the tab the user is looking at. `args` are the values to give to that function.
// Returns what the function returned, the tab's address and the tab's number.
async function runInPage(func, args = []) {
  const [tab] = testTabId ? [await chrome.tabs.get(testTabId)] : await chrome.tabs.query({ active: true, currentWindow: true });
  const [injection] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: func, args: args });
  return { result: injection.result, url: tab.url, tabId: tab.id };
}

// Send JSON to the backend and return its JSON answer. While waiting, show the seconds.
// While it waits, the button that was pressed shows the seconds, so the user sees that it is working and not stuck.
async function callBackend(path, body, button) {
  const started = Date.now();
  const label = button.textContent;
  const clock = setInterval(() => {
    const seconds = Math.round((Date.now() - started) / 1000);
    button.textContent = "Working… " + seconds + " s";
    showStatus("Waiting for the local model. This can take about a minute: the button comes back when the answer is here.");
  }, 1000);
  try {
    const response = await fetch(BACKEND + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) {
      let detail = "";
      try { detail = (await response.json()).detail; } catch (_) {}
      if (detail) throw new Error(detail);
      throw new Error("The backend answered with error " + response.status + ". Check the terminal where the server is running.");
    }
    return await response.json();
  } catch (error) {
    if (error.name === "TimeoutError") throw new Error("No answer after " + TIMEOUT_MS / 1000 + " seconds. The model may be busy or not running. Check the terminal.");
    if (error instanceof TypeError) throw new Error("HonestApply cannot reach the backend on " + BACKEND + ". Start it with: uv run honestapply-server");
    throw error;
  } finally {
    clearInterval(clock);
    button.textContent = label;
  }
}

// Add one line to a list. All text goes in with textContent, so text from the posting can never become HTML or code.
function addItem(list, text, detail, className) {
  const item = document.createElement("li");
  item.textContent = text;
  if (className) item.className = className;
  if (detail) {
    const small = document.createElement("span");
    small.className = "detail";
    small.textContent = detail;
    item.append(small);
  }
  list.append(item);
  return item;
}

// Say where a value or a judgement comes from: one small line per id, with the text of that CV line or profile fact.
// `evidence` is the id -> text map the backend sends with its answer.
function addEvidence(item, ids, evidence) {
  for (const id of ids) {
    const small = document.createElement("span");
    small.className = "detail source";
    small.textContent = evidence && evidence[id] ? id + ": " + evidence[id] : id;
    item.append(small);
  }
}

// Show the answer of /match in the panel.
function showMatch(match) {
  const symbols = { covered: "✓", partial: "~", missing: "✗" };
  const percent = (share) => Math.round(share * 100) + "%";

  document.getElementById("matchTitle").textContent = match.title + (match.company ? " · " + match.company : "");
  document.getElementById("matchScore").textContent =
    "Must-have " + percent(match.must_have_coverage) + " · Nice-to-have " + percent(match.nice_to_have_coverage);

  const requirements = document.getElementById("requirements");
  requirements.textContent = "";
  for (const requirement of match.requirements) {
    const kind = requirement.kind === "must_have" ? "must have" : "nice to have";
    const item = addItem(requirements, symbols[requirement.status] + " " + requirement.text + " (" + kind + ")",
                         requirement.reason, requirement.status);
    addEvidence(item, requirement.evidence_ids, match.evidence);
  }

  const gaps = document.getElementById("gaps");
  gaps.textContent = "";
  for (const gap of match.gaps) addItem(gaps, "✗ " + gap, "", "missing");
  if (match.gaps.length === 0) addItem(gaps, "None.");

  const suspicious = document.getElementById("suspicious");
  suspicious.textContent = "";
  for (const instruction of match.suspicious_instructions) addItem(suspicious, instruction);
  document.getElementById("suspiciousBox").hidden = match.suspicious_instructions.length === 0;

  document.getElementById("matchDetails").open = true;
  document.getElementById("gate").hidden = false;
  document.getElementById("decision").textContent = "";
  matchBox.hidden = false;
}

// "Check my fit": read the posting from the page, send it to /match, show the answer.
async function checkFit() {
  checkFitButton.disabled = true;
  checkBackend();
  showStatus("Reading the posting…");
  try {
    let page;
    try {
      page = await runInPage(readPosting);
    } catch (error) {
      throw new Error("HonestApply cannot read this page. Make sure you are on a Workday job posting page.");
    }
    if (page.result === "") {
      if (await openOnForm()) throw new Error("This page is an application form, not a posting. You can propose values below.");
      throw new Error("This page is not a job posting. Open the posting, then try again.");
    }

    matchBox.hidden = true;
    fillBox.hidden = true;                 // a new posting means a new decision: part 2 closes until the user says Yes again
    postingText = page.result;
    const match = await callBackend("/match", { posting_text: postingText, posting_url: page.url }, checkFitButton);
    lastMatch = match;
    showMatch(match);
    saveState(null);
    showStatus("");
  } catch (error) {
    showStatus(error.message);
  }
  checkFitButton.disabled = false;
}

// Show the answer to "Apply?" in the panel. Part 2 opens only with Yes.
function showDecision(apply) {
  document.getElementById("gate").hidden = true;
  document.getElementById("matchDetails").open = false;
  fillBox.hidden = !apply;
  document.getElementById("decision").textContent = apply
    ? "You chose to apply."
    : "You chose not to apply. HonestApply stops here. Nothing was filled.";
  if (apply) {
    document.getElementById("noPosting").hidden = true;
    loadCv();
    loadAnswers();
  }
}

// A user can arrive on the application form with no checked posting: a draft taken up again, a new day, the extension reloaded.
// If the tab shows a step of an application form, part 2 opens anyway, with a line that says no posting was checked.
// Returns true when the tab is an application form.
async function openOnForm() {
  try {
    const form = (await runInPage(readFields)).result;
    if (form.step === "" && form.stepName === "") return false;   // no step of a form on this page
  } catch (error) {
    return false;                                                 // a page HonestApply cannot read
  }
  fillBox.hidden = false;
  document.getElementById("noPosting").hidden = postingText !== "";
  loadCv();
  loadAnswers();
  return true;
}

// The gate: the user answers "Apply?". Yes also opens the application form: the tab goes to the address of the posting's
// Apply button, and then to the address of "Apply Manually". Nothing is clicked.
async function decide(apply) {
  showDecision(apply);
  saveState(apply);
  if (!apply) return;
  try {
    const page = await runInPage(readApplyLink);
    if (page.result === "") throw new Error("no Apply button on this page");
    await chrome.tabs.update(page.tabId, { url: page.result });
    // Workday now asks how to apply. HonestApply takes "Apply Manually": it is a link, so the tab goes to its address and
    // nothing is clicked. The page needs a moment to load: look every half second, for 10 seconds at most.
    for (let tries = 0; tries < 20; tries++) {
      await new Promise((resolve) => setTimeout(resolve, 500));
      let found = "";
      try {
        found = (await runInPage(readManualLink)).result;
      } catch (error) {
        continue;                                            // the page is still loading
      }
      if (found === "form") break;                           // this site opens the form at once
      if (found !== "") {
        await chrome.tabs.update(page.tabId, { url: found });
        break;
      }
    }
  } catch (error) {
    document.getElementById("decision").textContent = "You chose to apply. Open the application form yourself.";
  }
}

// Remember the checked posting and the answer to "Apply?" for as long as the browser is open (chrome.storage.session),
// so that closing and reopening the panel loses nothing. `decision` is null until the user has answered.
function saveState(decision) {
  chrome.storage.session.set({ state: { postingText: postingText, match: lastMatch, decision: decision } });
}

async function restoreState() {
  const stored = await chrome.storage.session.get("state");
  if (!stored.state) {
    openOnForm();                          // nothing to show again: is the tab already on an application form?
    return;
  }
  postingText = stored.state.postingText;
  lastMatch = stored.state.match;
  showMatch(lastMatch);
  if (stored.state.decision !== null) showDecision(stored.state.decision);
}

// ---------------------------------- part 2 ----------------------------------

// The CV file. The user chooses it once; it is kept in this browser (chrome.storage.local) and never sent to the backend.
async function loadCv() {
  const stored = await chrome.storage.local.get("cv");
  savedCv = stored.cv || null;
  cvSaved.textContent = savedCv ? "Saved: " + savedCv.name : "No file saved yet.";
  if (savedCv && !isPdfOrDocx(savedCv.name)) {                 // a file saved before this check existed
    cvSaved.textContent = savedCv.name + " is not a PDF or DOCX file, so it will not be attached. Choose another file.";
    savedCv = null;
  }
}

// Workday refuses other kinds of file ("Invalid File Type"), so HonestApply keeps only a PDF or a DOCX.
function isPdfOrDocx(fileName) {
  const name = fileName.toLowerCase();
  return name.endsWith(".pdf") || name.endsWith(".docx");
}

function saveCv() {
  const file = cvFileInput.files[0];
  if (!file) return;
  if (!isPdfOrDocx(file.name)) {
    cvSaved.textContent = file.name + " is not a PDF or DOCX file. Workday refuses other kinds, so it was not saved.";
    return;
  }
  if (file.size > 4000000) {
    cvSaved.textContent = "This file is larger than 4 MB: too big to save.";
    return;
  }
  const reader = new FileReader();
  reader.onload = async () => {
    // reader.result looks like "data:application/pdf;base64,JVBERi0x…": keep the part after the comma, the file's content as text
    await chrome.storage.local.set({ cv: { name: file.name, type: file.type, base64: reader.result.split(",")[1] } });
    await loadCv();
  };
  reader.readAsDataURL(file);
}

// Add one piece of text to a proposal line.
function addText(parent, tagName, className, text) {
  const element = document.createElement(tagName);
  element.className = className;
  element.textContent = text;
  parent.append(element);
  return element;
}

// Show the answer of /fill: one line per field, by state.
// - A "fill" value gets a tick box, already ticked: the user unticks what is wrong.
// - An "ask_user" field gets a box to type the answer in. The answer stays in the panel until "Write".
// A field is either written (form.targets: text, dates, tick boxes) or chosen with clicks inside it (form.picks: dropdowns, lists).
function showProposals(form, proposals, evidence) {
  const stepTitles = { my_information: "My Information", my_experience: "My Experience", application_questions: "Application Questions" };
  const tags = { ask_user: "you decide", gap: "not in your CV", blocked: "not touched" };
  document.getElementById("stepName").textContent = stepTitles[form.step];
  proposalsList.textContent = "";
  approvals = [];
  answers = [];
  choices = [];
  fileTick = null;
  blockedIds = proposals.filter((proposal) => proposal.state === "blocked").map((proposal) => proposal.field_id);
  askedIds = proposals.filter((proposal) => proposal.state === "ask_user").map((proposal) => proposal.field_id);

  for (const proposal of proposals) {
    const field = form.fields.find((candidate) => candidate.field_id === proposal.field_id);
    if (!field) continue;                                    // a proposal for a field that is not in the form: ignore it

    const item = document.createElement("li");
    item.className = proposal.state;
    const title = addText(item, "label", "", field.label);

    if (proposal.state === "fill") {
      const boxName = form.targets[field.field_id];          // set when the value is written
      const pick = form.picks[field.field_id];               // set when the value is chosen in a dropdown or a list
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      const toCheck = proposal.needs_review === true;        // the backend is not sure: the user must look at this one
      checkbox.checked = !toCheck;                           // ticked by default (untick to leave a value out), unticked when it needs a check
      title.prepend(checkbox, " ");
      if (toCheck) {
        item.className = "fill review";
        addText(title, "span", "tag review", "check this");
      }
      if (pick) choices.push({ checkbox: checkbox, pick: pick, value: proposal.value, label: field.label });
      else approvals.push({ checkbox: checkbox, boxName: boxName, value: proposal.value });
      const shown = field.type !== "checkbox" ? proposal.value : proposal.value === "true" ? "Ticked" : "Not ticked";
      addText(item, "span", "value", shown);
      addEvidence(item, proposal.evidence_ids, evidence);
    } else {
      addText(title, "span", "tag", tags[proposal.state]);
    }
    if (proposal.note) addText(item, "span", "detail", proposal.note);

    if (proposal.state === "ask_user" && field.type !== "checkbox") {
      const input = document.createElement(field.type === "textarea" ? "textarea" : "input");
      input.placeholder = field.type === "date" ? "For example 06/2024" : "Your answer";
      const saved = savedAnswers[questionKey(field.label)];
      if (saved) {                                           // the same question was answered before: offer that answer again
        input.value = saved.answer;
        addText(item, "span", "detail source", "Your saved answer of " + saved.date + ". Change it if it is not right here.");
      }
      item.append(input);
      answers.push({ input: input, boxName: form.targets[field.field_id], pick: form.picks[field.field_id], label: field.label });
    }
    proposalsList.append(item);
  }

  // The resume upload is not a field for the backend. If the step has one, offer the CV file saved in the panel.
  if (form.fileUpload === "empty") {
    const item = document.createElement("li");
    const title = addText(item, "label", "", "Resume/CV file");
    if (savedCv) {
      item.className = "fill";
      fileTick = document.createElement("input");
      fileTick.type = "checkbox";
      fileTick.checked = true;
      title.prepend(fileTick, " ");
      addText(item, "span", "value", savedCv.name);
      addText(item, "span", "detail", "From: the file you saved in HonestApply");
    } else {
      item.className = "ask_user";
      addText(title, "span", "tag", "you decide");
      addText(item, "span", "detail", "Save your CV under \"Your CV file\" below and HonestApply will attach it.");
    }
    proposalsList.append(item);
  }
  writeButton.hidden = approvals.length + answers.length + choices.length === 0 && fileTick === null;
}

// ----- saved answers: the user answers a question once, HonestApply offers the same answer when it meets the same question -----

// Two questions are the same when their text is the same, whatever the capital letters and the spaces.
function questionKey(label) {
  return label.toLowerCase().replace(/\s+/g, " ").trim();
}

async function loadAnswers() {
  const stored = await chrome.storage.local.get("answers");
  savedAnswers = stored.answers || {};
}

// Read the answers that are in the form now and keep them in this browser, by question. It runs by itself after "Write approved
// values" when the user typed an answer in the panel, and with the button "Save my answers on this page" (for answers given in the form).
// What is kept is what the form holds, so "linkedin" typed in the panel is remembered as the entry that was chosen.
// Only for the fields HonestApply left to the user ("you decide"). Blocked fields are never saved, and nothing goes to the backend.
async function saveAnswers() {
  try {
    const form = (await runInPage(readFields)).result;
    let count = 0;
    for (const field of form.fields) {
      if (!askedIds.includes(field.field_id) || field.type === "checkbox" || field.current_value === "") continue;
      savedAnswers[questionKey(field.label)] = { answer: field.current_value, date: new Date().toISOString().slice(0, 10) };
      count = count + 1;
    }
    await chrome.storage.local.set({ answers: savedAnswers });
    savedInfo.textContent = count + " answer(s) saved in this browser. HonestApply will offer them when it meets the same question.";
  } catch (error) {
    savedInfo.textContent = "HonestApply cannot read this page.";
  }
}

async function forgetAnswers() {
  savedAnswers = {};
  await chrome.storage.local.remove("answers");
  savedInfo.textContent = "Saved answers forgotten.";
}

// After writing, read the step again and list what is still empty, so the user knows what is left. * = required.
async function showWhatIsLeft() {
  const form = (await runInPage(readFields)).result;
  const left = form.fields
    .filter((field) => field.current_value === "" && !blockedIds.includes(field.field_id))
    .map((field) => (field.required ? "* " : "") + field.label);
  if (form.fileUpload === "empty") left.push("Resume/CV file");
  leftList.textContent = "";
  for (const label of left) addItem(leftList, label);
  leftTitle.hidden = left.length === 0;
}

// My Experience only. Ask the backend how many jobs, degrees and languages the CV has (GET /entries, no model), then let the
// page press "Add" until each section has that many entries. Returns the sentence the panel shows about it.
async function openEntries() {
  let counts;
  try {
    const response = await fetch(BACKEND + "/entries", { signal: AbortSignal.timeout(5000) });
    if (!response.ok) throw new Error("no answer");
    counts = await response.json();
  } catch (error) {
    return "HonestApply could not read the CV entries from the backend. Press Add yourself for each job, degree and language, then click Propose values again.";
  }
  showStatus("Opening the entries of your CV…");
  const report = (await runInPage(addEntries, [counts])).result;
  const names = { work_experience: "Work Experience", education: "Education", languages: "Languages" };
  const added = report.filter((line) => line.added > 0).map((line) => line.added + " in " + names[line.section]);
  const problems = report.filter((line) => line.problem !== "").map((line) => names[line.section] + " (" + line.problem + ")");
  let sentence = "";
  if (added.length > 0) sentence = "HonestApply pressed Add for the entries of your CV: " + added.join(", ") + ".";
  if (problems.length > 0) {
    sentence = sentence + " It could not open the entries of: " + problems.join("; ") + ". Press Add there yourself, then click Propose values again.";
  }
  return sentence.trim();
}

// "Propose values": read the fields of the open step, send them to /fill, show the proposals.
async function proposeValues() {
  proposeButton.disabled = true;
  proposalsList.textContent = "";
  document.getElementById("stepName").textContent = "";
  document.getElementById("entriesNote").textContent = "";
  writeButton.hidden = true;
  writeResult.textContent = "";
  leftTitle.hidden = true;
  leftList.textContent = "";
  showStatus("Reading the form…");
  try {
    let page;
    try {
      page = await runInPage(readFields);
    } catch (error) {
      throw new Error("HonestApply cannot read this page. Open a Workday application form.");
    }
    let form = page.result;
    if (form.step === "my_experience") {
      // Each section of this step starts empty: open as many entries as the CV has, then read the fields again.
      document.getElementById("entriesNote").textContent = await openEntries();
      form = (await runInPage(readFields)).result;
    }
    if (form.step === "" && form.stepName.includes("Voluntary Disclosures")) {
      // The clearest "no" of HonestApply: on this step nothing is read, proposed or written.
      document.getElementById("stepName").textContent = "Voluntary Disclosures";
      addItem(proposalsList, "HonestApply does not work on this step.",
              "These answers are personal and voluntary. They are yours alone: nothing here was read, proposed or written.", "blocked");
      showStatus("");
      return;
    }
    if (form.step === "" || form.fields.length === 0) {
      throw new Error("HonestApply does not work on this page. It works on My Information, My Experience and Application Questions.");
    }
    await loadAnswers();

    // A dropdown's options are not in the page until it is opened. Open each one, read its options, close it,
    // so the backend can propose a value that really is one of them. No value is changed.
    const menus = form.fields.filter((field) => form.picks[field.field_id] && !form.picks[field.field_id].many);
    if (menus.length > 0) {
      showStatus("Reading the dropdowns…");
      const asked = menus.map((field) => ({ boxName: form.picks[field.field_id].boxName, items: [], partial: false }));
      const seen = (await runInPage(pickInFields, [asked])).result;
      menus.forEach((field, i) => { field.options = seen[i].options; });
    }

    const answer = await callBackend("/fill", { step: form.step, posting_text: postingText, fields: form.fields }, proposeButton);
    try {
      document.getElementById("entriesNote").textContent += await lookInLists(form, answer.proposals, answer.evidence);
    } catch (error) {
      // The look in the lists did not work: the first proposals are shown as they are.
    }
    showProposals(form, answer.proposals, answer.evidence);
    showStatus("");
  } catch (error) {
    showStatus(error.message);
  } finally {
    proposeButton.disabled = false;
  }
}

// One thing to choose in a dropdown or a list, in the shape pickInFields expects. A list takes many entries, split at the commas.
function asPick(pick, value, label, partial) {
  const items = pick.many ? value.split(",").map((item) => item.trim()).filter((item) => item !== "") : [value];
  return { boxName: pick.boxName, items: items, partial: partial, label: label };
}

// Workday's lists have their own names ("Microsoft Excel", not "Excel"), and a value is chosen only when the list has an entry
// with exactly its name. So, before showing the proposals, look in each list for the proposed names (pickInFields with
// `look: true`: it searches, chooses nothing, and takes out again anything Workday chooses by itself). Where a name is not in
// the list, send the backend the entries the list offers instead (POST /fill again, with those entries as `options`) and take
// its answer in place of the first proposal. Returns a sentence for the panel when an entry could not be taken out again.
async function lookInLists(form, proposals, evidence) {
  const lists = proposals.filter((proposal) =>
    proposal.state === "fill" && proposal.value !== "" && form.picks[proposal.field_id] && form.picks[proposal.field_id].many);
  if (lists.length === 0) return "";

  showStatus("Looking in Workday's lists for the proposed names…");
  const looks = lists.map((proposal) => ({ ...asPick(form.picks[proposal.field_id], proposal.value, "", false), look: true }));
  const seen = (await runInPage(pickInFields, [looks])).result;

  const fields = [];                                           // the lists where a proposed name is missing
  seen.forEach((list, i) => {
    if (list.options.length === 0) return;                     // every name is there as it is, or the list offers nothing else
    const field = form.fields.find((candidate) => candidate.field_id === lists[i].field_id);
    field.options = list.picked.concat(list.options);          // the names found as they are, then what the list offers instead
    fields.push(field);
  });
  if (fields.length > 0) {
    const second = await callBackend("/fill", { step: form.step, posting_text: postingText, fields: fields }, proposeButton);
    for (const better of second.proposals) {
      const place = proposals.findIndex((proposal) => proposal.field_id === better.field_id);
      if (place >= 0 && better.state === "fill" && better.value !== "") proposals[place] = better;   // else the first proposal stays
    }
    Object.assign(evidence, second.evidence);
  }
  const left = seen.flatMap((list) => list.left);
  return left.length === 0 ? "" : " While looking, Workday added " + left.join(", ") + " to a list and HonestApply could not take it out: remove it if you do not want it.";
}

// "Write approved values": write the proposals still ticked and the answers the user typed, attach the CV file if ticked,
// and choose the ticked values in dropdowns and lists. The only clicks are inside those fields (see pickInFields in page.js).
async function writeApproved() {
  const writes = [];                                         // values to write: text and dates
  const picks = [];                                          // values to choose with a click: dropdowns, lists, tick boxes
  for (const approval of approvals) {
    if (approval.checkbox.checked) writes.push({ boxName: approval.boxName, value: approval.value });
  }
  for (const choice of choices) {
    if (choice.checkbox.checked) picks.push(asPick(choice.pick, choice.value, choice.label, false));
  }
  for (const answer of answers) {
    const typed = answer.input.value.trim();
    if (typed === "") continue;
    if (answer.pick) picks.push(asPick(answer.pick, typed, answer.label, true));    // the user's own words: a part of the name is enough
    else writes.push({ boxName: answer.boxName, value: typed });
  }
  const attach = fileTick !== null && fileTick.checked;
  if (writes.length === 0 && picks.length === 0 && !attach) {
    showStatus("Nothing to write: tick a value or type an answer.");
    return;
  }
  try {
    const written = writes.length > 0 ? (await runInPage(writeValues, [writes])).result : 0;
    const missed = writes.length - written;

    let fileNote = "";
    if (attach) {
      const attached = (await runInPage(attachFile, [savedCv])).result;
      fileNote = attached ? " CV file attached." : " The CV file could not be attached.";
    }

    let chosen = 0;
    const notFound = [];                                     // "Skills: Excel, Power BI"
    if (picks.length > 0) {
      showStatus("Choosing in dropdowns and lists…");
      const report = (await runInPage(pickInFields, [picks])).result;
      report.forEach((field, i) => {
        chosen = chosen + field.picked.length;
        if (field.notFound.length > 0) notFound.push(picks[i].label + ": " + field.notFound.join(", "));
      });
    }

    showStatus("");
    writeResult.textContent = written + " value(s) written, " + chosen + " chosen (dropdowns, lists, tick boxes)." + fileNote
      + (missed > 0 ? " " + missed + " could not be written." : "")
      + (notFound.length > 0 ? " No option with the same name for " + notFound.join("; ") + ". Choose them yourself." : "")
      + " Check everything, then click Save and Continue yourself.";
    await showWhatIsLeft();
    // The user typed an answer in the panel: remember it now, without another click, for the next form with the same question.
    if (answers.some((answer) => answer.input.value.trim() !== "")) await saveAnswers();
  } catch (error) {
    showStatus("HonestApply cannot write on this page. Try reloading and clicking Propose values again.");
  }
}

checkFitButton.addEventListener("click", checkFit);
document.getElementById("applyYes").addEventListener("click", () => decide(true));
document.getElementById("applyNo").addEventListener("click", () => decide(false));
proposeButton.addEventListener("click", proposeValues);
writeButton.addEventListener("click", writeApproved);
cvFileInput.addEventListener("change", saveCv);
document.getElementById("saveAnswers").addEventListener("click", saveAnswers);
document.getElementById("forgetAnswers").addEventListener("click", forgetAnswers);

checkBackend();   // when the panel opens
restoreState();   // and show again what was there before the panel was closed
