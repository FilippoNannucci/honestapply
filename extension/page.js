// Functions that run INSIDE the web page (the job posting or the application form).
// The side panel cannot touch the page itself: it asks Chrome to copy one of these functions into the page and run it there.
// So each function must be complete on its own: it cannot use anything defined outside of it.

// Returns the text of the job posting, or "" if this page is not a posting.
function readPosting() {
  const title = document.querySelector('[data-automation-id="jobPostingHeader"]');
  const description = document.querySelector('[data-automation-id="jobPostingDescription"]');
  if (!description) return "";
  return (title ? title.innerText + "\n\n" : "") + description.innerText;
}

// Returns the address the Apply button of the posting leads to, or "" if this page has no Apply button.
function readApplyLink() {
  const applyLink = document.querySelector('a[data-automation-id="adventureButton"]');
  return applyLink ? applyLink.href : "";
}

// After "Apply", Workday asks how to apply: with the resume, manually, or with the last application. Each choice is a link.
// Returns the address of the "Apply Manually" link, "form" if the application form is already open, or "" if neither is there yet.
// The link has the same name in every language.
function readManualLink() {
  if (document.querySelector('[data-automation-id="applyFlowPage"]')) return "form";
  const manualLink = document.querySelector('a[data-automation-id="applyManually"]');
  return manualLink ? manualLink.href : "";
}

