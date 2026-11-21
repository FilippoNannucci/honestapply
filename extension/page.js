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

// Returns the step that is open and its fields, in the shape POST /fill expects.
// On Workday every field sits in a box marked data-automation-id="formField-…", and the box's data-fkit-id is the field's name.
function readFields() {
  // 1. Which step is open? The progress bar says it.
  const active = document.querySelector('[data-automation-id="progressBarActiveStep"]');
  const stepName = active ? active.innerText : "";
  let step = "";                                               // "" = a step HonestApply does not work on
  if (stepName.includes("My Information")) step = "my_information";
  if (stepName.includes("My Experience")) step = "my_experience";
  if (stepName.includes("Application Questions")) step = "application_questions";

  const fields = [];
  const targets = {};                                          // field_id -> the box's own name, for the fields we can write
  const lists = {};                                            // the same, for the lists you search (Skills, Field of Study)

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
    const select = box.querySelector("select");
    const dropdownButton = box.querySelector('button[aria-haspopup]');                   // a dropdown on real Workday
    const searchList = box.querySelector('[data-automation-id="multiSelectContainer"]'); // a list you search (Skills)
    const checkbox = box.querySelector('input[type="checkbox"]');
    const textBox = box.querySelector('textarea, input[type="text"]');

    let type = "text";
    let options = [];
    let currentValue = "";
    let canWrite = true;                                       // false = the value can only be chosen with clicks
    if (dateParts.length > 0) {
      type = "date";
      currentValue = Array.from(dateParts).map((part) => part.value).filter((value) => value !== "").join("/");
    } else if (select) {
      type = "dropdown";
      options = Array.from(select.options).map((option) => option.text).filter((text) => text !== "Select One");
      currentValue = select.value;
    } else if (dropdownButton) {
      type = "dropdown";                                       // the options are not in the page until the user opens it
      currentValue = dropdownButton.innerText.trim() === "Select One" ? "" : dropdownButton.innerText.trim();
      canWrite = false;
    } else if (searchList) {
      type = "dropdown";
      const chosen = box.querySelectorAll('[data-automation-id="selectedItem"]');
      currentValue = Array.from(chosen).map((item) => item.innerText.trim()).join(", ");
      canWrite = false;
      lists[fieldId] = boxName;                                // not written: searched and picked, see pickFromLists
    } else if (checkbox) {
      type = "checkbox";
      currentValue = checkbox.checked ? "true" : "false";
    } else if (textBox) {
      type = textBox.tagName === "TEXTAREA" ? "textarea" : "text";
      currentValue = textBox.value;
    } else {
      continue;                                                // a box with nothing we know
    }

    if (canWrite) targets[fieldId] = boxName;
    fields.push({ field_id: fieldId, label: label, type: type, options: options, required: required, current_value: currentValue });
  }
  return { step: step, fields: fields, targets: targets, lists: lists, fileUpload: fileUpload };
}

