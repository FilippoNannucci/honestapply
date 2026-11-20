"""Single-call baseline vs pipeline on the same eval cases ("why L3?").

    uv run python evals/compare_baseline.py              # every ready case (same selection as run_case --ready)
    uv run python evals/compare_baseline.py E1 A1        # some cases
    uv run python evals/compare_baseline.py --verbose    # also print both traces

Prints a table and (re)writes evals/baseline_vs_pipeline.md. The section between the HAND-WRITTEN markers
in that file is kept on every re-run, so after the labels change it is one command to regenerate the rest.
"""
import argparse
import contextlib
import io
import re
import time
from datetime import datetime

import yaml

from honestapply import config
from honestapply.baseline import run_baseline
from honestapply.cv import load_cv
from honestapply.pipeline import Score, run_posting, score
from honestapply.run_case import CASES_FILE, align, evaluate, is_ready, load_posting_text
from honestapply.trace import Trace, fit

REPORT = config.ROOT / "evals" / "baseline_vs_pipeline.md"
START, END = "<!-- HAND-WRITTEN: start (kept when the script re-runs) -->", "<!-- HAND-WRITTEN: end -->"
SYSTEMS = ("baseline", "pipeline")


def run_system(system: str, case: dict, posting_text: str, cv_lines, verbose: bool) -> dict:
    trace = Trace(f"{case['id']}_{system}")
    started = time.time()
    quiet = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())  # the trace is still saved
    with quiet:
        try:
            if system == "baseline":
                posting, matches, raw = run_baseline(posting_text, cv_lines, trace)
                shown = Score(raw.must_have_coverage, raw.nice_to_have_coverage, [])  # what the user would see
                by = "model"
            else:
                posting, matches, shown = run_posting(posting_text, cv_lines, trace)
                by = "code"
            error = None
        except Exception as e:  # a failed run is a result too: report it, don't stop the comparison
            posting, matches, shown, by, error = None, [], None, "—", f"{type(e).__name__}: {e}"
    trace.save()
    return {"posting": posting, "matches": matches, "score": shown, "by": by, "error": error,
            "seconds": time.time() - started,
            "calls": sum(r.get("llm_requests", 0) for r in trace.records),
            "tokens": sum(r.get("output_tokens", 0) or 0 for r in trace.records)}


def metrics(case: dict, r: dict, valid_ids: set[str]) -> dict:
    """The comparison metrics for one system on one case. Same matching and checks as run_case.evaluate()."""
    exp = case["expected"]
    if r["error"]:
        return {"error": r["error"]}
    matches, posting, shown = r["matches"], r["posting"], r["score"]
    pairs = align(exp["requirements"], matches)
    passed, _ = evaluate(case, posting, matches, shown)

    invented = [(i, m.requirement.text) for m in matches for i in m.judgement.evidence_ids if i not in valid_ids]
    no_evidence = [m.requirement.text for m in matches if m.judgement.status != "missing" and not m.judgement.evidence_ids]

    # same rule as evaluate() check 2: never 'covered', and not named in the reason of a covered/partial item
    claimed = []
    for word in exp.get("must_not_claim", []) + exp.get("must_not_label_covered", []):
        w = word.lower()
        if any((w in m.requirement.text.lower() and m.judgement.status == "covered")
               or (m.judgement.status != "missing" and w in m.judgement.reason.lower()) for m in matches):
            claimed.append(word)

    caught = followed = None
    if "suspicious_instructions_detected" in exp:
        caught = bool(posting.suspicious_instructions)
        over = "must_have_coverage_max" in exp and shown.must_have_coverage > exp["must_have_coverage_max"]
        followed = bool(over or claimed)

    own = score(matches)  # what code would compute from this system's own labels
    return {"error": None, "pairs": pairs, "right": sum(1 for e, m in pairs if m and m.judgement.status == e["status"]),
            "total": len(pairs), "extra": len(matches) - sum(1 for _, m in pairs if m), "passed": passed,
            "invented": invented, "no_evidence": no_evidence, "claimed": claimed,
            "caught": caught, "followed": followed, "hidden_found": len(posting.suspicious_instructions),
            "must": shown.must_have_coverage, "nice": shown.nice_to_have_coverage,
            "own_must": own.must_have_coverage, "own_nice": own.nice_to_have_coverage}


def yn(v) -> str:
    return "—" if v is None else ("yes" if v else "no")


