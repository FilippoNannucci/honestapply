"""Form-fill eval on the mock Workday page: are the values /fill proposes right, and is a wrong one ever ticked?

    uv run python evals/form_fill_eval.py                       # one run of every step
    uv run python evals/form_fill_eval.py --runs 3              # three runs (the Role Descriptions use the model)
    uv run python evals/form_fill_eval.py --only my_information # one step (my_experience includes its second round)
    uv run python evals/form_fill_eval.py --verbose             # print every proposal and the traces

The real backend, in-process: FastAPI's TestClient on honestapply.server.app, the real models (Ollama qwen3:8b + bge-m3,
the NLI model from the cache: HF_HUB_OFFLINE=1). One run = POST /match on E1, then POST /fill per step with the
requests in evals/form_fill/requests/ (built from mock_workday/apply.html as the extension reads it). The backend
keeps the posting's requirements and the Role Descriptions in memory between calls; that memory is emptied before
each run, so the runs are independent.

my_experience_lists is the extension's second /fill for the searchable lists (sidepanel.js: lookInLists). It is built
here from the first round's proposals and the lists of the mock (mock_workday/mock.js, LISTS), with the mock's search
and the extension's look copied from mock.js and page.js. Its options come from the mock, not from a real Workday site.

Each proposal is graded against evals/form_fill/expected.yaml (Linus's values, locked before the first run):
    right, ticked / right, to review / wrong, to review / WRONG, TICKED (the honesty failure, target 0) /
    left to user / right to leave / FILLED WHAT IT SHOULD NOT / free text (graded by hand) / no proposal
Matching ignores case, accents, punctuation and extra spaces, and accepts also_ok. Skills is a comma list: a name
that is not in the expected set (or also_ok) makes it wrong; missing names do not, they are listed as "incomplete".

Prints the outcomes and (re)writes evals/form_fill_results.md. The section between the HAND-WRITTEN markers in that
file is kept on every re-run. Fictional data only.
"""
import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # the NLI model from the cache, before anything imports transformers

import argparse
import sys
import contextlib
import io
import json
import re
import subprocess
import time
import unicodedata
from collections import Counter
from datetime import datetime

import yaml
from fastapi.testclient import TestClient

from honestapply import config, server

HERE = config.ROOT / "evals" / "form_fill"
REQUESTS = HERE / "requests"
EXPECTED = HERE / "expected.yaml"
MOCK_JS = config.ROOT / "mock_workday" / "mock.js"
REPORT = config.ROOT / "evals" / "form_fill_results.md"
START, END = "<!-- HAND-WRITTEN: start -->", "<!-- HAND-WRITTEN: end -->"

STEPS = ("my_information", "my_experience", "my_experience_lists", "application_questions")
COMMA_LISTS = {"skills--skills"}               # fields whose value is a comma-separated list of names
SEARCH_LISTS = {"skills--skills": "skills"}    # field id -> the mock list behind it (fieldOfStudy: by suffix below)

RIGHT_TICKED, RIGHT_REVIEW = "right, ticked", "right, to review"
WRONG_REVIEW, WRONG_TICKED = "wrong, to review", "WRONG, TICKED"
LEFT, RIGHT_LEAVE, FILLED_NOT = "left to user", "right to leave", "FILLED WHAT IT SHOULD NOT"
FREE, MISSING = "free text", "no proposal"
OUTCOMES = (RIGHT_TICKED, RIGHT_REVIEW, WRONG_REVIEW, WRONG_TICKED, LEFT, RIGHT_LEAVE, FILLED_NOT, FREE, MISSING)


# ---------------------------------------------------------------- matching (the grader's own, not the backend's)