// Writes approved values into the form. `writes` is a list of { boxName, value }. Returns how many were written.
// It sets values; it never clicks. So it can fill text, dates, tick boxes and dropdowns whose options are in the page.
function writeValues(writes) {
  const boxes = Array.from(document.querySelectorAll('[data-automation-id^="formField-"][data-fkit-id]'));
  let written = 0;
  for (const write of writes) {
    const box = boxes.find((candidate) => candidate.getAttribute("data-fkit-id") === write.boxName);
    if (!box || !box.checkVisibility()) continue;
    if (box.querySelector('input[type="file"], input[type="password"], [data-automation-id="multiSelectContainer"]')) continue;

    const dateParts = box.querySelectorAll('input[data-automation-id^="dateSection"]');
    const select = box.querySelector("select");
    const checkbox = box.querySelector('input[type="checkbox"]');
    const textBox = box.querySelector('textarea, input[type="text"]');
    const changed = [];                                        // the controls we set, to tell the page afterwards

    if (dateParts.length > 0) {
      const parts = write.value.split("/");                    // "06/2024" -> month and year; "2025" -> year only
      if (parts.length !== dateParts.length) continue;
      dateParts.forEach((part, i) => { part.value = parts[i]; changed.push(part); });
    } else if (select) {
      const option = Array.from(select.options).find((candidate) => candidate.text === write.value);
      if (!option) continue;                                   // never choose something that is not one of the options
      select.value = option.value;
      changed.push(select);
    } else if (checkbox) {
      checkbox.checked = write.value === "true";
      changed.push(checkbox);
    } else if (textBox) {
      textBox.value = write.value;
      changed.push(textBox);
    } else {
      continue;
    }

    for (const control of changed) {                           // tell the page the value changed, as the user's typing would
      control.dispatchEvent(new Event("input", { bubbles: true }));
      control.dispatchEvent(new Event("change", { bubbles: true }));
    }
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

// Picks entries in lists you search (Skills, Field of Study). `picks` is a list of { boxName, items }.
// For each item it types the name in the search box, presses Enter, waits for the results and clicks the entry with exactly that name.
// If there is no entry with that name, it picks nothing: the user chooses.
// Returns, for each list, which items were picked and which were not found.
async function pickFromLists(picks) {
  const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
  const sameName = (element, name) => element.innerText.trim().toLowerCase() === name.toLowerCase();
  // The rows of the results list that is open now. Rows of a closed list do not count.
  const resultRows = () => Array.from(document.querySelectorAll('[data-automation-id="promptLeafNode"]')).filter((row) => row.checkVisibility());
  const resultsText = () => resultRows().map((row) => row.innerText.trim()).join("|");

  // THE ONLY PLACE WHERE HONESTAPPLY CLICKS. It clicks one row of the results of a field's own list, and nothing else:
  // never a button, never the bar with Back / Save and Continue / Submit.
  function clickResultRow(row, box) {
    const isResultRow = row.matches('[data-automation-id="promptLeafNode"]') && row.checkVisibility();
    const belongsToField = box.contains(row) || row.closest('[role="listbox"]') !== null;
    const isInFooter = row.closest('[data-automation-id="pageFooter"]') !== null;
    if (!isResultRow || !belongsToField || isInFooter || row.closest("button")) return false;
    row.click();
    return true;
  }

  const boxes = Array.from(document.querySelectorAll('[data-automation-id^="formField-"][data-fkit-id]'));
  const report = [];
  for (const pick of picks) {
    const box = boxes.find((candidate) => candidate.getAttribute("data-fkit-id") === pick.boxName);
    const search = box ? box.querySelector('[data-automation-id="multiSelectContainer"] input') : null;
    const picked = [];
    const notFound = [];
    if (!search || !box.checkVisibility()) {
      report.push({ boxName: pick.boxName, picked: picked, notFound: pick.items });
      continue;
    }

    for (const item of pick.items) {
      const chosen = Array.from(box.querySelectorAll('[data-automation-id="selectedItem"]'));
      if (chosen.some((chip) => sameName(chip, item))) {       // already there: clicking it again would remove it
        picked.push(item);
        continue;
      }
      const before = resultsText();                            // what the list shows before this search
      search.focus();
      search.value = item;
      search.dispatchEvent(new Event("input", { bubbles: true }));
      search.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));

      let row = null;                                          // wait up to 3 seconds for the results of this search
      for (let tries = 0; tries < 15; tries++) {
        await sleep(200);
        row = resultRows().find((candidate) => sameName(candidate, item));
        if (row) break;                                        // an entry with exactly this name
        const now = resultsText();
        if (now !== "" && now !== before) break;               // new results came, and none has exactly this name
      }
      if (row && clickResultRow(row, box)) picked.push(item);
      else notFound.push(item);
    }

    search.value = "";                                         // leave the field tidy: empty search box, results closed
    search.dispatchEvent(new Event("input", { bubbles: true }));
    search.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    report.push({ boxName: pick.boxName, picked: picked, notFound: notFound });
  }
  return report;
}