// Returns the step that is open and its fields, in the shape POST /fill expects.
// On Workday every field sits in a box marked data-automation-id="formField-…", and the box's data-fkit-id is the field's name.
function readFields() {
  // 1. Which step is open? Workday puts each step in a container with its own name, the same in every language.
  const containers = { applyFlowMyInfoPage: "my_information", applyFlowMyExpPage: "my_experience",
                       applyFlowPrimaryQuestionsPage: "application_questions" };
  let step = "";                                               // "" = a step HonestApply does not work on
  for (const name in containers) {
    const container = document.querySelector('[data-automation-id="' + name + '"]');
    if (container && container.checkVisibility()) step = containers[name];
  }
  // If no such container is there, the progress bar says it, in English only.
  const active = document.querySelector('[data-automation-id="progressBarActiveStep"]');
  const stepName = active ? active.innerText : "";
  if (step === "" && stepName.includes("My Information")) step = "my_information";
  if (step === "" && stepName.includes("My Experience")) step = "my_experience";
  if (step === "" && stepName.includes("Application Questions")) step = "application_questions";

  // HonestApply works on these three steps only. On any other step (Voluntary Disclosures, Review, sign-in) it reads nothing.
  if (step === "") {
    return { step: "", stepName: stepName.split("\n").pop(), fields: [], targets: {}, picks: {}, fileUpload: "none" };
  }

  const fields = [];
  const targets = {};                                          // field_id -> the box's own name, for the fields we can write
  const picks = {};                                            // field_id -> { boxName, many }, for the fields set by choosing:
                                                               // dropdowns (one option) and lists you search (many entries)

  // Is there a box to upload a resume in this step? "none", "empty" or "attached". The file itself is never read.
  let fileUpload = "none";
  const uploadBox = document.querySelector('[data-automation-id="attachments-FileUpload"]');
  if (uploadBox && uploadBox.checkVisibility()) {
    const fileInput = uploadBox.querySelector('input[type="file"]');
    const attached = (fileInput && fileInput.files.length > 0) || uploadBox.querySelector('[data-automation-id="file-upload-item"]');
    fileUpload = attached ? "attached" : "empty";
  }

  for (const box of document.querySelectorAll('[data-automation-id^="formField-"][data-fkit-id]')) {
    if (!box.checkVisibility()) continue;                                               // a field of another step
    if (box.querySelector('input[type="file"], input[type="password"]')) continue;      // never read files or passwords

    // 2. The name. In a panel that repeats, Workday's own number (workExperience-107--jobTitle)
    //    is replaced by the position of the panel (workExperience-1--jobTitle).
    const boxName = box.getAttribute("data-fkit-id");            // Workday's own name, kept to find the box again when writing
    let fieldId = boxName;
    let panelName = "";
    const panel = box.closest('[aria-labelledby$="-panel"]');
    if (panel) {
      const position = panel.getAttribute("aria-labelledby").match(/-(\d+)-panel$/)[1];
      fieldId = fieldId.replace(/^([A-Za-z]+)-\d+--/, "$1-" + position + "--");
      const heading = document.getElementById(panel.getAttribute("aria-labelledby"));
      panelName = heading ? heading.innerText.trim() + ": " : "";                       // "Work Experience 1: "
    }

    // 3. The question. A red * in it means the field is required.
    const question = box.querySelector("legend, label");
    const questionText = question ? question.innerText : "";
    const label = panelName + questionText.replace("*", "").trim();
    const required = questionText.includes("*");

    // 4. The kind of field, its options and what is in it now.
    const dateParts = box.querySelectorAll('input[data-automation-id^="dateSection"]');  // month and year boxes
    const dropdownButton = box.querySelector('button[aria-haspopup]');                   // a dropdown: a button that opens a list
    const searchList = box.querySelector('[data-automation-id="multiSelectContainer"]'); // a list you search (Skills)
    const radios = Array.from(box.querySelectorAll('input[type="radio"]'));              // a Yes / No question with round buttons
    const checkbox = box.querySelector('input[type="checkbox"]');
    const textBox = box.querySelector('textarea, input[type="text"]');
    // The name of a round button is the text of the label that points to it.
    const radioName = (radio) => { const itsLabel = box.querySelector('label[for="' + radio.id + '"]'); return itsLabel ? itsLabel.innerText.trim() : radio.value; };

    let type = "text";
    let options = [];
    let currentValue = "";
    let canWrite = true;                                       // false = the value can only be chosen with clicks
    if (dateParts.length > 0) {
      type = "date";
      // Workday shows June as "6": the month is given back with two digits, "06/2024", the format of the contract.
      const twoDigits = (part) => part.getAttribute("data-automation-id").includes("Month") ? part.value.padStart(2, "0") : part.value;
      currentValue = Array.from(dateParts).filter((part) => part.value !== "").map(twoDigits).join("/");
    } else if (dropdownButton) {
      type = "dropdown";                                       // its options are not in the page until it is opened: the panel adds them later
      // An empty dropdown has no value behind its button. Its text ("Select One", "Selezionare un valore") changes with the language.
      currentValue = dropdownButton.value === "" ? "" : dropdownButton.innerText.trim();
      canWrite = false;
      picks[fieldId] = { boxName: boxName, many: false };      // not written: opened and chosen, see pickInFields
    } else if (searchList) {
      type = "dropdown";
      const chosen = box.querySelectorAll('[data-automation-id="selectedItem"]');
      currentValue = Array.from(chosen).map((item) => item.innerText.trim()).join(", ");
      canWrite = false;
      picks[fieldId] = { boxName: boxName, many: true };       // not written: searched and chosen, see pickInFields
    } else if (radios.length > 0) {
      type = "radio";
      options = radios.map(radioName);                         // its choices are in the page already
      currentValue = radios.filter((radio) => radio.checked).map(radioName).join("");
      canWrite = false;
      picks[fieldId] = { boxName: boxName, many: false };      // not written: one of them is clicked, see pickInFields
    } else if (checkbox) {
      type = "checkbox";
      currentValue = checkbox.checked ? "true" : "false";
      canWrite = false;                                        // real Workday takes a tick box only from a click on it
      picks[fieldId] = { boxName: boxName, many: false };      // not written: clicked when it must change, see pickInFields
    } else if (textBox) {
      type = textBox.tagName === "TEXTAREA" ? "textarea" : "text";
      currentValue = textBox.value;
    } else {
      continue;                                                // a box with nothing we know
    }

    if (canWrite) targets[fieldId] = boxName;
    fields.push({ field_id: fieldId, label: label, type: type, options: options, required: required, current_value: currentValue });
  }
  return { step: step, fields: fields, targets: targets, picks: picks, fileUpload: fileUpload };
}

