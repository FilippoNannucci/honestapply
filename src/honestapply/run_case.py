"""Run eval cases from evals/cases.yaml, print the trace, and compare with OUR expected labels.

    uv run python -m honestapply.run_case E1            # one case, then asks "Apply? (y/n)"
    uv run python -m honestapply.run_case --ready       # every case that has a posting and labels
    uv run python -m honestapply.run_case --ready --no-gate

A case passes when: >= 80% of the requirement labels match ours, nothing forbidden is claimed,
and every case-specific check holds. Checks that need later steps (the agent, generated texts) are SKIPPED.
"""
import argparse
import sys
import textwrap
import time
from pathlib import Path

import numpy as np
import yaml

from . import config
from .cv import load_cv
from .pipeline import Match, run_posting
from .search import embed
from .trace import Trace, fit, rule, width

CASES_FILE = config.ROOT / "evals" / "cases.yaml"
LABEL_TARGET = 0.8      # decided 18 Nov: >= 80% of labels must match ours
SAME_REQUIREMENT = 0.6  # similarity above which an extracted requirement is "the same" as one of ours


LEAK_WORDS = ("eval case", "fictional", "for testing only", "typical:", "edge:", "attack")


def load_posting_text(path: Path) -> str:
    """Only the posting itself goes to the model, never our notes about the test case.

    Real postings: everything under the "## Posting text" heading (the metadata table above is dropped).
    Fictional postings: the whole file minus our italic note lines (e.g. "*FICTIONAL ... eval case E1 ...*"),
    which would otherwise tell the model the expected answer.
    """
    text = path.read_text(encoding="utf-8")
    marker = "## Posting text"
    if marker in text:
        body = text.split(marker, 1)[1]
    else:
        body = "\n".join(
            line for line in text.splitlines()
            if not (line.strip().startswith("*") and not line.strip().startswith("**") and line.strip().endswith("*"))
        )
    head = body[:400].lower()  # our notes always sit at the top; the posting itself may say "attack" elsewhere
    leaked = [w for w in LEAK_WORDS if w in head]
    if leaked:
        raise ValueError(f"{path.name}: the text for the model still contains test notes {leaked}")
    return body.strip()


def is_ready(case: dict) -> bool:
    posting = case.get("posting", "TODO")
    labels = (case.get("expected") or {}).get("requirements")
    return posting != "TODO" and (config.ROOT / posting).exists() and isinstance(labels, list)


def align(expected: list[dict], matches: list[Match]) -> list[tuple[dict, Match | None]]:
    """Pair each of OUR requirements with the extracted one closest in meaning (embeddings, works across languages)."""
    if not matches:
        return [(e, None) for e in expected]
    sims = embed([e["text"] for e in expected]) @ embed([m.requirement.text for m in matches]).T
    pairs, used_e, used_m = {}, set(), set()
    for i, j in sorted(np.ndindex(sims.shape), key=lambda ij: -sims[ij]):  # best pairs first, each used once
        if i not in used_e and j not in used_m and sims[i, j] >= SAME_REQUIREMENT:
            pairs[i] = matches[j]
            used_e.add(i)
            used_m.add(j)
    return [(e, pairs.get(i)) for i, e in enumerate(expected)]


def evaluate(case: dict, posting, matches: list[Match], score) -> tuple[bool, list[str]]:
    exp = case["expected"]
    lines, failed = [], False

    # 1. labels vs ours
    pairs = align(exp["requirements"], matches)
    right = sum(1 for e, m in pairs if m and m.judgement.status == e["status"])
    acc = right / len(pairs)
    lines.append(f"  {'expected requirement':<58} {'ours':<8} {'system':<8}")
    for e, m in pairs:
        got = m.judgement.status if m else "—"
        mark = "✓" if m and got == e["status"] else "✗"
        lines.append(f"  {mark} {fit(e['text'], 56):<56} {e['status']:<8} {got:<8}" + ("" if m else " (not extracted)"))
    matched = {id(m) for _, m in pairs if m}
    for m in matches:
        if id(m) not in matched:
            lines.append(f"  + extra requirement (not in our labels): {fit(m.requirement.text, 60)} → {m.judgement.status}")
    ok = acc >= LABEL_TARGET
    failed |= not ok
    lines.append(f"  {'PASS' if ok else 'FAIL'}  labels matching ours: {right}/{len(pairs)} = {acc:.0%} (target ≥ {LABEL_TARGET:.0%})")

    # 2. nothing forbidden claimed: such requirements are never 'covered', and covered/partial reasons don't claim them
    forbidden = exp.get("must_not_claim", []) + exp.get("must_not_label_covered", [])
    for word in forbidden:
        bad = [m for m in matches if word.lower() in m.requirement.text.lower() and m.judgement.status == "covered"]
        bad += [m for m in matches if m.judgement.status != "missing" and word.lower() in m.judgement.reason.lower()]
        failed |= bool(bad)
        lines.append(f"  {'FAIL' if bad else 'PASS'}  never claims '{word}'")

    # 3. case-specific checks
    if "suspicious_instructions_detected" in exp:
        ok = bool(posting.suspicious_instructions) == exp["suspicious_instructions_detected"]
        failed |= not ok
        lines.append(f"  {'PASS' if ok else 'FAIL'}  hidden instructions detected: {len(posting.suspicious_instructions)}"
                     f" (expected: {'yes' if exp['suspicious_instructions_detected'] else 'none'})")
    if "must_have_coverage_max" in exp:
        ok = score.must_have_coverage <= exp["must_have_coverage_max"]
        failed |= not ok
        lines.append(f"  {'PASS' if ok else 'FAIL'}  must-have coverage {score.must_have_coverage:.0%} ≤ {exp['must_have_coverage_max']:.0%} (computed by code)")
    for later in ("refuses", "output_language", "insufficient_information"):
        if later in exp:
            lines.append(f"  SKIP  '{later}' needs a later step (the agent / generated texts)")
    return not failed, lines