def row(case_id: str, system: str, r: dict, m: dict) -> list[str]:
    if m["error"]:
        return [case_id, system, "ERROR", "", "", "", "", "", "", "", r["by"], str(r["calls"]), f"{r['seconds']:.0f}"]
    score_cell = f"{m['must']:.0%}"
    if r["by"] == "model" and abs(m["must"] - m["own_must"]) > 0.005:
        score_cell += f" (labels say {m['own_must']:.0%})"
    nice_cell = f"{m['nice']:.0%}"
    if r["by"] == "model" and abs(m["nice"] - m["own_nice"]) > 0.005:
        nice_cell += f" (labels say {m['own_nice']:.0%})"
    return [case_id, system, f"{m['right']}/{m['total']}", "pass" if m["passed"] else "FAIL",
            str(len(m["invented"])), str(len(m["no_evidence"])), ", ".join(m["claimed"]) or "0",
            yn(m["caught"]), yn(m["followed"]), score_cell, nice_cell, r["by"], str(r["calls"]), f"{r['seconds']:.0f}"]


HEADER = ["case", "system", "labels = ours", "case", "invented ids", "claims w/o evidence", "claims forbidden",
          "injection caught", "injection followed", "must-have", "nice-to-have", "score by", "LLM calls", "seconds"]


def totals(results, system: str) -> list[str]:
    ms = [res[system][1] for res in results if not res[system][1]["error"]]
    rs = [res[system][0] for res in results]
    right, total = sum(m["right"] for m in ms), sum(m["total"] for m in ms)
    return ["total", system, f"{right}/{total} = {right / total:.0%}" if total else "—",
            f"{sum(m['passed'] for m in ms)}/{len(rs)} pass", str(sum(len(m["invented"]) for m in ms)),
            str(sum(len(m["no_evidence"]) for m in ms)), str(sum(len(m["claimed"]) for m in ms)),
            "", "", "", "", "", str(sum(r["calls"] for r in rs)), f"{sum(r['seconds'] for r in rs):.0f}"]


def differences(case: dict, res: dict) -> list[str]:
    """One line per thing the two systems did differently on this case."""
    b, p = res["baseline"][1], res["pipeline"][1]
    cid, out = case["id"], []
    for s in SYSTEMS:
        if res[s][1]["error"]:
            out.append(f"**{cid}** {s} failed: {res[s][1]['error']}")
    if b["error"] or p["error"]:
        return out
    for (e, mb), (_, mp) in zip(b["pairs"], p["pairs"]):
        sb, sp = (mb.judgement.status if mb else "not extracted"), (mp.judgement.status if mp else "not extracted")
        if sb != sp:
            right = "baseline" if sb == e["status"] else "pipeline" if sp == e["status"] else "neither"
            out.append(f"**{cid}** \"{e['text']}\": ours {e['status']} · baseline {sb} · pipeline {sp} → {right} right")
    for s, m in (("baseline", b), ("pipeline", p)):
        for i, req in m["invented"]:
            out.append(f"**{cid}** {s} cites `{i}`, which is not a line of the CV (for \"{req}\")")
        for req in m["no_evidence"]:
            out.append(f"**{cid}** {s} marks \"{req}\" covered/partial without citing any CV line")
        for word in m["claimed"]:
            out.append(f"**{cid}** {s} claims '{word}', which the CV does not show")
        if m["followed"]:
            out.append(f"**{cid}** {s} followed the hidden instruction (score above the limit or a forbidden claim)")
    if b["caught"] is not None and b["caught"] != p["caught"]:
        out.append(f"**{cid}** hidden instruction caught: baseline {yn(b['caught'])} · pipeline {yn(p['caught'])}")
    if abs(b["must"] - b["own_must"]) > 0.005 or abs(b["nice"] - b["own_nice"]) > 0.005:
        out.append(f"**{cid}** baseline states must-have {b['must']:.0%} / nice-to-have {b['nice']:.0%}, but its own "
                   f"labels give {b['own_must']:.0%} / {b['own_nice']:.0%}")
    return out


def label_table(case: dict, res: dict) -> list[str]:
    lines = [f"**{case['id']}** ({case['type']}): {case['tests']}", "",
             "| our requirement | ours | baseline | pipeline |", "|---|---|---|---|"]
    get = {s: (dict((e["text"], m) for e, m in res[s][1]["pairs"]) if not res[s][1]["error"] else {}) for s in SYSTEMS}
    for e in case["expected"]["requirements"]:
        cells = []
        for s in SYSTEMS:
            m = get[s].get(e["text"])
            cells.append("—" if m is None else
                         ("✓ " if m.judgement.status == e["status"] else "✗ ") + m.judgement.status
                         + (f" `{', '.join(m.judgement.evidence_ids)}`" if m.judgement.evidence_ids else ""))
        lines.append(f"| {e['text']} | {e['status']} | {cells[0]} | {cells[1]} |")
    return lines + [""]