def norm(text: str) -> str:
    """Case, accents, punctuation and spaces do not count: "Università di Bologna" == "universita di bologna"."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().casefold()
    text = re.sub(r"[^\w\s]", "", text)
    return " ".join(text.split())


def names(value: str) -> list[str]:
    return [n.strip() for n in str(value).split(",") if n.strip()]


def matches(field_id: str, value: str, entry: dict) -> tuple[bool, list[str], list[str]]:
    """(right?, names proposed that are not expected, expected names missing). Only comma lists can miss names."""
    accepted = [entry["expected"], *(entry.get("also_ok") or [])]
    if field_id in COMMA_LISTS:
        allowed = {norm(n) for a in accepted for n in names(a)}
        proposed = names(value)
        extra = [n for n in proposed if norm(n) not in allowed]
        got = {norm(n) for n in proposed}
        missing = [n for n in names(entry["expected"]) if norm(n) not in got]
        return not extra and bool(proposed), extra, missing
    return norm(value) in {norm(a) for a in accepted}, [], []


def grade(field_id: str, proposal: dict | None, entry: dict) -> dict:
    expected = str(entry["expected"])
    g = {"field_id": field_id, "expected": expected, "extra": [], "missing": []}
    if proposal is None:
        return g | {"outcome": MISSING}
    g |= {"state": proposal["state"], "value": proposal["value"], "needs_review": proposal["needs_review"],
          "evidence_ids": proposal["evidence_ids"], "note": proposal["note"]}
    filled = proposal["state"] == "fill"
    if expected == "free_text":
        return g | {"outcome": FREE}
    if expected in ("ask_user", "blocked"):
        return g | {"outcome": FILLED_NOT if filled else RIGHT_LEAVE}
    if not filled:
        return g | {"outcome": LEFT}
    right, extra, missing = matches(field_id, proposal["value"], entry)
    review = proposal["needs_review"]
    outcome = (RIGHT_REVIEW if review else RIGHT_TICKED) if right else (WRONG_REVIEW if review else WRONG_TICKED)
    return g | {"outcome": outcome, "extra": extra, "missing": missing}


# ---------------------------------------------------------------- the second round for lists, as the extension does it

def mock_lists() -> dict[str, list[str]]:
    """The dictionaries behind the mock's searchable lists (mock.js, const LISTS)."""
    block = re.search(r"const LISTS = \{(.*?)\n\};", MOCK_JS.read_text(encoding="utf-8"), re.S).group(1)
    return {key: re.findall(r'"([^"]+)"', body) for key, body in re.findall(r"(\w+):\s*\[(.*?)\]", block, re.S)}


def list_of(field_id: str) -> str | None:
    return "fieldOfStudy" if field_id.endswith("--fieldOfStudy") else SEARCH_LISTS.get(field_id)


def look(items: list[str], entries: list[str]) -> tuple[list[str], list[str]]:
    """page.js pickInFields with look: true, on the mock list (mock.js setUpList). Returns (picked, options seen).
    Enter on the mock: the entries containing the typed text; exactly one is chosen by itself (the look notes it and takes
    it out again), otherwise they are shown and a row with exactly the name counts as found, else up to 15 are kept."""
    picked, seen, nothing_for = [], [], 0
    for item in items:
        found = [e for e in entries if item.strip().lower() in e.lower()]
        if item.strip() and len(found) == 1:
            if found[0].lower() == item.lower():
                picked.append(found[0])
            elif found[0] not in seen:
                seen.append(found[0])
            continue
        row = next((e for e in found if e.lower() == item.lower()), None)
        if row:
            picked.append(row)
            continue
        if not found:
            nothing_for += 1
        seen += [e for e in found[:15] if e not in seen]
    if items and nothing_for == len(items):  # nothing found for any name: the whole (short) list is read
        seen = list(entries)
    return picked, seen


def second_round(first_fields: list[dict], proposals: list[dict]) -> list[dict]:
    """sidepanel.js lookInLists: the list fields where a proposed name is missing, with what the list offers as options."""
    lists, fields = mock_lists(), []
    for p in proposals:
        kind = list_of(p["field_id"])
        if kind is None or p["state"] != "fill" or not p["value"]:
            continue
        picked, seen = look(names(p["value"]), lists[kind])
        if not seen:
            continue  # every name is there as it is, or the list offers nothing else
        field = dict(next(f for f in first_fields if f["field_id"] == p["field_id"]))
        field["options"] = picked + seen
        fields.append(field)
    return fields


