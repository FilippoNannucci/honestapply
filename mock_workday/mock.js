// Mock Workday: moves between the steps of apply.html and builds the Review page.
// This file belongs to the fake website. HonestApply (the extension) never runs it and never clicks its buttons.

const steps = document.querySelectorAll(".step");                                     // the 4 <section class="step">
const barItems = document.querySelectorAll('[data-automation-id="progressBar"] li');  // the 4 items of the progress bar
const backButton = document.querySelector('[data-automation-id="pageFooterBackButton"]');
const nextButton = document.querySelector('[data-automation-id="pageFooterNextButton"]');
let current = 0;                                                                      // the step that is open (0 = first)

// Show step number n and hide the others.
function showStep(n) {
  current = n;
  steps.forEach((step, i) => { step.hidden = i !== n; });

  // Real Workday marks every step of the bar as Completed, Active or Inactive: do the same.
  barItems.forEach((item, i) => {
    const state = i < n ? "Completed" : i === n ? "Active" : "Inactive";
    const words = i < n ? "completed step " : i === n ? "current step " : "step ";
    item.setAttribute("data-automation-id", "progressBar" + state + "Step");
    item.querySelector("label").textContent = words + (i + 1) + " of " + steps.length;
  });

  const isReview = n === steps.length - 1;
  if (isReview) buildReview();
  nextButton.textContent = isReview ? "Submit" : "Save and Continue";
  backButton.hidden = n === 0;
  window.scrollTo(0, 0);
}

// The answer in one field, as text.
function valueOf(field) {
  const dateParts = field.querySelectorAll('[data-automation-id^="dateSection"]');   // month and year boxes
  if (dateParts.length > 0) {
    return Array.from(dateParts).map((part) => part.value).filter((value) => value !== "").join("/");
  }
  if (field.querySelector('[data-automation-id="multiSelectContainer"]')) {          // a list you search: the chosen entries
    return Array.from(field.querySelectorAll('[data-automation-id="selectedItem"]')).map((chip) => chip.textContent).join(", ");
  }
  const menu = field.querySelector('button[aria-haspopup="listbox"]');                // a dropdown: the text on its button
  if (menu) return menu.textContent === "Select One" ? "" : menu.textContent;
  if (field.querySelector('input[type="radio"]')) {                                   // round buttons: the label of the chosen one
    const chosen = field.querySelector('input[type="radio"]:checked');
    return chosen ? field.querySelector('label[for="' + chosen.id + '"]').textContent : "";
  }
  const input = field.querySelector("input, textarea");
  if (input.type === "checkbox") return input.checked ? "Yes" : "No";
  if (input.type === "file") return input.files.length > 0 ? input.files[0].name : "";
  return input.value;
}

// Review page: list every question of the first three steps with its answer.
function buildReview() {
  const list = document.getElementById("reviewList");
  list.textContent = "";                                 // empty the old list
  for (let i = 0; i < steps.length - 1; i++) {
    const heading = document.createElement("h4");
    heading.textContent = steps[i].querySelector("h3").textContent;
    list.append(heading);
    steps[i].querySelectorAll(".field").forEach((field) => {
      const row = document.createElement("p");
      const question = field.querySelector("legend, label").textContent.replace("*", "").trim();
      const panel = field.closest(".panel");             // e.g. the "Work Experience 1" box, if the field is in one
      const prefix = panel ? panel.querySelector("h5").textContent + ", " : "";
      row.textContent = prefix + question + ": " + (valueOf(field) || "(empty)");
      list.append(row);
    });
  }
}

// ---------- lists you search (Skills, Field of Study), like on Workday ----------
// Workday has its own dictionary: the names are its names, not the CV's. These two lists are invented, with the same kind of traps.
const LISTS = {
  skills: ["Apache Spark", "Bloomberg Software", "Bloomberg Terminal", "Data Analysis", "Data Analytics", "Excel Macros", "Git", "GitHub",
           "GitLab", "LaTeX Typesetting", "Matplotlib", "Microsoft Excel", "Microsoft Office", "Microsoft Power BI",
           "Microsoft Power BI Desktop", "NumPy", "Pandas Python Library", "PostgreSQL", "PROC SQL", "PySpark", "Python",
           "Python (Programming Language)", "Python Frameworks", "R Programming", "scikit-learn", "SQL", "SQL Profiler", "Statistics",
           "Tableau"],
  fieldOfStudy: ["Business Administration and Management", "Computer Science", "Data Analytics", "Data Science", "Economics", "Finance",
                 "Management", "Mathematics", "Statistics"],
};

