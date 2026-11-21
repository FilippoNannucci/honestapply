// HonestApply side panel.
//   Part 1: check the fit for a posting (POST /match) and ask "Apply?".
//   Part 2: for one step of the form, propose values (POST /fill) and write the text values the user approved.
// This file runs in the panel. To read or write the web page it asks Chrome to run a function of page.js inside the page.

const BACKEND = "http://127.0.0.1:8000";   // the local Python backend (or the stub)
const TIMEOUT_MS = 120000;                 // the local model is slow: wait up to 120 seconds

let postingText = "";                      // the posting we checked, kept for the next steps
let approvals = [];                        // one entry per value the user can approve: { checkbox, boxName, value }
let answers = [];                          // one entry per question the user can answer in the panel: { input, boxName, options }
let listPicks = [];                        // one entry per list to search and pick from: { checkbox, boxName, items, label }
let blockedIds = [];                       // the fields of this step HonestApply must not touch or mention
let fileTick = null;                       // the tick box of the "Resume/CV file" line, when there is one
let savedCv = null;                        // the CV file the user saved in the panel: { name, type, base64 }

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
    line.textContent = "The backend is not running on " + BACKEND + ".";
  }
}

// Run one function of page.js inside the tab the user is looking at. `args` are the values to give to that function.
// Returns what the function returned, the tab's address and the tab's number.
async function runInPage(func, args = []) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  const [injection] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: func, args: args });
  return { result: injection.result, url: tab.url, tabId: tab.id };
}

// Send JSON to the backend and return its JSON answer. While waiting, show the seconds.
async function callBackend(path, body) {
  const started = Date.now();
  const clock = setInterval(() => {
    showStatus("Waiting for the local model… " + Math.round((Date.now() - started) / 1000) + " s");
  }, 1000);
  try {
    const response = await fetch(BACKEND + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) throw new Error("The backend answered with error " + response.status + ".");
    return await response.json();
  } catch (error) {
    if (error.name === "TimeoutError") throw new Error("No answer after " + TIMEOUT_MS / 1000 + " seconds. Is the local model running?");
    if (error instanceof TypeError) throw new Error("The HonestApply backend is not running on " + BACKEND + ".");
    throw error;
  } finally {
    clearInterval(clock);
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
      throw new Error("HonestApply cannot read this page. Open a Workday job posting.");
    }
    if (page.result === "") throw new Error("This page is not a job posting. Open the posting, then try again.");

    matchBox.hidden = true;
    fillBox.hidden = true;                 // a new posting means a new decision: part 2 closes until the user says Yes again
    postingText = page.result;
    const match = await callBackend("/match", { posting_text: postingText, posting_url: page.url });
    showMatch(match);
    showStatus("");
  } catch (error) {
    showStatus(error.message);
  }
  checkFitButton.disabled = false;
}

// The gate: part 2 opens only if the user answers Yes to "Apply?".
// Yes also opens the application form: the tab goes to the address of the posting's Apply button. Nothing is clicked.
async function decide(apply) {
  const decision = document.getElementById("decision");
  document.getElementById("gate").hidden = true;
  document.getElementById("matchDetails").open = false;
  fillBox.hidden = !apply;
  if (!apply) {
    decision.textContent = "You chose not to apply. HonestApply stops here. Nothing was filled.";
    return;
  }
  decision.textContent = "You chose to apply.";
  loadCv();
  try {
    const page = await runInPage(readApplyLink);
    if (page.result === "") throw new Error("no Apply button on this page");
    await chrome.tabs.update(page.tabId, { url: page.result });
  } catch (error) {
    decision.textContent = "You chose to apply. Open the application form yourself.";
  }
}

// ---------------------------------- part 2 ----------------------------------

// The CV file. The user chooses it once; it is kept in this browser (chrome.storage.local) and never sent to the backend.
async function loadCv() {
  const stored = await chrome.storage.local.get("cv");
  savedCv = stored.cv || null;
  cvSaved.textContent = savedCv ? "Saved: " + savedCv.name : "No file saved yet.";
}

