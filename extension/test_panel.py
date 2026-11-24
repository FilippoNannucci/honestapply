"""Presses the real panel's buttons, so the whole extension can be tried without clicking by hand.

It loads this extension in Playwright's test Chromium (plain Chrome no longer loads an extension from the command line), opens the
mock posting in one window and the panel as a normal tab pointed at it (sidepanel.html?tab=<number>), then does
Check my fit -> Yes -> on each step Propose values -> Write approved values, and prints what the panel answered.

Before running it, start the mock site on port 8080 and the stub or the real backend on port 8000 (see mock_workday/README.md).
Run it from the project folder; nothing is added to pyproject.toml:

    uvx --from playwright playwright install chromium        (once, about 150 MB)
    uv run --no-project --with playwright python extension/test_panel.py

Arguments, all optional: the steps to fill ("123", "12", "2"), and "window" or "tab" for where the form opens.
"""
import json, sys
from playwright.sync_api import sync_playwright

import tempfile
from pathlib import Path

EXT = str(Path(__file__).parent.resolve())                     # this folder is the extension
PROFILE = tempfile.mkdtemp(prefix="honestapply-test-")         # a throwaway browser profile
STEPS = sys.argv[1] if len(sys.argv) > 1 else "123"
PLACE = sys.argv[2] if len(sys.argv) > 2 else "window"
PROBE = """() => { window.__probe = []; const t0 = performance.now();
  const log = (w) => window.__probe.push(Math.round(performance.now() - t0) + ' ' + w + (document.visibilityState === 'visible' ? '' : ' [' + document.visibilityState + ']'));
  for (const name of ['skills--skills', 'education-129--fieldOfStudy']) { const box = document.querySelector('[data-fkit-id="' + name + '"]'); const input = box.querySelector('input'); const results = box.querySelector('.results'); const s = name.replace(/^.*--/, '').slice(0, 6);
    input.addEventListener('keydown', (e) => log(s + ' key=' + e.key + ' val=' + input.value.slice(0, 8)), true);
    new MutationObserver(() => log(s + ' rows=' + results.querySelectorAll('[data-automation-id="promptLeafNode"]').length + ' hidden=' + results.hidden)).observe(results, { childList: true, attributes: true }); }
  document.addEventListener('click', (e) => log('click ' + (e.target.getAttribute('data-automation-id') || e.target.getAttribute('role') || e.target.tagName)), true); }"""

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(PROFILE, channel="chromium", headless=True,
                                               args=[f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"])
    worker = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker", timeout=20000)
    ext_id = worker.url.split("/")[2]
    panel = ctx.new_page()
    panel.goto(f"chrome-extension://{ext_id}/sidepanel.html")
    if PLACE == "window":     # the form in its own window, so it stays visible while the panel is used, as with a real side panel
        with ctx.expect_page() as opened:
            panel.evaluate("() => chrome.windows.create({ url: 'http://127.0.0.1:8080/job.html' })")
        page = opened.value
    else:
        page = ctx.new_page(); page.goto("http://127.0.0.1:8080/job.html")
    page.wait_for_load_state()
    tab_id = panel.evaluate("async () => (await chrome.tabs.query({ url: 'http://127.0.0.1:8080/*' }))[0].id")
    panel.goto(f"chrome-extension://{ext_id}/sidepanel.html?tab={tab_id}")
    panel.evaluate("async () => { await chrome.storage.local.clear(); await chrome.storage.local.set({ cv: { name: 'cv_giulia.md', type: 'text/markdown', base64: btoa('# Giulia Rossi') } }); }")
    panel.wait_for_function("() => document.getElementById('backend').textContent !== ''")
    out = {"extension": ext_id, "backend": panel.inner_text("#backend")}
    panel.click("#checkFit")
    panel.wait_for_function("() => document.getElementById('matchScore').textContent !== ''", timeout=200000)
    out["match"] = panel.inner_text("#matchScore")
    panel.click("#applyYes")
    page.wait_for_url("**/apply.html"); page.wait_for_load_state()

    def step(label):
        panel.evaluate("() => { document.getElementById('proposals').textContent = ''; document.getElementById('writeResult').textContent = ''; }")
        panel.click("#propose")
        panel.wait_for_function("() => document.querySelectorAll('#proposals li').length > 0", timeout=200000)
        panel.evaluate("""() => document.querySelectorAll('#proposals li > input, #proposals li > textarea').forEach((box) => {
            const question = box.closest('li').querySelector('label').innerText;
            if (box.value === '' && question.includes('?')) box.value = box.tagName === 'TEXTAREA' ? 'A test answer.' : 'yes'; })""")
        panel.click("#write")
        panel.wait_for_function("() => document.getElementById('writeResult').textContent !== ''", timeout=120000)
        out[label] = panel.inner_text("#writeResult")

    nxt = lambda: page.evaluate("() => document.querySelector('[data-automation-id=\"pageFooterNextButton\"]').click()")
    if "1" in STEPS: step("my_information")
    nxt()
    page.evaluate(PROBE)
    out["pageVisibility"] = page.evaluate("() => document.visibilityState")
    if "2" in STEPS:
        step("my_experience")
        out["skills"] = page.evaluate("() => [...document.querySelectorAll('[data-fkit-id=\"skills--skills\"] [data-automation-id=\"selectedItem\"]')].map((c) => c.innerText.trim())")
        out["degree"] = page.inner_text("#education-129--degree")
        out["file"] = page.evaluate("() => document.getElementById('resume').files.length")
        out["probe"] = page.evaluate("() => window.__probe")
    if "3" in STEPS:
        nxt(); step("application_questions")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    ctx.close()