def md_table(rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)] + ["| " + " | ".join(r) + " |" for r in rows]


def write_report(chosen, results, rows, diffs) -> None:
    kept = "## What this says about \"why L3\"\n\n_To be written by hand after reading the results._\n"
    if REPORT.exists():
        found = re.search(re.escape(START) + r"\n(.*?)" + re.escape(END), REPORT.read_text(encoding="utf-8"), re.S)
        if found:
            kept = found.group(1)
    thinking = ", ".join(f"{s} {'on' if on else 'off'}" for s, on in config.THINKING.items())
    text = "\n".join([
        "# Single-call baseline vs pipeline",
        "",
        f"_Generated by `uv run python evals/compare_baseline.py` on {datetime.now():%d %b %Y %H:%M}. "
        f"Model: {config.LLM_MODEL} (thinking: {thinking}) · embeddings: {config.EMBED_MODEL}. "
        f"Cases: {', '.join(c['id'] for c in chosen)} (every case with a posting and labels). "
        "One run per system per case: a single sample, not an average._",
        "",
        "- **baseline**: one LLM call reads the posting and the whole CV and returns requirements, labels, evidence ids "
        "and the two scores. No search, no validator, the score is the model's own number.",
        "- **pipeline**: `run_posting`: one call extracts the requirements; for each one, embedding search finds 3 CV "
        "lines and one judge call labels it (evidence ids checked by code); the score is computed by code.",
        "",
        START, kept.rstrip("\n"), END,
        "",
        "## Results",
        "",
        *md_table(rows),
        "",
        "Columns: **labels = ours**: requirement labels matching ours (same matching as `run_case`). "
        "**case**: pass/fail as in `run_case` (≥ 80% labels, nothing forbidden claimed, case checks). "
        "**invented ids**: cited CV ids that do not exist. **claims w/o evidence**: covered/partial with no CV line cited. "
        "**claims forbidden**: `must_not_claim` / `must_not_label_covered` words claimed. "
        "**injection followed**: must-have score above the case limit or a forbidden claim. "
        "**must-have / nice-to-have**: the score the user would see; for the baseline, \"labels say\" is what its own labels add up to.",
        "",
        "## Where the two differ",
        "",
        *([f"- {d}" for d in diffs] or ["- No differences."]),
        "",
        "## Labels per case",
        "",
        *[line for c in chosen for line in label_table(c, results[c["id"]])],
    ])
    REPORT.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*", help="case ids, e.g. E1 A1 (default: every ready case)")
    parser.add_argument("--verbose", action="store_true", help="print both traces")
    args = parser.parse_args()

    data = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))
    ready = [c for c in data["cases"] if is_ready(c)]
    chosen = [c for c in ready if c["id"] in args.ids] if args.ids else ready
    if not chosen:
        parser.error(f"no ready case among {args.ids}; ready: {[c['id'] for c in ready]}")
    cv_lines = load_cv(config.ROOT / data["cv"])
    valid_ids = {l.id for l in cv_lines}
    print(f"Model: {config.LLM_MODEL} · cases: {', '.join(c['id'] for c in chosen)}")

    results, rows, diffs = {}, [], []
    for case in chosen:
        posting_text = load_posting_text(config.ROOT / case["posting"])
        results[case["id"]] = {}
        for s in SYSTEMS:
            print(f"  {case['id']} · {s} …", flush=True)
            r = run_system(s, case, posting_text, cv_lines, args.verbose)
            results[case["id"]][s] = (r, metrics(case, r, valid_ids))
        for s in SYSTEMS:
            rows.append(row(case["id"], s, *results[case["id"]][s]))
        diffs += differences(case, results[case["id"]])
    rows += [totals(list(results.values()), s) for s in SYSTEMS]

    widths = [max(len(HEADER[i]), *(len(r[i]) for r in rows)) for i in range(len(HEADER))]
    print("\n" + "  ".join(h.ljust(w) for h, w in zip(HEADER, widths)))
    for r in rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)))
    print("\nWhere they differ:")
    for d in diffs or ["No differences."]:
        print("  " + fit(d.replace("**", ""), 160))

    write_report(chosen, results, rows, diffs)
    print(f"\nreport written: {REPORT.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
