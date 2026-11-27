"""Print the deck to presentation/HonestApply_slides.pdf, one 16:9 page per slide, and check it.

    uv run --no-project --with playwright python presentation/export_pdf.py

Opens index.html?print in headless Chrome (the installed Google Chrome; Playwright's own Chromium if there is none)
and prints it with the page size the deck sets (1280 x 720 px). Then it checks:
  - the PDF has as many pages as the deck has slides;
  - on every slide: the title is on one line, nothing overlaps the source line or runs past the slide's edge,
    and no box has content that would need scrolling (it would be cut off on paper).
Exits with an error if a check fails. Run build_data.py first if the numbers changed.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

HERE = Path(__file__).resolve().parent
DECK = HERE / "index.html"
PDF = HERE / "HonestApply_slides.pdf"

CHECK = """(slide) => {
  const k = slide.getBoundingClientRect().width / 1280;
  const R = el => { const r = el.getBoundingClientRect(); return {t: r.top / k, b: r.bottom / k, l: r.left / k, r: r.right / k}; };
  const S = R(slide), res = [];
  const h1 = slide.querySelector('h1');
  if (h1) {
    const lines = Math.round(h1.getBoundingClientRect().height / k / parseFloat(getComputedStyle(h1).lineHeight));
    if (lines > 1) res.push('title on ' + lines + ' lines');
    if (R(h1).l - S.l + h1.scrollWidth > 1208 + 1) res.push('title too wide');
  }
  const src = slide.querySelector('.source');
  const srcTop = src ? R(src).t : S.b;
  for (const el of slide.querySelectorAll('*')) {
    if (src && (el === src || src.contains(el))) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const q = R(el);
    for (let a = el.parentElement; a && a !== slide; a = a.parentElement) {
      if (getComputedStyle(a).overflow === 'hidden') { const c = R(a); q.t = Math.max(q.t, c.t); q.b = Math.min(q.b, c.b); q.r = Math.min(q.r, c.r); }
    }
    if (q.b <= q.t) continue;
    if (q.b > srcTop - 4 && q.t < S.b) res.push('overlaps the source line: ' + (el.className || el.tagName));
    if (q.r > S.r + 1 || q.b > S.b + 1) res.push('past the slide edge: ' + (el.className || el.tagName));
    const ov = getComputedStyle(el).overflowY;
    if ((ov === 'auto' || ov === 'scroll') && el.scrollHeight > el.clientHeight + 1) res.push('content would be cut off: ' + (el.className || el.id));
  }
  return [...new Set(res)].slice(0, 4);
}"""


def launch(p):
    try:
        return p.chromium.launch(channel="chrome")
    except Error:
        return p.chromium.launch()  # needs: uv run --no-project --with playwright playwright install chromium


def main() -> None:
    with sync_playwright() as p:
        browser = launch(p)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(DECK.as_uri() + "?print")
        page.wait_for_timeout(500)
        titles = page.eval_on_selector_all(".slide", "els => els.map(e => e.getAttribute('data-title'))")
        problems = []
        for i in range(len(titles)):
            found = page.evaluate(f"(() => {{ const f = {CHECK}; return f(document.querySelectorAll('.slide')[{i}]); }})()")
            if found:
                problems.append(f"slide {i + 1} ({titles[i]}): {'; '.join(found)}")
        page.pdf(path=str(PDF), prefer_css_page_size=True, print_background=True)
        browser.close()

    pages = len(re.findall(rb"/Type\s*/Page[^s]", PDF.read_bytes()))
    print(f"Wrote {PDF.relative_to(HERE.parent)}: {pages} pages, {len(titles)} slides")
    if pages != len(titles):
        problems.append(f"page count {pages} != slide count {len(titles)}")
    if errors:
        problems.append("script errors on the page: " + "; ".join(errors))
    if problems:
        print("Problems:")
        for line in problems:
            print("  -", line)
        sys.exit(1)
    print("Checked: one page per slide, every title on one line, nothing cut off or over the source line.")


if __name__ == "__main__":
    main()