// Opens the entries of the CV on My Experience. On Workday each section (Work Experience, Education, Languages) starts empty,
// with only an "Add" button, so there is nothing to fill until an entry is open. `wanted` says how many entries the CV has:
// { work_experience: 2, education: 2, languages: 3 }. A section's Add is pressed until the section has that many entries.
// It never deletes an entry. Returns one line per section: { section, had, added, problem }.
async function addEntries(wanted) {
  const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

  // The three sections HonestApply opens entries in: their names in English and in Italian, and how the names of the fields
  // of their entries start. A site in another language is not recognised: nothing is pressed there.
  const kinds = [
    { key: "work_experience", names: ["work experience", "esperienza lavorativa"], prefix: "workExperience-" },
    { key: "education", names: ["education", "istruzione"], prefix: "education-" },
    { key: "languages", names: ["languages", "lingue"], prefix: "language-" },
  ];
  const page = document.querySelector('[data-automation-id="applyFlowMyExpPage"]');
  if (!page || !page.checkVisibility()) return [];             // only on the My Experience step

  // THE SECOND PLACE WHERE HONESTAPPLY CLICKS (the other one is clickInField, in pickInFields).
  // It clicks the "Add" button of one of the three sections above, and nothing else: never the bar with
  // Back / Save and Continue / Submit, never a button outside that section.
  function clickAdd(button, section) {
    const isOwnAdd = button.matches('button[data-automation-id="add-button"]') && section.contains(button) && page.contains(section);
    const forbidden = button.closest('[data-automation-id="pageFooter"]') !== null;
    if (!isOwnAdd || forbidden || !button.checkVisibility()) return false;
    button.click();
    return true;
  }

  const sections = Array.from(page.querySelectorAll('[role="group"][aria-labelledby$="-section"]'));
  const report = [];
  for (const kind of kinds) {
    const line = { section: kind.key, had: 0, added: 0, problem: "" };
    report.push(line);
    const section = sections.find((candidate) => {             // the section whose title is one of this kind's names
      const title = document.getElementById(candidate.getAttribute("aria-labelledby"));
      return title !== null && kind.names.includes(title.innerText.trim().toLowerCase());
    });
    if (!section) {
      line.problem = "section not found";
      continue;
    }
    const entries = () => section.querySelectorAll('[aria-labelledby$="-panel"]');
    line.had = entries().length;
    const target = Math.min(wanted[kind.key] || 0, 10);        // as many as the CV has, and never more than 10

    while (entries().length < target) {
      const count = entries().length;
      const button = section.querySelector('button[data-automation-id="add-button"]');
      if (!button || !clickAdd(button, section)) {
        line.problem = "no Add button";
        break;
      }
      for (let tries = 0; tries < 15 && entries().length === count; tries++) await sleep(200);   // wait for the new entry
      if (entries().length === count) {
        line.problem = "Add opened no entry";
        break;
      }
      // Check the new entry is of the kind we wanted: the names of its fields start with this section's own word.
      const newest = entries()[entries().length - 1];
      const field = newest.querySelector("[data-fkit-id]");
      if (!field || !field.getAttribute("data-fkit-id").startsWith(kind.prefix)) {
        line.problem = "Add opened another kind of entry";
        break;
      }
      line.added = line.added + 1;
    }
  }
  return report;
}