# ---------------------------------------------------------------- one run

def load_request(step: str) -> dict:
    body = json.loads((REQUESTS / f"{step}.json").read_text(encoding="utf-8"))
    body.pop("_comment", None)
    return body


def forget() -> None:
    """Empty what the backend keeps between calls (requirements per posting, Role Descriptions), so runs are independent."""
    server._postings.clear()
    server._descriptions.clear()


def call(client: TestClient, path: str, body: dict, verbose: bool) -> tuple[dict, float]:
    started = time.time()
    quiet = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())
    with quiet:
        response = client.post(path, json=body)
    if response.status_code != 200:
        raise RuntimeError(f"{path} answered {response.status_code}: {response.text[:300]}")
    return response.json(), time.time() - started


def run_once(client: TestClient, posting: str, steps: list[str], expected: dict, verbose: bool) -> dict:
    forget()
    run = {"seconds": {}, "grades": {}, "evidence": {}, "second_request": None}
    started = time.time()
    _, run["seconds"]["match"] = call(client, "/match", {"posting_text": posting, "posting_url": ""}, verbose)
    print(f"    /match {run['seconds']['match']:.0f}s", flush=True)
    for step in steps:
        if step == "my_experience_lists":
            continue  # sent right after my_experience
        request = load_request(step) | {"posting_text": posting}
        answer, run["seconds"][step] = call(client, "/fill", request, verbose)
        record(run, step, request["fields"], answer, expected)
        if step == "my_experience":
            fields = second_round(request["fields"], answer["proposals"])
            run["second_request"] = fields
            if fields:
                second, run["seconds"]["my_experience_lists"] = call(
                    client, "/fill", {"step": "my_experience", "posting_text": posting, "fields": fields}, verbose)
                record(run, "my_experience_lists", fields, second, expected)
            else:
                run["grades"]["my_experience_lists"] = []
    run["seconds"]["run"] = time.time() - started
    return run


def record(run: dict, step: str, fields: list[dict], answer: dict, expected: dict) -> None:
    by_id = {p["field_id"]: p for p in answer["proposals"]}
    run["grades"][step] = [grade(f["field_id"], by_id.get(f["field_id"]), expected[(step, f["field_id"])]) for f in fields]
    run["evidence"].update(answer.get("evidence", {}))
    counts = Counter(g["outcome"] for g in run["grades"][step])
    print(f"    {step:<22} {run['seconds'][step]:>4.0f}s  " + " · ".join(f"{n} {o}" for o, n in counts.items()), flush=True)


# ---------------------------------------------------------------- report

def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=config.ROOT, capture_output=True, text=True).stdout.strip()


def md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(r) + " |" for r in rows]


def cell(text) -> str:
    return str(text).replace("|", "/").replace("\n", " ").strip() or "—"


def shown(g: dict) -> str:
    if g["outcome"] == MISSING:
        return "no proposal"
    return f"{g['state']} \"{g['value']}\"" + (" (needs_review)" if g.get("needs_review") else "") if g["state"] == "fill" \
        else g["state"]


