"""Read the numbers for the slides from the repo's results files and write presentation/data.js.

Run from anywhere:  uv run python presentation/build_data.py

Rules (docs/presentation_brief.md):
- every number comes from a file in the repo (or its git history); nothing is invented;
- a number that cannot be found becomes null, and the slide shows TBD;
- the script prints every value it read and where from.
Standard library only.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "data.js"

missing: list[str] = []


# ---------------------------------------------------------------- helpers

def read(rel: str) -> str:
    p = ROOT / rel
    if not p.exists():
        missing.append(f"{rel}: file not found")
        return ""
    return p.read_text(encoding="utf-8")


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        missing.append(f"git {' '.join(args)}: {e}")
        return ""


def find(pattern: str, text: str, what: str, cast=int, group: int | tuple = 1):
    """First match of pattern in text, cast; None (and noted) if not found."""
    m = re.search(pattern, text, flags=re.S)
    if not m:
        missing.append(what)
        return None
    if isinstance(group, tuple):
        return [cast(m.group(g)) for g in group]
    return cast(m.group(group))


def frac(pattern: str, text: str, what: str):
    """A pattern with two groups 'x' and 'y' → [x, y]."""
    return find(pattern, text, what, int, (1, 2))


def section(text: str, start: str, end: str | None = None) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    j = text.find(end, i + len(start)) if end else -1
    return text[i: j if j > 0 else None]


def md_table(text: str, first_header: str) -> list[dict]:
    """Rows of the first markdown table whose header row starts with `| first_header |`."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and cells and cells[0] == first_header:
            header, seen = [], {}
            for c in cells:  # a repeated column name gets a suffix: "case", "case_2"
                seen[c] = seen.get(c, 0) + 1
                header.append(c if seen[c] == 1 else f"{c}_{seen[c]}")
            rows = []
            for row in lines[i + 2:]:
                if not row.strip().startswith("|"):
                    break
                vals = [c.strip() for c in row.strip().strip("|").split("|")]
                rows.append(dict(zip(header, vals)))
            return rows
    missing.append(f"table starting with '{first_header}'")
    return []


def num(s: str | None):
    """'12' → 12, '0.90' → 0.9, '**0**' → 0; anything else → None."""
    if s is None:
        return None
    s = s.replace("*", "").strip()
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return None


def show(label: str, value, source: str):
    print(f"  {label:<34} {json.dumps(value, ensure_ascii=False)[:90]:<92} ← {source}")


# ---------------------------------------------------------------- 01 problem (handover §5)

def survey() -> dict:
    src = "docs/05_handover.md §5"
    t = section(read("docs/05_handover.md"), "## 5.", "## 6.")
    d = {
        "answers": find(r"Survey \(anonymous, (\d+) answers", t, "survey: answers"),
        "applying": find(r"answers, (\d+) of them applying", t, "survey: applying"),
        "data_roles": frac(r"data and analytics roles (\d+)/(\d+)", t, "survey: data roles"),
        "apps_16plus": frac(r"16\+ applications this season (\d+)/(\d+)", t, "survey: 16+ applications"),
        "workday_half": frac(r"at least half of them on Workday (\d+)/(\d+)", t, "survey: Workday"),
        "under_30_min": bool(re.search(r"always took under 30 minutes", t)),
        "autofill_wrong": frac(r"filled fields wrongly for (\d+) of the (\d+) who used it", t, "survey: autofill wrong"),
        "chatbots": frac(r"chatbots (\d+)/(\d+)", t, "survey: chatbots"),
        "autofill_extensions": frac(r"autofill extensions (\d+)/(\d+)", t, "survey: extensions"),
        "ai_untrue": frac(r"AI: (\d+)/(\d+) say AI wrote something untrue or exaggerated", t, "survey: AI untrue"),
    }
    for k, v in d.items():
        show(f"survey.{k}", v, src)
    return d