// Writes approved values into the form. `writes` is a list of { boxName, value }. Returns how many were written.
// It sets values; it never clicks. So it fills text and dates. Dropdowns, lists, round buttons and tick boxes are for pickInFields.
function writeValues(writes) {
  const boxes = Array.from(document.querySelectorAll('[data-automation-id^="formField-"][data-fkit-id]'));
  let written = 0;
  for (const write of writes) {
    const box = boxes.find((candidate) => candidate.getAttribute("data-fkit-id") === write.boxName);
    if (!box || !box.checkVisibility()) continue;
    if (box.querySelector('input[type="file"], input[type="password"], [data-automation-id="multiSelectContainer"]')) continue;

    if (box.querySelector('button[aria-haspopup]')) continue;  // a dropdown is not written
    const dateParts = box.querySelectorAll('input[data-automation-id^="dateSection"]');
    const checkbox = box.querySelector('input[type="checkbox"]');
    const textBox = box.querySelector('textarea, input[type="text"]');
    const changed = [];                                        // the controls we set, to tell the page afterwards
    // Tell the page a value changed, as the user's typing would.
    const announce = (control) => {
      control.dispatchEvent(new Event("input", { bubbles: true }));
      control.dispatchEvent(new Event("change", { bubbles: true }));
    };

    if (dateParts.length > 0) {
      const parts = write.value.split("/");                    // "06/2024" -> month and year; "2025" -> year only
      if (parts.length !== dateParts.length) continue;
      // One box at a time: set it and announce it before the next. Real Workday redraws the date when the month changes,
      // and a year set before that redraw was lost.
      dateParts.forEach((part, i) => { part.value = parts[i]; announce(part); });
    } else if (checkbox) {
      continue;                                                // a tick box is not written: pickInFields clicks it
    } else if (textBox) {
      textBox.value = write.value;
      changed.push(textBox);
    } else {
      continue;
    }

    changed.forEach(announce);
    written = written + 1;
  }
  return written;
}