// Make one list work: typing, results, chosen entries.
function setUpList(container) {
  const names = LISTS[container.dataset.list];
  const chips = container.querySelector(".chips");
  const search = container.querySelector("input");
  const results = container.querySelector(".results");

  // Choose an entry, or remove it if it is already chosen.
  function toggle(name) {
    const chosen = Array.from(chips.children).find((chip) => chip.textContent === name);
    if (chosen) {
      chosen.remove();
    } else {
      const chip = document.createElement("span");
      chip.setAttribute("data-automation-id", "selectedItem");
      chip.textContent = name;
      const remove = document.createElement("span");           // the x that takes the entry out again, as on Workday
      remove.setAttribute("data-automation-id", "DELETE_charm");
      remove.addEventListener("click", () => chip.remove());
      chip.append(remove);
      chips.append(chip);
    }
  }

  // Show the entries whose name contains what was typed.
  function showResults() {
    const typed = search.value.trim().toLowerCase();
    results.textContent = "";
    const found = names.filter((name) => name.toLowerCase().includes(typed));
    for (const name of found) {
      const row = document.createElement("div");
      row.setAttribute("data-automation-id", "promptLeafNode");
      const option = document.createElement("div");
      option.setAttribute("data-automation-id", "promptOption");
      option.textContent = name;
      row.append(option);
      row.addEventListener("click", () => toggle(name));
      results.append(row);
    }
    if (found.length === 0) results.textContent = "No Items.";
    results.hidden = false;
  }

  search.addEventListener("click", showResults);               // a click in the box opens the list, with every entry that fits
  search.addEventListener("keydown", (event) => {
    if (event.key === "Enter") setTimeout(() => {              // real Workday answers after a moment, so the mock waits too
      const typed = search.value.trim().toLowerCase();
      const found = names.filter((name) => name.toLowerCase().includes(typed));
      const chosen = Array.from(chips.children).some((chip) => chip.textContent === found[0]);
      // Like real Workday: when only one entry fits what was typed, the list chooses it by itself and shows no results.
      if (typed !== "" && found.length === 1 && !chosen) {
        toggle(found[0]);
        results.hidden = true;
      } else {
        showResults();
      }
    }, 300);
    if (event.key === "Escape") results.hidden = true;
  });
}
document.querySelectorAll('[data-automation-id="multiSelectContainer"]').forEach(setUpList);

// ---------- dropdowns, like on Workday: a button that opens a list of options ----------
let openMenu = null;                                           // { button, list } while a dropdown is open
let menuCount = 0;                                             // to give every list its own id

function closeMenu() {
  if (!openMenu) return;
  openMenu.list.remove();
  openMenu.button.removeAttribute("aria-expanded");
  openMenu.button.removeAttribute("aria-controls");
  openMenu = null;
}

// Make one dropdown work.
function setUpDropdown(button) {
  menuCount = menuCount + 1;
  const number = menuCount;
  button.addEventListener("click", (event) => {
    event.stopPropagation();                                   // so the "click anywhere else" below does not close it at once
    const wasOpen = openMenu !== null && openMenu.button === button;
    closeMenu();
    if (wasOpen) return;                                       // a second click on the button closes its list

    const list = document.createElement("ul");                 // the list is built now, and put at the end of the page
    list.setAttribute("role", "listbox");
    list.id = "menu" + number;
    for (const name of ["Select One"].concat(button.dataset.options.split("|"))) {
      const option = document.createElement("li");
      option.setAttribute("role", "option");
      option.textContent = name;
      if (name === "Select One") {
        option.setAttribute("aria-disabled", "true");
      } else {
        option.addEventListener("click", () => { button.textContent = name; button.value = name; closeMenu(); });
      }
      list.append(option);
    }
    const place = button.getBoundingClientRect();              // show it right under the button
    list.style.top = (place.bottom + window.scrollY) + "px";
    list.style.left = place.left + "px";
    list.style.width = place.width + "px";
    document.body.append(list);
    button.setAttribute("aria-expanded", "true");
    button.setAttribute("aria-controls", list.id);
    openMenu = { button: button, list: list };
  });
}
document.querySelectorAll('button[aria-haspopup="listbox"]').forEach(setUpDropdown);
document.addEventListener("click", closeMenu);                 // a click anywhere else closes the open dropdown

// ---------- sections that start empty, like on Workday: "Add" opens one more entry ----------
let nextNumber = 107;                                          // Workday gives every entry a number of its own; so does the mock

document.querySelectorAll('[data-automation-id="add-button"]').forEach((button) => {
  button.addEventListener("click", () => {
    const section = button.closest('[role="group"]');
    const panels = section.querySelector(".panels");
    const position = panels.children.length + 1;               // 1 for the first entry of this section, 2 for the second…
    const html = document.getElementById("template-" + section.dataset.template).innerHTML
      .replaceAll("{N}", nextNumber).replaceAll("{P}", position);
    nextNumber = nextNumber + 1;
    panels.insertAdjacentHTML("beforeend", html);
    const panel = panels.lastElementChild;                     // the new entry: make its lists and dropdowns work
    panel.querySelectorAll('[data-automation-id="multiSelectContainer"]').forEach(setUpList);
    panel.querySelectorAll('button[aria-haspopup="listbox"]').forEach(setUpDropdown);
    button.textContent = "Add Another";
  });
});

nextButton.addEventListener("click", () => {
  if (current < steps.length - 1) showStep(current + 1);
  else document.getElementById("submitMessage").hidden = false;   // "Submit" in the mock sends nothing
});
backButton.addEventListener("click", () => showStep(current - 1));

showStep(0);