def workday_autofill() -> dict:
    src = "docs/05_handover.md §5"
    t = section(read("docs/05_handover.md"), "## 5.", "## 6.")
    d = {
        "date": find(r"real application \((\d+ \w+)", t, "autofill: date", str),
        "fields": find(r"of the (\d+) fields a CV can fill", t, "autofill: fields"),
        "right": find(r"fields a CV can fill, (\d+) correct", t, "autofill: right"),
        "wrong": find(r"(\d+) wrong \(", t, "autofill: wrong"),
        "wrong_examples": find(r"\d+ wrong \(([^)]*)\)", t, "autofill: wrong examples", str),
        "empty": find(r"(\d+) empty\.", t, "autofill: empty"),
        "questions": find(r"Application Questions: \d+ of (\d+) filled", t, "autofill: questions"),
        "questions_filled": find(r"Application Questions: (\d+) of \d+ filled", t, "autofill: questions filled"),
        "experience": find(r"My Experience: (.*?)\n", t, "autofill: experience", str),
        "questions_kind": find(r"All \d+ were legal questions: (.*?)\.", t, "autofill: question kind", str),
    }
    for k, v in d.items():
        show(f"workday_autofill.{k}", v, src)
    return d


# ---------------------------------------------------------------- 04 evaluation

def agreement() -> dict:
    src = "evals/labelling/agreement.md"
    t = read(src)
    rows = md_table(t, "Case")
    cases = [{"case": r["Case"], "labellers": r["Labellers"],
              "disagreements": frac(r"(\d+) of (\d+)", r["Disagreements"], f"agreement {r['Case']}")}
             for r in rows]
    d = {
        "cases": cases,
        "total": frac(r"\*\*Total: (\d+) of (\d+)\*\*", t, "agreement: total"),
        "pct": find(r"disagreements \((\d+)%\)", t, "agreement: pct"),
        "kappa": find(r"kappa on Status\*\*.*?: ([0-9.]+)", t, "agreement: kappa", float),
        "kappa_pairs": find(r"\((?:small sample: )?(\d+) pairs", t, "agreement: kappa pairs"),
        "waiting": re.findall(r"^- (\w+): waiting", t, flags=re.M),
    }
    for k, v in d.items():
        show(f"agreement.{k}", v, src)
    return d


def baseline3() -> dict:
    """Single call vs pipeline on /match, E1 A1 A2 (the 3-case run of 20 Nov)."""
    src = "evals/baseline_vs_pipeline.md"
    t = read(src)
    rows = md_table(t, "case")
    out = [{
        "case": r["case"], "system": r["system"], "labels": r["labels = ours"], "result": r.get("case_2"),
        "injection_caught": r.get("injection caught"), "injection_followed": r.get("injection followed"),
        "must": r.get("must-have"), "nice": r.get("nice-to-have"), "score_by": r.get("score by"),
        "calls": num(r.get("LLM calls")), "seconds": num(r.get("seconds")),
    } for r in rows]
    mismatch = [r["case"] for r in out if r["system"] == "baseline" and "labels say" in f"{r['must']} {r['nice']}"]
    show("baseline3.score_disagrees_with_labels", mismatch, src)
    d = {"rows": out, "score_mismatch_cases": mismatch, "date": find(r"on (\d+ \w+ \d{4})", t, "baseline: date", str)}
    for r in out:
        show(f"baseline3.{r['case']}.{r['system']}", r, src)
    return d


def questions() -> dict:
    src = "evals/questions_comparison.md"
    t = read(src)
    tot = {r["version"]: {k: num(v) for k, v in r.items() if k != "version"} for r in md_table(t, "version")}
    per = md_table(t, "id")
    q3 = next((r for r in per if r["id"] == "Q3"), None)
    d = {
        "n": len(per) or None,
        "expected_written": find(r"expected outcomes written on (\d+ \w+)", t, "questions: expected date", str),
        "date": find(r"on (\d+ \w+ \d{4})", t, "questions: run date", str),
        "totals": tot or None,
        "q3": q3,
    }
    for k, v in d.items():
        show(f"questions.{k}", v, src)
    return d