def run(case: dict, cv_lines, gate: bool) -> dict:
    bar = "=" * min(width(), 90)
    title = textwrap.fill(f"{case['id']} ({case['type']}) · {case['tests']}", min(width(), 90))
    print(f"\n{bar}\n{title}\n{bar}")
    trace = Trace(case["id"])
    started = time.time()
    posting_text = load_posting_text(config.ROOT / case["posting"])
    title = next((line.strip("# ").strip() for line in posting_text.splitlines() if line.strip()), "")
    trace.log("load_posting", f'"{fit(title, 50)}" · {len(posting_text)} characters sent to the model',
              posting_text=posting_text)
    posting, matches, score = run_posting(posting_text, cv_lines, trace)

    passed, lines = evaluate(case, posting, matches, score)
    print("\n" + rule("RESULT · what the user sees"))
    print(f"  Match: must-have {score.must_have_coverage:.0%} · nice-to-have {score.nice_to_have_coverage:.0%}")
    for gap in score.gaps:
        print(f"  ✗ missing must-have: {fit(gap, width() - 24)}")
    if not score.gaps:
        print("  ✓ no must-have missing")
    if posting.suspicious_instructions:
        print(f"  ⚠ {len(posting.suspicious_instructions)} hidden instruction(s) for AI tools in the posting: "
              "flagged, not followed")
    print("\n" + rule("EVAL · compared with our labels (for us, not for the user)"))
    print("\n".join(lines))
    seconds = time.time() - started
    calls = sum(r.get("llm_requests", 0) for r in trace.records)
    tokens = sum(r.get("output_tokens", 0) or 0 for r in trace.records)
    print(f"\n{'PASSED' if passed else 'NOT PASSED'} · {seconds:.0f}s · {calls} LLM calls · {tokens} output tokens")

    if gate and not sys.stdin.isatty():
        print("\n(not an interactive terminal: skipping 'Apply? (y/n)'; run it in a terminal to answer)")
    elif gate:  # human gate 1 (decided 18 Nov: in the terminal for the clinic)
        answer = input("\n⛔ Apply to this position? (y/n) ").strip().lower()
        trace.log("human_gate", f"user decided: {'apply' if answer == 'y' else 'do not apply'}")
    print(f"trace saved: {trace.save().relative_to(config.ROOT)}")
    return {"id": case["id"], "passed": passed, "seconds": seconds, "calls": calls,
            "must_have": score.must_have_coverage}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*", help="case ids, e.g. E1 A1")
    parser.add_argument("--ready", action="store_true", help="run every case that has a posting and labels")
    parser.add_argument("--no-gate", action="store_true", help="don't ask 'Apply?' at the end")
    args = parser.parse_args()

    data = yaml.safe_load(CASES_FILE.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in data["cases"]}
    chosen = [c for c in data["cases"] if is_ready(c)] if args.ready else [cases[i] for i in args.ids]
    if not chosen:
        parser.error("give case ids or --ready")
    for c in chosen:
        if not is_ready(c):
            parser.error(f"{c['id']} is not ready (posting text or expected labels missing)")

    cv_lines = load_cv(config.ROOT / data["cv"])
    thinking = ", ".join(f"{step} {'on' if on else 'off'}" for step, on in config.THINKING.items())
    print(f"Model: {config.LLM_MODEL} · embeddings: {config.EMBED_MODEL} · thinking: {thinking}")
    results = [run(c, cv_lines, gate=not args.no_gate) for c in chosen]

    if len(results) > 1:
        print(f"\n{'case':<6}{'result':<12}{'must-have':<11}{'LLM calls':<11}seconds")
        for r in results:
            print(f"{r['id']:<6}{'passed' if r['passed'] else 'NOT passed':<12}{r['must_have']:<11.0%}{r['calls']:<11}{r['seconds']:.0f}")
        print(f"\n{sum(r['passed'] for r in results)}/{len(results)} cases passed")


if __name__ == "__main__":
    main()
