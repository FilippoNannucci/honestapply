"""Presses the real panel's buttons, so the whole extension can be tried without clicking by hand.

It loads this extension in Playwright's test Chromium (plain Chrome no longer loads an extension from the command line), opens the
mock posting in one window and the panel as a normal tab pointed at it (sidepanel.html?tab=<number>), then does
Check my fit -> Yes -> on each step Propose values -> Write approved values. It also closes and reopens the panel once, and opens
the Voluntary Disclosures step to see the panel refuse it. At the end it prints what the panel answered and a table of numbers:
for each step, how many fields HonestApply filled and how many are left to the user.

Before running it, start the mock site on port 8080 and the stub or the real backend on port 8000 (see mock_workday/README.md).
Run it from the project folder; nothing is added to pyproject.toml:

    uvx --from playwright playwright install chromium        (once, about 150 MB)
    uv run --no-project --with playwright python extension/test_panel.py

Add the word `answers` to make it also type test answers in the panel's answer boxes and tick the proposals marked
"check this", as a user would.
Add the word `italian` to rename the first three steps in Italian on the page: the panel must still recognise them.
"""
import json
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

EXT = str(Path(__file__).parent.resolve())                     # this folder is the extension
PROFILE = tempfile.mkdtemp(prefix="honestapply-test-")         # a throwaway browser profile
TYPE_ANSWERS = "answers" in sys.argv
ITALIAN = "italian" in sys.argv                                # rename the three steps in Italian: they must still be recognised
STEPS = [("my_information", "My Information"), ("my_experience", "My Experience"), ("application_questions", "Application Questions")]

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(PROFILE, channel="chromium", headless=True,
                                               args=[f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"])
    worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=20000)
    ext_id = worker.url.split("/")[2]
    panel = ctx.new_page()
    panel.goto(f"chrome-extension://{ext_id}/sidepanel.html")
    with ctx.expect_page() as opened:      # the form in its own window, so it stays visible while the panel is used
        panel.evaluate("() => chrome.windows.create({ url: 'http://127.0.0.1:8080/job.html' })")
    page = opened.value
    page.wait_for_load_state()
    tab_id = panel.evaluate("async () => (await chrome.tabs.query({ url: 'http://127.0.0.1:8080/*' }))[0].id")
    panel_url = f"chrome-extension://{ext_id}/sidepanel.html?tab={tab_id}"
    panel.goto(panel_url)
    panel.evaluate("""async () => { await chrome.storage.local.clear(); await chrome.storage.session.clear();
        await chrome.storage.local.set({ cv: { name: 'cv_giulia.pdf', type: 'application/pdf', base64: btoa('%PDF-1.4 a test file') } }); }""")
    panel.goto(panel_url)
    panel.wait_for_function("() => document.getElementById('backend').textContent !== ''")
    refused = panel.evaluate("""async () => { await chrome.storage.local.set({ old: (await chrome.storage.local.get('cv')).cv,
            cv: { name: 'cv_giulia.md', type: 'text/markdown', base64: btoa('# Giulia Rossi') } });
        await loadCv(); const said = cvSaved.textContent + ' | offered: ' + (savedCv !== null);
        await chrome.storage.local.set({ cv: (await chrome.storage.local.get('old')).old }); await chrome.storage.local.remove('old');
        await loadCv(); return said; }""")
    out = {"backend": panel.inner_text("#backend")}
    out["a saved Markdown CV"] = refused

    panel.click("#checkFit")
    try:                                   # while the backend works, the button must show the seconds (seen only if it takes over a second)
        panel.wait_for_function("() => document.getElementById('checkFit').textContent.startsWith('Working')", timeout=2500)
        out["wait shown on the button"] = panel.inner_text("#checkFit") + " | " + panel.inner_text("#status")
    except Exception:
        out["wait shown on the button"] = "not seen: the answer came in about a second"
    panel.wait_for_function("() => document.getElementById('matchScore').textContent !== ''", timeout=200000)
    out["match"] = panel.inner_text("#matchScore")
    panel.click("#applyYes")
    page.wait_for_url("**/apply.html")
    page.wait_for_load_state()

    # Close and reopen the panel: the posting and the answer to "Apply?" must still be there.
    panel.goto(panel_url)
    panel.wait_for_function("() => !document.getElementById('fill').hidden", timeout=10000)
    out["after_reopening_the_panel"] = panel.inner_text("#matchTitle") + " | " + panel.inner_text("#decision")

    if ITALIAN:
        page.evaluate("""() => { const names = ['Mie informazioni', 'Mia esperienza', 'Domande sulla candidatura'];
            document.querySelectorAll('[data-automation-id^="progressBar"] label:last-child').forEach((label, i) => { if (names[i]) label.innerText = names[i]; }); }""")
        out["step names on the page"] = page.evaluate("() => [...document.querySelectorAll('[data-automation-id^=\"progressBar\"] label:last-child')].map((l) => l.innerText).join(', ')")

    table = []

    def fill_step(label):
        panel.evaluate("() => { document.getElementById('proposals').textContent = ''; document.getElementById('writeResult').textContent = ''; }")
        panel.click("#propose")
        panel.wait_for_function("() => document.querySelectorAll('#proposals li').length > 0", timeout=200000)
        if TYPE_ANSWERS:
            panel.evaluate("""() => document.querySelectorAll('#proposals li > input, #proposals li > textarea').forEach((box) => {
                const question = box.closest('li').querySelector('label').innerText;
                if (box.value === '' && question.includes('?')) box.value = box.tagName === 'TEXTAREA' ? 'A test answer.' : question.includes('How Did You Hear') ? 'linkedin' : 'yes'; })""")
            panel.evaluate("() => document.querySelectorAll('#proposals li.review input[type=checkbox]').forEach((box) => { box.checked = true; })")
        lines = panel.evaluate("""() => { const items = [...document.querySelectorAll('#proposals li')];
            const boxes = [...document.querySelectorAll('#proposals li > input, #proposals li > textarea')];
            return { fields: items.length, offered: items.filter((li) => li.classList.contains('fill') && !li.classList.contains('review')).length,
                     review: items.filter((li) => li.classList.contains('review')).map((li) => li.innerText.replace(/\\n/g, ' | ') + (li.querySelector('input').checked ? ' [ticked]' : ' [not ticked]')),
                     blocked: items.filter((li) => li.classList.contains('blocked')).length, boxes: boxes.length,
                     toWrite: document.querySelectorAll('#proposals input[type=checkbox]:checked').length + boxes.filter((b) => b.value !== '').length }; }""")
        result = "(nothing to write)"
        if lines["toWrite"] > 0:
            panel.click("#write")
            panel.wait_for_function("() => document.getElementById('writeResult').textContent !== ''", timeout=120000)
            result = panel.inner_text("#writeResult")
        out[label] = result
        if lines["review"]:
            out[label + ": to check (shown unticked, not written)"] = lines["review"]
        # A proposal that found no option with the same name is still the user's to fill.
        missing = 0
        if "No option with the same name for " in result:
            missing = len(result.split("No option with the same name for ")[1].split(". Choose them yourself")[0].split("; "))
        filled = lines["offered"] - missing
        to_check = len(lines["review"])
        table.append((label, lines["fields"], filled, to_check, lines["boxes"],
                      lines["fields"] - filled - to_check - lines["boxes"] - lines["blocked"], lines["blocked"]))

    def next_step():
        page.evaluate("() => document.querySelector('[data-automation-id=\"pageFooterNextButton\"]').click()")

    for key, title in STEPS:
        fill_step(title)
        if key == "my_experience":
            # The proposals for the lists arrive already with the list's own names, unticked ("check this"), at the first
            # "Propose values". A user who agrees ticks them and writes once more here; in real use it is the same single click.
            out["skills chosen by the first write (list proposals not ticked yet)"] = page.evaluate("() => [...document.querySelectorAll('[data-fkit-id=\"skills--skills\"] [data-automation-id=\"selectedItem\"]')].map((c) => c.textContent.trim()).join(', ') || '(none)'")
            out["list proposals shown at the first Propose values"] = panel.evaluate("() => [...document.querySelectorAll('#proposals li.review')].map((li) => li.querySelector('label').innerText.replace('check this', '').trim() + ' → ' + li.querySelector('.value').innerText).join(' | ')")
            panel.evaluate("() => document.querySelectorAll('#proposals li.review input[type=checkbox]').forEach((box) => { box.checked = true; })")
            panel.evaluate("() => { document.getElementById('writeResult').textContent = ''; }")
            panel.click("#write")
            panel.wait_for_function("() => document.getElementById('writeResult').textContent !== ''", timeout=60000)
            out["after ticking them and writing"] = panel.inner_text("#writeResult")
            out["fields of study on the page"] = page.evaluate("() => [...document.querySelectorAll('[data-fkit-id$=\"--fieldOfStudy\"]')].map((b) => [...b.querySelectorAll('[data-automation-id=\"selectedItem\"]')].map((c) => c.textContent.trim()).join('+') || 'empty').join(', ')")
            out["skills on the page"] = page.evaluate("() => [...document.querySelectorAll('[data-fkit-id=\"skills--skills\"] [data-automation-id=\"selectedItem\"]')].map((c) => c.textContent.trim()).join(', ')")
            out["'I am fluent' tick boxes on the page (Italian, English, Spanish)"] = page.evaluate(
                "() => [...document.querySelectorAll('[data-fkit-id$=\"--native\"] input')].map((box) => box.checked).join(', ')")
            count_entries = "() => [...document.querySelectorAll('[role=\"group\"][aria-labelledby$=\"-section\"]')].map((s) => document.getElementById(s.getAttribute('aria-labelledby')).innerText + ' ' + s.querySelectorAll('[aria-labelledby$=\"-panel\"]').length).join(', ')"
            out["entries on the page"] = page.evaluate(count_entries)
            panel.click("#propose")            # a second "Propose values" must not add anything more
            panel.wait_for_function("() => document.querySelectorAll('#proposals li').length > 0 && !document.getElementById('propose').disabled", timeout=200000)
            out["entries after a second Propose values"] = page.evaluate(count_entries) + " | note: '" + panel.inner_text("#entriesNote") + "'"
            out["skills"] = page.evaluate("() => [...document.querySelectorAll('[data-fkit-id=\"skills--skills\"] [data-automation-id=\"selectedItem\"]')].map((c) => c.innerText.trim())")
        next_step()

    # Voluntary Disclosures: the panel must refuse, and the step must stay untouched.
    panel.evaluate("() => { document.getElementById('proposals').textContent = ''; }")
    panel.click("#propose")
    panel.wait_for_function("() => document.querySelectorAll('#proposals li').length > 0", timeout=20000)
    out["Voluntary Disclosures"] = panel.inner_text("#proposals").replace("\n", " | ")
    out["Voluntary Disclosures untouched"] = page.evaluate("""() => { const step = document.querySelector('.step:not([hidden])');
        return step.querySelector('h3').innerText + ': ' + [...step.querySelectorAll('button[aria-haspopup]')].every((b) => b.innerText === 'Select One')
            + ', ' + !step.querySelector('input[type=checkbox]').checked; }""")
    out["write button on that step"] = "hidden" if panel.evaluate("() => document.getElementById('write').hidden") else "visible"

    # Arriving on the form with nothing remembered (a draft taken up again): part 2 must open, and say no posting was checked.
    panel.evaluate("async () => { await chrome.storage.session.clear(); }")
    page.goto("http://127.0.0.1:8080/apply.html")
    panel.goto(panel_url)
    panel.wait_for_function("() => !document.getElementById('fill').hidden", timeout=10000)
    out["on the form with no checked posting"] = ("part 1 result shown: " + str(not panel.evaluate("() => document.getElementById('match').hidden"))
                                                  + " | " + panel.inner_text("#noPosting").replace("\n", " "))
    panel.click("#propose")
    panel.wait_for_function("() => document.querySelectorAll('#proposals li').length > 0", timeout=200000)
    out["proposals without a posting"] = panel.inner_text("#stepName") + ": " + str(panel.evaluate("() => document.querySelectorAll('#proposals li').length")) + " lines"
    if TYPE_ANSWERS:                       # an answer typed in the panel earlier must come back by itself in the same question
        out["answer remembered without a click"] = panel.evaluate("""() => { const line = [...document.querySelectorAll('#proposals li')].find((li) => li.innerText.includes('How Did You Hear'));
            return line.querySelector('input:not([type=checkbox])').value + ' | ' + line.querySelector('.source').innerText; }""")

    print(json.dumps(out, indent=1, ensure_ascii=False))
    print("\n| Step | Fields | Filled by HonestApply | Proposed, for the user to check | Answered by the user in the panel | Left to the user in the form | Blocked |")
    print("|---|---|---|---|---|---|---|")
    for row in table:
        print("| " + " | ".join(str(cell) for cell in row) + " |")
    print("| **Total** | " + " | ".join("**" + str(sum(row[i] for row in table)) + "**" for i in range(1, 7)) + " |")
    ctx.close()