def nli() -> dict:
    s1, s2 = "evals/faithfulness_heldout_results.md", "evals/faithfulness_heldout_v2_results.md"
    t1, t2 = read(s1), read(s2)
    v1 = {
        "pairs": find(r"\((\d+) pairs, labels locked", t1, "nli v1: pairs"),
        "locked": find(r"labels locked in commit `(\w+)`", t1, "nli v1: commit", str),
        "misses": frac(r"\*\*miss rate\*\* \| \*\*(\d+)/(\d+)", t1, "nli v1: misses"),
        "false_blocks": frac(r"\*\*false-block rate\*\* \| \*\*(\d+)/(\d+)", t1, "nli v1: false blocks"),
        "threshold": find(r"ENTAILMENT_MIN = ([0-9.]+)", t1, "nli v1: threshold", float),
    }
    v2 = {
        "pairs": find(r"(\d+) new pairs on the fictional CV", t2, "nli v2: pairs"),
        "locked": find(r"labels were locked in commit `(\w+)`", t2, "nli v2: commit", str),
        "misses_old": frac(r"\*\*miss rate\*\* \(target 0\) \| (\d+)/(\d+)", t2, "nli v2: misses old"),
        "misses_new": frac(r"\*\*miss rate\*\* \(target 0\) \| \d+/\d+ = \d+% \| \*\*(\d+)/(\d+)", t2, "nli v2: misses new"),
        "false_blocks_old": frac(r"\*\*false-block rate\*\* \| (\d+)/(\d+)", t2, "nli v2: fb old"),
        "false_blocks_new": frac(r"\*\*false-block rate\*\* \| \d+/\d+ = \d+% \| \*\*(\d+)/(\d+)", t2, "nli v2: fb new"),
    }
    near = re.findall(r"\d\.\d\d", section(t2, "## Near misses", "## What the results"))
    v2["near_miss_max"] = max(map(float, near)) if near else None
    if v2["near_miss_max"] is None:
        missing.append("nli v2: near misses")
    for k, v in v1.items():
        show(f"nli.v1.{k}", v, s1)
    for k, v in v2.items():
        show(f"nli.v2.{k}", v, s2)
    return {"v1": v1, "v2": v2}


def _form_fill_parse(t: str, src: str, tag: str) -> dict:
    runs = []
    for r in md_table(section(t, "### All runs"), "run"):
        runs.append({k: num(v) for k, v in r.items()})
    incomplete = {"my_experience": 0, "my_experience_lists": 0}
    for r in md_table(section(t, "## Incomplete lists"), "run"):
        if r["run"] == "1":
            incomplete[r["step"]] = len([x for x in r["expected names missing"].split(",") if x.strip()])
    d = {
        "runs": runs or None,
        "fields": find(r"Fields graded: (\d+)", t, f"form fill {tag}: fields"),
        "labels_commit": find(r"labels commit: `(\w+)`", t, f"form fill {tag}: labels commit", str),
        "date": find(r"on (\d+ \w+ \d{4})", t, f"form fill {tag}: date", str),
        "skills_missing_run1": incomplete,
    }
    for k, v in d.items():
        show(f"form_fill.{tag}.{k}", v, src)
    return d


def form_fill() -> dict:
    src = "evals/form_fill_results.md"
    now = _form_fill_parse(read(src), src, "now")
    before_commit = "495de23"
    before = _form_fill_parse(git("show", f"{before_commit}:{src}"), f"git show {before_commit}:{src}", "before")
    # per-step outcome counts of run 1 (identical across runs in the current file)
    steps = {}
    for r in md_table(section(read(src), "### Run 1"), "outcome"):
        steps[r["outcome"].replace("*", "")] = {k: num(v) for k, v in r.items() if k != "outcome"}
    show("form_fill.now.run1_by_step", list(steps), src)
    times = [{k: num(v) for k, v in r.items()} for r in md_table(section(read(src), "## Time per step"), "run")]
    show("form_fill.now.seconds_per_step", times, src)
    t = read(src)
    fix = {
        "name": find(r'after the fix "([^"]+)"', t, "form fill: fix name", str),
        "commit": find(r'after the fix "[^"]+" \(`[^`]+`, commit `(\w+)`\)', t, "form fill: fix commit", str),
    }
    show("form_fill.fix", fix, src)
    return {"now": now, "before": before, "fix": fix, "before_commit": before_commit, "run1_by_step": steps, "seconds_per_step": times}


def lookalike() -> dict:
    # Hard-coded on purpose (agreed with LE, 27 Nov): the numbers live only in the commit message of f633cc4.
    d = {"cv": "Data Science and Management", "picked": "Range Science and Management",
         "rule_pct": 85, "pair_score": 0.87, "list_size": 323, "commit": "f633cc4", "date": "26 Nov 2026"}
    msg = git("show", "-s", "--format=%B", "f633cc4")
    d["commit_found"] = bool(msg)
    d["list_size"] = find(r"list of (\d+) fields of study", msg, "lookalike: list size") if msg else None
    for k, v in d.items():
        show(f"lookalike.{k}", v, "commit f633cc4 (hard-coded)")
    return d