// Attaches the CV the user saved in the panel to the page's upload box. `file` is { name, type, base64 }.
// A page cannot open files from the computer, so the panel hands over the file's content and this function rebuilds the file.
function attachFile(file) {
  const uploadBox = document.querySelector('[data-automation-id="attachments-FileUpload"]');
  if (!uploadBox || !uploadBox.checkVisibility()) return false;
  const fileInput = uploadBox.querySelector('input[type="file"]');
  if (!fileInput) return false;

  const bytes = Uint8Array.from(atob(file.base64), (character) => character.charCodeAt(0));   // text back into the file's bytes
  const carrier = new DataTransfer();                          // the browser's own object for handing files to a page
  carrier.items.add(new File([bytes], file.name, { type: file.type }));
  fileInput.files = carrier.files;
  fileInput.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

// Chooses values in the fields that cannot be written: dropdowns and lists you search (Skills, Field of Study).
// `picks` is a list of { boxName, items, partial }.
//   - A dropdown: it opens the list, clicks the option with that name, and closes the list again if there is none.
//   - A list you search: for each item it types the name, presses Enter, waits for the results and clicks the entry with that name.
// The name must be exactly the same (capital letters do not matter). Only when `partial` is true, which is for an answer the user
// typed, the only option that contains the text also counts ("linkedin" for "Job Board - Linkedin").
// If nothing fits, nothing is chosen: the user chooses. Returns, for each field, what was picked and what was not found.
// With no item at all, it only opens a dropdown, reads its options and closes it again: this is how the panel learns the options
// before asking the backend. For a dropdown the answer also carries those `options`.
async function pickInFields(picks) {
  const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
  const nameOf = (element) => element.innerText.trim();
  const sameName = (element, name) => nameOf(element).toLowerCase() === name.toLowerCase();

  // Among these elements, the one called `name`. With `partial`, the only one whose name contains it also counts.
  function findByName(elements, name, partial) {
    const exact = elements.find((element) => sameName(element, name));
    if (exact || !partial) return exact || null;
    const containing = elements.filter((element) => nameOf(element).toLowerCase().includes(name.toLowerCase()));
    return containing.length === 1 ? containing[0] : null;
  }

  // THE ONLY PLACE WHERE HONESTAPPLY CLICKS. It clicks inside one field to set its value, and nothing else:
  //   - the field's own dropdown button, to open or close its list;
  //   - an option of the list that this button opened;
  //   - a row of the results of the field's own search list;
  //   - one of the field's own round buttons (a Yes / No question);
  //   - the field's own tick box;
  //   - the search box of the field's own list, to open the list and read it;
  //   - the x of an entry that Workday chose by itself while HonestApply was only looking in the list, to take it out again.
  // Never the bar with Back / Save and Continue / Submit, never a button that sends a form.
  function clickInField(element, box, openedList) {
    const button = box.querySelector('button[aria-haspopup]');
    const isOwnButton = element === button;
    const isOwnOption = openedList !== null && openedList.contains(element) && element.matches('[role="option"]');
    const isOwnResultRow = element.matches('[data-automation-id="promptLeafNode"]')
      && (box.contains(element) || element.closest('[role="listbox"]') !== null);
    const isOwnRadio = (element.type === "radio" || element.type === "checkbox") && box.contains(element);   // round button or tick box
    const isOwnSearchBox = element === box.querySelector('[data-automation-id="multiSelectContainer"] input');  // opens the field's own list
    const isOwnRemove = element.matches('[data-automation-id="DELETE_charm"]') && box.contains(element);         // the x of a chosen entry
    const forbidden = element.closest('[data-automation-id="pageFooter"]') !== null || element.type === "submit";
    if (forbidden || !element.checkVisibility() || !(isOwnButton || isOwnOption || isOwnResultRow || isOwnRadio || isOwnSearchBox || isOwnRemove)) return false;
    element.click();
    return true;
  }

  // The rows of the results list that is open now. Rows of a closed list do not count.
  const resultRows = () => Array.from(document.querySelectorAll('[data-automation-id="promptLeafNode"]')).filter((row) => row.checkVisibility());
  const resultsText = () => resultRows().map(nameOf).join("|");

  // After a search real Workday writes a title above the rows: "Search Results (40)", or "No matches found" followed by the
  // WHOLE list. The words change with the language, the number does not: a title with no number means nothing was found,
  // and the rows under it are not results.
  const foundNothing = () => {
    const title = document.querySelector('[data-automation-id="multiSelectHeader"]');   // the title together with its count
    return title !== null && title.checkVisibility() && !/\d/.test(title.innerText);
  };

  // Close the results of a search and leave the field tidy: empty the search box, press Escape (enough for the mock), then
  // press the mouse down on the page's empty background, which is how real Workday closes a list. That is not a click and it
  // is on no button. Without it the list stays open and the next search would read its rows.
  async function closeResults(search) {
    search.value = "";
    search.dispatchEvent(new Event("input", { bubbles: true }));
    search.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    const background = document.querySelector('[data-automation-id="applyFlowPage"]');
    if (background) background.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    for (let tries = 0; tries < 5 && resultRows().length > 0; tries++) await sleep(200);
  }

  // Read every entry of a list you search, when the list is short enough. A click on its search box opens the whole list;
  // only some rows are in the page at a time, so scroll down the list and collect the names. Nothing is chosen.
  // A list with more than 400 entries (skills, cities) is not read: [] comes back.
  async function readWholeList(search, box) {
    clickInField(search, box, null);
    for (let tries = 0; tries < 15 && resultRows().length === 0; tries++) await sleep(200);
    const list = Array.from(document.querySelectorAll('[data-automation-id="activeListContainer"]')).find((open) => open.checkVisibility());
    const names = resultRows().map(nameOf);
    for (let steps = 0; list && steps < 80 && names.length <= 400; steps++) {
      if (list.scrollTop + list.clientHeight >= list.scrollHeight - 2) break;        // the end of the list
      list.scrollTop = list.scrollTop + list.clientHeight - 40;                      // one screen further down
      await sleep(120);
      for (const name of resultRows().map(nameOf)) {
        if (!names.includes(name)) names.push(name);
      }
    }
    await closeResults(search);
    return names.length > 400 ? [] : names;
  }

  const boxes = Array.from(document.querySelectorAll('[data-automation-id^="formField-"][data-fkit-id]'));
  const report = [];
  const wholeLists = {};                                       // lists already read whole, by kind of field: two degrees share one list
  for (const pick of picks) {
    const box = boxes.find((candidate) => candidate.getAttribute("data-fkit-id") === pick.boxName);
    const picked = [];
    const notFound = [];
    const left = [];                                           // entries Workday chose by itself during a look, that could not be taken out
    let seenOptions = [];                                      // the names of a dropdown's options, once it has been opened
    const button = box ? box.querySelector('button[aria-haspopup]') : null;
    const search = box ? box.querySelector('[data-automation-id="multiSelectContainer"] input') : null;
    const radios = box ? Array.from(box.querySelectorAll('input[type="radio"]')) : [];
    const tickBox = box && !button && !search ? box.querySelector('input[type="checkbox"]') : null;

    if (!box || !box.checkVisibility() || (!button && !search && radios.length === 0 && !tickBox)) {
      notFound.push(...pick.items);                            // not a field of the open step, or not a field to choose in

    } else if (tickBox) {                                      // ---- a tick box: "true" = ticked, "false" = not ticked ----
      const item = pick.items[0];                              // undefined = nothing to do
      if (item !== undefined) {
        // Setting it from code is not enough on real Workday: the page only believes a click. Click it only if it must change.
        if (tickBox.checked === (item === "true") || clickInField(tickBox, box, null)) picked.push(item);
        else notFound.push(item);
      }

    } else if (radios.length > 0) {                            // ---- round buttons (a Yes / No question) ----
      const labels = radios.map((radio) => box.querySelector('label[for="' + radio.id + '"]')).filter((label) => label !== null);
      seenOptions = labels.map(nameOf);
      const item = pick.items[0];                              // undefined = only read the choices
      const label = item === undefined ? null : findByName(labels, item, pick.partial);
      const radio = label ? document.getElementById(label.htmlFor) : null;
      if (radio && (radio.checked || clickInField(radio, box, null))) {
        picked.push(nameOf(label));
      } else if (item !== undefined) {
        notFound.push(item + " (not among its " + labels.length + " options)");
      }

    } else if (button) {                                       // ---- a dropdown ----
      const item = pick.items[0];                              // undefined = only read the options
      if (item !== undefined && sameName(button, item)) {
        picked.push(item);                                     // already set to this value
      } else {
        clickInField(button, box, null);                       // open it
        let list = null;                                       // the open list is the one the button points to
        for (let tries = 0; tries < 10 && !list; tries++) {
          await sleep(200);
          list = document.getElementById(button.getAttribute("aria-controls") || "");
        }
        const options = list ? Array.from(list.querySelectorAll('[role="option"]')).filter((option) => option.getAttribute("aria-disabled") !== "true") : [];
        seenOptions = options.map(nameOf);
        const option = item === undefined ? null : findByName(options, item, pick.partial);
        const name = option ? nameOf(option) : "";
        if (option && clickInField(option, box, list)) {
          picked.push(name);
        } else {
          if (item !== undefined) notFound.push(item + " (not among its " + options.length + " options)");
          if (list) clickInField(button, box, null);           // nothing to choose: close the list and leave the field as it was
        }
        await sleep(200);
      }

    } else {                                                   // ---- a list you search ----
      if (pick.items.length === 0) seenOptions = await readWholeList(search, box);   // nothing to choose: only read the list
      const chipNames = () => Array.from(box.querySelectorAll('[data-automation-id="selectedItem"]')).map(nameOf);
      let nothingFor = 0;                                      // while looking: the names for which the list had no result at all
      for (const item of pick.items) {
        const chosen = Array.from(box.querySelectorAll('[data-automation-id="selectedItem"]'));
        if (chosen.some((chip) => sameName(chip, item))) {     // already there: clicking it again would remove it
          picked.push(item);
          continue;
        }
        const before = resultsText();                          // what the list shows before this search
        const chipsBefore = chipNames();                       // and what is chosen before it
        search.focus();
        search.value = item;
        search.dispatchEvent(new Event("input", { bubbles: true }));
        // Enter starts the search. Real Workday reacts when the key goes up, the mock when it goes down: send both.
        for (const kind of ["keydown", "keyup"]) {
          search.dispatchEvent(new KeyboardEvent(kind, { key: "Enter", keyCode: 13, which: 13, bubbles: true }));
        }

        let row = null;                                        // wait up to 3 seconds for the results of this search
        let chip = null;
        for (let tries = 0; tries < 15; tries++) {
          await sleep(200);
          // When only one entry fits, Workday can choose it by itself, with no list of results: then it is among the chosen ones.
          chip = findByName(Array.from(box.querySelectorAll('[data-automation-id="selectedItem"]')), item, pick.partial);
          if (chip || chipNames().length > chipsBefore.length) break;   // (it can also choose an entry with another name)
          row = findByName(resultRows(), item, pick.partial);
          if (row) break;                                      // an entry with this name
          const now = resultsText();
          if (now !== "" && now !== before) break;             // new results came, and none fits
        }
        if (pick.look) {
          // ONLY LOOKING, before the user approved anything: find out what the list calls this, and leave the form as it was.
          const added = Array.from(box.querySelectorAll('[data-automation-id="selectedItem"]')).filter((entry) => !chipsBefore.includes(nameOf(entry)));
          for (const entry of added) {                         // Workday chose it by itself: take it out again, and check it is gone
            const name = nameOf(entry);
            const remove = entry.querySelector('[data-automation-id="DELETE_charm"]');
            if (remove) clickInField(remove, box, null);
            for (let tries = 0; tries < 10 && chipNames().includes(name); tries++) await sleep(100);
            if (chipNames().includes(name)) left.push(name);   // still there: the panel tells the user
            if (name.toLowerCase() === item.toLowerCase()) picked.push(name);          // the list has an entry with this very name
            else if (!seenOptions.includes(name)) seenOptions.push(name);              // or one with another name
          }
          if (added.length === 0 && row) {
            picked.push(nameOf(row));                          // the list has an entry with this very name: nothing more to ask
          } else if (added.length === 0) {
            const shown = foundNothing() ? [] : resultRows().map(nameOf);
            if (shown.length === 0) nothingFor = nothingFor + 1;
            for (const entry of shown.slice(0, 15)) {          // what the list offers instead: the backend will choose among these
              if (!seenOptions.includes(entry)) seenOptions.push(entry);
            }
          }
          await closeResults(search);
          continue;
        }

        const name = chip ? nameOf(chip) : row ? nameOf(row) : "";
        if (chip || (row && clickInField(row, box, null))) {
          picked.push(name);
        } else {                                               // say what the list showed, so the user knows why
          const shown = foundNothing() ? [] : resultRows().map(nameOf);
          const names = shown.slice(0, 5).join(", ") + (shown.length > 5 ? ", …" : "");
          notFound.push(item + (shown.length === 0 ? " (the list showed nothing)" : " (the list showed: " + names + ")"));
        }
        await closeResults(search);                            // before the next search, so that it starts from an empty list
      }
      // Looking, and the list had nothing for any of the names (a field of study in the CV's words): read the whole list,
      // if it is short. Two fields of the same kind (the two degrees) share one list, so it is read once.
      if (pick.look && nothingFor > 0 && nothingFor === pick.items.length) {
        const kind = box.getAttribute("data-automation-id");
        if (!wholeLists[kind]) wholeLists[kind] = await readWholeList(search, box);
        seenOptions = wholeLists[kind];
      }
    }
    report.push({ boxName: pick.boxName, picked: picked, notFound: notFound, options: seenOptions, left: left });
  }
  return report;
}