function saveCv() {
  const file = cvFileInput.files[0];
  if (!file) return;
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

// Turn what the user typed into one of the options of a dropdown: "linkedin" -> "Job Board - Linkedin".
// With no options the answer is used as typed. If no option, or more than one, fits, the answer is left as typed and will not be written.
function pickOption(typed, options) {
  if (options.length === 0) return typed;
  const same = options.filter((option) => option.toLowerCase() === typed.toLowerCase());
  if (same.length === 1) return same[0];
  const containing = options.filter((option) => option.toLowerCase().includes(typed.toLowerCase()));
  return containing.length === 1 ? containing[0] : typed;
}

// Show the answer of /fill: one line per field, by state.
// - A "fill" value that can be written gets a tick box, already ticked: the user unticks what is wrong.
// - An "ask_user" field that can be written gets a box to type the answer in. The answer stays in the panel until "Write".
function showProposals(form, proposals, evidence) {
  const stepTitles = { my_information: "My Information", my_experience: "My Experience", application_questions: "Application Questions" };
  const tags = { ask_user: "you decide", gap: "not in your CV", blocked: "not touched" };
  document.getElementById("stepName").textContent = stepTitles[form.step];
  proposalsList.textContent = "";
  approvals = [];
  answers = [];
  listPicks = [];
  fileTick = null;
  blockedIds = proposals.filter((proposal) => proposal.state === "blocked").map((proposal) => proposal.field_id);

  for (const proposal of proposals) {
    const field = form.fields.find((candidate) => candidate.field_id === proposal.field_id);
    if (!field) continue;                                    // a proposal for a field that is not in the form: ignore it

    const item = document.createElement("li");
    item.className = proposal.state;
    const title = addText(item, "label", "", field.label);

    if (proposal.state === "fill") {
      const boxName = form.targets[field.field_id];          // set when the value can be written without a click
      const listName = form.lists[field.field_id];           // set when the field is a list you search
      const notAnOption = field.type === "dropdown" && !field.options.includes(proposal.value);
      if ((boxName && !notAnOption) || listName) {
        const checkbox = document.createElement("input");
        checkbox.type = "checkbox";
        checkbox.checked = true;                             // untick to leave a value out
        title.prepend(checkbox, " ");
        if (listName) {
          const items = proposal.value.split(",").map((item) => item.trim()).filter((item) => item !== "");
          listPicks.push({ checkbox: checkbox, boxName: listName, items: items, label: field.label });
          addText(title, "span", "tag", "search and pick");
        } else {
          approvals.push({ checkbox: checkbox, boxName: boxName, value: proposal.value });
        }
      } else {
        addText(title, "span", "tag", "copy by hand");       // dropdowns that open only with a click
      }
      const shown = field.type !== "checkbox" ? proposal.value : proposal.value === "true" ? "Ticked" : "Not ticked";
      addText(item, "span", "value", shown);
      addEvidence(item, proposal.evidence_ids, evidence);
    } else {
      addText(title, "span", "tag", tags[proposal.state]);
    }
    if (proposal.note) addText(item, "span", "detail", proposal.note);

    const boxName = form.targets[field.field_id];
    if (proposal.state === "ask_user" && boxName && field.type !== "checkbox") {
      const input = document.createElement(field.type === "textarea" ? "textarea" : "input");
      input.placeholder = field.type === "date" ? "For example 06/2024" : "Your answer";
      if (field.options.length > 0) {                        // suggest the options of the dropdown while the user types
        const suggestions = document.createElement("datalist");
        suggestions.id = "options" + answers.length;
        for (const option of field.options) suggestions.append(new Option(option));
        input.setAttribute("list", suggestions.id);
        item.append(suggestions);
      }
      item.append(input);
      answers.push({ input: input, boxName: boxName, options: field.options });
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
  writeButton.hidden = approvals.length + answers.length + listPicks.length === 0 && fileTick === null;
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

// "Propose values": read the fields of the open step, send them to /fill, show the proposals.
async function proposeValues() {
  proposeButton.disabled = true;
  proposalsList.textContent = "";
  document.getElementById("stepName").textContent = "";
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
    const form = page.result;
    if (form.step === "" || form.fields.length === 0) {
      throw new Error("HonestApply does not work on this page. It helps on My Information, My Experience and Application Questions.");
    }
    const answer = await callBackend("/fill", { step: form.step, posting_text: postingText, fields: form.fields });
    showProposals(form, answer.proposals, answer.evidence);
    showStatus("");
  } catch (error) {
    showStatus(error.message);
  }
  proposeButton.disabled = false;
}

// "Write approved values": write the proposals still ticked and the answers the user typed, attach the CV file if ticked,
// and pick the ticked entries in the lists you search. The only clicks are on entries of those lists (see pickFromLists in page.js).
async function writeApproved() {
  const writes = approvals
    .filter((approval) => approval.checkbox.checked)
    .map((approval) => ({ boxName: approval.boxName, value: approval.value }));
  for (const answer of answers) {
    const typed = answer.input.value.trim();
    if (typed !== "") writes.push({ boxName: answer.boxName, value: pickOption(typed, answer.options) });
  }
  const attach = fileTick !== null && fileTick.checked;
  const picks = listPicks.filter((pick) => pick.checkbox.checked);
  if (writes.length === 0 && !attach && picks.length === 0) {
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
    let listNote = "";
    if (picks.length > 0) {
      showStatus("Searching the lists…");
      const asked = picks.map((pick) => ({ boxName: pick.boxName, items: pick.items }));
      const report = (await runInPage(pickFromLists, [asked])).result;
      report.forEach((list, i) => {
        listNote += " " + picks[i].label + ": " + list.picked.length + " of " + picks[i].items.length + " picked."
          + (list.notFound.length > 0 ? " No entry with the same name for: " + list.notFound.join(", ") + ". Choose them yourself." : "");
      });
    }
    showStatus("");
    writeResult.textContent = written + " value(s) written." + fileNote + listNote
      + (missed > 0 ? " " + missed + " could not be written: check your answers, or fill them in the form." : "")
      + " Check them, then click Save and Continue yourself.";
    await showWhatIsLeft();
  } catch (error) {
    showStatus("HonestApply cannot write on this page.");
  }
}

checkFitButton.addEventListener("click", checkFit);
document.getElementById("applyYes").addEventListener("click", () => decide(true));
document.getElementById("applyNo").addEventListener("click", () => decide(false));
proposeButton.addEventListener("click", proposeValues);
writeButton.addEventListener("click", writeApproved);
cvFileInput.addEventListener("change", saveCv);

checkBackend();   // when the panel opens