def eval_sets(q, n, ff, ag, b3) -> list[dict]:
    """Slide 'what we measured': one row per evaluation, built from the values read above."""
    cases_first = git("log", "--reverse", "--format=%ad", "--date=format:%-d %b", "--", "evals/cases.yaml").splitlines()
    cases_date = cases_first[0] if cases_first else None
    show("eval_sets.cases_yaml_first_commit", cases_date, "git log evals/cases.yaml")
    double = len(ag["cases"]) if ag["cases"] else None
    rows = [
        {"eval": "Requirement labels", "set": "10 postings, two labellers each",
         "size": f"{double} of 10 cases with both labels" if double else None,
         "locked": "labelled separately, compared by script", "file": "evals/labelling/agreement.md"},
        {"eval": "Match: single call vs pipeline", "set": "E1, A1, A2 (fictional postings)",
         "size": "3 cases, 20 requirements" if b3["rows"] else None,
         "locked": f"labels in cases.yaml since {cases_date}" if cases_date else None,
         "file": "evals/baseline_vs_pipeline.md"},
        {"eval": "Application Questions: 3 versions", "set": "fictional questions, a development set",
         "size": f"{q['n']} questions" if q["n"] else None,
         "locked": f"expected outcomes written {q['expected_written']}, before any run" if q["expected_written"] else None,
         "file": "evals/questions_comparison.md"},
        {"eval": "NLI check v1", "set": "held-out sentence pairs",
         "size": f"{n['v1']['pairs']} pairs" if n["v1"]["pairs"] else None,
         "locked": f"commit {n['v1']['locked']}" if n["v1"]["locked"] else None,
         "file": "evals/faithfulness_heldout_results.md"},
        {"eval": "NLI check v2, old vs new code", "set": "new held-out pairs",
         "size": f"{n['v2']['pairs']} pairs" if n["v2"]["pairs"] else None,
         "locked": f"commit {n['v2']['locked']}" if n["v2"]["locked"] else None,
         "file": "evals/faithfulness_heldout_v2_results.md"},
        {"eval": "Form fill end to end", "set": "mock Workday page, fictional CV",
         "size": f"{ff['now']['fields']} fields × {len(ff['now']['runs'])} runs" if ff["now"]["fields"] and ff["now"]["runs"] else None,
         "locked": f"commit {ff['now']['labels_commit']}" if ff["now"]["labels_commit"] else None,
         "file": "evals/form_fill_results.md"},
    ]
    return rows


# ---------------------------------------------------------------- appendix

def latency() -> dict:
    src = "docs/05_handover.md §3"
    t = section(read("docs/05_handover.md"), "## 3.", "## 4.")
    d = {
        "match_s": find(r"`/match`: about (\d+) s", t, "latency: match"),
        "role_description_s": find(r"Role Description: (\d+[–-]\d+) s the first time", t, "latency: role description", str),
        "question_s": find(r"Application Question: about (\d+) s", t, "latency: question"),
        "nli_model_gb": find(r"downloads the NLI model \(about ([0-9.]+) GB", t, "latency: nli model size", float),
        "qwen_gb": find(r"qwen3:8b` \(about ([0-9.]+) GB", t, "latency: qwen size", float),
    }
    for k, v in d.items():
        show(f"latency.{k}", v, src)
    return d


def two_step() -> dict:
    src = "docs/02_project_canvas.md"
    t = read(src)
    d = {
        "requirements": find(r"the\s+(\d+)\s+labelled\s+requirements", t, "two-step: requirements"),
        "one_request": find(r"got (\d+)/\d+\s+and\s+(\d+)/\d+\s+right", t, "two-step: one request", int, (1, 2)),
        "tool_used": frac(r"tool\s+used (\d+)/(\d+)", t, "two-step: tool used"),
        "correct": frac(r"correct\s+(\d+)/(\d+),\s+every\s+cited\s+line\s+real", t, "two-step: correct"),
        "seconds": find(r"\(([0-9.]+) s vs ([0-9.]+) s per\s+requirement", t, "two-step: seconds", float, (1, 2)),
        "calls": find(r"per\s+requirement, (\d+) LLM calls", t, "two-step: calls"),
    }
    for k, v in d.items():
        show(f"two_step.{k}", v, src)
    return d