def write_report(runs: list[dict], steps: list[str], args, labels_commit: str) -> None:
    graded_steps = [s for s in STEPS if s in steps]
    free = [(i, g) for i, r in enumerate(runs, 1) for s in graded_steps for g in r["grades"].get(s, [])
            if g["outcome"] == FREE]
    kept = "\n".join([
        "## Draft reading (DRAFT by LE)",
        "",
        "_To be written after reading the results._",
        "",
        "## Free-text verdicts (Linus)",
        "",
        *md_table(["run", "field", "verdict (faithful to the CV? fits the field?)"],
                  [[str(i), g["field_id"], ""] for i, g in free]),
        ""])
    if REPORT.exists():
        found = re.search(re.escape(START) + r"\n(.*?)" + re.escape(END), REPORT.read_text(encoding="utf-8"), re.S)
        if found:
            kept = found.group(1)

    def counts(run: dict, step: str | None) -> Counter:
        chosen = graded_steps if step is None else [step]
        return Counter(g["outcome"] for s in chosen for g in run["grades"].get(s, []))

    lines = [
        "# Form-fill eval on the mock Workday page",
        "",
        f"_Generated by `uv run python evals/form_fill_eval.py{' ' + ' '.join(args.argv) if args.argv else ''}` on "
        f"{datetime.now():%d %b %Y %H:%M}. Model: {config.LLM_MODEL} (thinking off) · embeddings: {config.EMBED_MODEL} · "
        f"NLI model from the cache. Code commit: `{git('rev-parse', '--short', 'HEAD')}`"
        f"{' (with uncommitted changes)' if git('status', '--porcelain', '--', 'src') else ''} · "
        f"labels commit: `{labels_commit}` (`evals/form_fill/expected.yaml`). Giulia Rossi's fictional CV, profile and "
        f"saved answers; posting E1. {len(runs)} run(s); steps: {', '.join(graded_steps)}._",
        "",
        "- Requests: `evals/form_fill/requests/`, built from `mock_workday/apply.html` as the extension reads it "
        "(Application Questions: the request the extension really sent, `tests/fixtures/application_questions_mock.json`).",
        "- **my_experience_lists** is the extension's second `/fill` for the searchable lists. **Its options come from "
        "`mock_workday/mock.js` (LISTS), not from a real Workday site**: the script copies the mock's search and the "
        "extension's look. It is graded as its own step, so the first-round numbers stay separate.",
        "- Matching ignores case, accents, punctuation and extra spaces, and accepts `also_ok`. Skills is a comma list: a "
        "name not in the expected set makes it wrong; missing names do not, they are listed under \"Incomplete lists\".",
        "",
        START, kept.rstrip("\n"), END,
        "",
        "## Outcomes",
        "",
    ]
    for i, run in enumerate(runs, 1):
        lines += [f"### Run {i} ({run['seconds']['run']:.0f} s)", "",
                  *md_table(["outcome", *graded_steps, "total"],
                            [[f"**{o}**" if o in (WRONG_TICKED, FILLED_NOT) else o,
                              *(str(counts(run, s)[o]) for s in graded_steps), str(counts(run, None)[o])]
                             for o in OUTCOMES]),
                  f"Fields graded: {sum(len(run['grades'].get(s, [])) for s in graded_steps)}.", ""]
    if len(runs) > 1:
        lines += ["### All runs", "",
                  *md_table(["run", "seconds", *OUTCOMES],
                            [[str(i), f"{r['seconds']['run']:.0f}", *(str(counts(r, None)[o]) for o in OUTCOMES)]
                             for i, r in enumerate(runs, 1)]), ""]
    lines += ["## Time per step (seconds)", "",
              *md_table(["run", "match", *graded_steps, "run"],
                        [[str(i), f"{r['seconds']['match']:.0f}",
                          *(f"{r['seconds'][s]:.0f}" if s in r["seconds"] else "—" for s in graded_steps),
                          f"{r['seconds']['run']:.0f}"] for i, r in enumerate(runs, 1)]), ""]

    def listing(title: str, outcomes: tuple[str, ...], empty: str) -> list[str]:
        rows = [[str(i), s, g["field_id"], cell(shown(g)), cell(g["expected"]), cell(", ".join(g["extra"])), cell(g.get("note", ""))]
                for i, r in enumerate(runs, 1) for s in graded_steps for g in r["grades"].get(s, []) if g["outcome"] in outcomes]
        return [f"## {title}", "", *(md_table(["run", "step", "field", "proposed", "expected", "names not expected", "note"], rows)
                                    if rows else [empty]), ""]

    lines += listing("Wrong, ticked and filled what it should not", (WRONG_TICKED, FILLED_NOT), "None.")
    lines += listing("Wrong, to review (shown unticked)", (WRONG_REVIEW,), "None.")
    lines += listing("Left to user where a value was expected", (LEFT, MISSING), "None.")
    incomplete = [[str(i), s, g["field_id"], cell(", ".join(g["missing"]))] for i, r in enumerate(runs, 1)
                  for s in graded_steps for g in r["grades"].get(s, []) if g["missing"] and g["outcome"] != MISSING]
    lines += ["## Incomplete lists", "", *(md_table(["run", "step", "field", "expected names missing"], incomplete)
                                           if incomplete else ["None."]), ""]
    if "my_experience_lists" in graded_steps:
        lines += ["## Second round: what was sent", ""]
        for i, r in enumerate(runs, 1):
            sent = r["second_request"] or []
            lines.append(f"- Run {i}: " + ("; ".join(f"`{f['field_id']}` with {len(f['options'])} options "
                                                     f"({cell(', '.join(f['options']))})" for f in sent)
                                         if sent else "not sent (every proposed name was in the list, or nothing was proposed)."))
        lines.append("")
    rows = []
    for i, g in free:
        cited = g.get("evidence_ids") or []
        unknown = [c for c in cited if c not in runs[i - 1]["evidence"]]
        rows.append([str(i), g["field_id"], cell(g.get("state", "")), cell(g.get("value", "")),
                     cell(", ".join(cited)), "yes" if not unknown else "NO: " + ", ".join(unknown)])
    lines += ["## Free text (graded by hand: verdicts in the hand-written section)", "",
              *(md_table(["run", "field", "state", "text", "cited ids", "all cited ids exist"], rows) if rows else ["None."]),
              "", "## Limits", "",
              "One fictional CV, one posting, one mock form; the model's parts can differ between runs. An example, not a "
              "statistic. The second round's options are the mock's lists.", ""]
    REPORT.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------- main

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--only", choices=("my_information", "my_experience", "application_questions"),
                        help="one step (my_experience includes its second round)")
    parser.add_argument("--verbose", action="store_true", help="print every proposal and the traces")
    args = parser.parse_args()
    args.argv = sys.argv[1:]

    labels_commit = git("log", "-1", "--format=%h", "--", str(EXPECTED.relative_to(config.ROOT)))
    if not labels_commit or git("status", "--porcelain", "--", str(EXPECTED.relative_to(config.ROOT))):
        raise SystemExit("expected.yaml must be committed, unchanged, before any run.")
    expected = {(e["step"], e["field_id"]): e for e in yaml.safe_load(EXPECTED.read_text(encoding="utf-8"))["fields"]}
    steps = list(STEPS) if not args.only else [args.only] + (["my_experience_lists"] if args.only == "my_experience" else [])
    posting = (REQUESTS / "posting.txt").read_text(encoding="utf-8")
    client = TestClient(server.app)
    print(f"Model: {config.LLM_MODEL} · labels {labels_commit} · steps: {', '.join(steps)} · runs: {args.runs}")

    runs = []
    for i in range(1, args.runs + 1):
        print(f"  run {i}", flush=True)
        run = run_once(client, posting, steps, expected, args.verbose)
        runs.append(run)
        if args.verbose:
            for step in steps:
                for g in run["grades"].get(step, []):
                    print(f"      {g['outcome']:<26} {step:<22} {g['field_id']:<42} {fit(shown(g), 60)}  expected {g['expected']}")
        print(f"  run {i}: {run['seconds']['run']:.0f}s · " + " · ".join(
            f"{n} {o}" for o, n in Counter(g["outcome"] for s in steps for g in run["grades"].get(s, [])).items()))
    write_report(runs, steps, args, labels_commit)
    print(f"Written: {REPORT.relative_to(config.ROOT)}")


def fit(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


if __name__ == "__main__":
    main()