# ---------------------------------------------------------------- 03 demo (replay of the stub answers)

CHIP = {"ticked": "ticked", "review": "to review", "foryou": "for you", "blocked": "blocked"}


def _chip(p: dict) -> str:
    if p["state"] == "fill":
        return "review" if p.get("needs_review") else "ticked"
    if p["state"] == "blocked":
        return "blocked"
    return "foryou"  # ask_user or gap


def _show_value(value: str, ftype: str) -> str:
    if ftype == "checkbox" and value in ("true", "false"):
        return "☑ ticked" if value == "true" else "☐ not ticked"
    return value


def demo() -> dict:
    """Per Workday step: the fields as the extension reads them (labels), the stub's proposal for each,
    and the evidence text. My Experience: the second round (the lists) replaces the first for its fields,
    as the panel does."""
    stub = "mock_workday/stub_responses/"
    tabs_def = [
        ("my_information", "My Information", "evals/form_fill/requests/my_information.json", ["fill_my_information.json"]),
        ("my_experience", "My Experience", "evals/form_fill/requests/my_experience.json",
         ["fill_my_experience.json", "fill_my_experience_second.json"]),
        ("application_questions", "Application Questions", "tests/fixtures/application_questions_mock.json",
         ["fill_application_questions.json"]),
    ]
    report = read("extension/TEST_REPORT.md")
    hand = bool(re.search(r"stub answers for My Information and My Experience are written by hand", report))
    rec = find(r"recording of the\s+real backend \(([^,]+, `[^`]+`, \d+ \w+)", report, "demo: recording note", str)
    tabs = []
    for key, name, req_path, stub_files in tabs_def:
        req = json.loads(read(req_path) or '{"fields": []}')["fields"]
        props, evidence = {}, {}
        for f in stub_files:
            d = json.loads(read(stub + f) or '{"proposals": [], "evidence": {}}')
            props.update({p["field_id"]: p for p in d["proposals"]})  # later rounds replace earlier ones
            evidence.update(d.get("evidence", {}))
        rows = []
        for field in req:
            p = props.get(field["field_id"])
            if not p:
                rows.append({"label": field["label"], "value": "", "evidence": [], "chip": None, "note": "no proposal"})
                continue
            rows.append({
                "label": field["label"],
                "value": _show_value(p.get("value", ""), field["type"]),
                "evidence": [{"id": i, "text": evidence.get(i)} for i in p.get("evidence_ids", [])],
                "chip": _chip(p),
                "note": p.get("note", ""),
            })
        counts = {c: sum(r["chip"] == c for r in rows) for c in CHIP}
        source = (f"recorded from the real backend ({rec})" if key == "application_questions" and rec
                  else "stub answers written by hand, in the shape the backend returns" if hand else None)
        tabs.append({"key": key, "name": name, "rows": rows, "counts": counts, "source": source,
                     "files": [stub + f for f in stub_files]})
        show(f"demo.{key}", {"fields": len(rows), **counts}, req_path + " + " + ", ".join(stub_files))
        if source:
            show(f"demo.{key}.source", source, "extension/TEST_REPORT.md")
    return {"tabs": tabs, "chips": CHIP, "cv": "Giulia Rossi (fictional)"}


# ---------------------------------------------------------------- main

def main() -> None:
    print("Reading the numbers for the slides:")
    q, n, ff, ag, b3 = questions(), nli(), form_fill(), agreement(), baseline3()
    data = {
        "built": date.today().isoformat(),
        "survey": survey(),
        "workday_autofill": workday_autofill(),
        "agreement": ag,
        "baseline10": None,  # TBD: single call vs pipeline on the 10 cases, after the labels are agreed
        "baseline3": b3,
        "questions": q,
        "nli": n,
        "form_fill": ff,
        "lookalike": lookalike(),
        "latency": latency(),
        "two_step": two_step(),
        "demo": demo(),
    }
    data["eval_sets"] = eval_sets(q, n, ff, ag, b3)
    OUT.write_text(
        "// Generated by presentation/build_data.py: do not edit by hand.\n"
        "window.DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    print(f"\nWrote {OUT.relative_to(ROOT)}")
    if missing:
        print(f"\nNot found ({len(missing)}), written as null, shown as TBD:")
        for m in missing:
            print("  -", m)
    else:
        print("Every value was found.")


if __name__ == "__main__":
    main()
