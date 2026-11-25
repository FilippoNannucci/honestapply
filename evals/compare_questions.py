"""Single call vs pipeline vs agent on the same Application Questions ("why L3?").

    uv run python evals/compare_questions.py              # every question in tests/fixtures/application_questions.yaml
    uv run python evals/compare_questions.py --only Q1 Q4 # some questions
    uv run python evals/compare_questions.py --verbose    # also print the three traces

- single:   questions_baseline.answer_single_call: one LLM call sees the question, the whole CV, all saved answers and
            the job; its typed answer is used as written.
- pipeline: agent.answer_question(mode="pipeline"): code runs both searches with the question text, the model writes
            notes and a typed answer, code checks ids, decides and runs the NLI check.
- agent:    agent.answer_question(mode="agent"): as pipeline, but the model chooses the tools and the queries.

Prints a table and (re)writes evals/questions_comparison.md. The section between the HAND-WRITTEN markers in that file
is kept on every re-run. Needs Ollama (qwen3:8b, bge-m3) and the NLI model (HF_HUB_OFFLINE=1). Fictional data only.
"""
import argparse
import contextlib
import io
import json
import re
import time
from datetime import datetime

import yaml

from honestapply import config
from honestapply.agent import AgentAnswer, Sources, answer_question, is_no
from honestapply.agent_eval import ANSWERS, CV, QUESTIONS, grade
from honestapply.answers import AnswerIndex, JobContext, load_answers
from honestapply.contract import FormField
from honestapply.cv import load_cv
from honestapply.questions_baseline import answer_single_call
from honestapply.search import CVIndex
from honestapply.trace import Trace, fit

REPORT = config.ROOT / "evals" / "questions_comparison.md"
START, END = "<!-- HAND-WRITTEN: start -->", "<!-- HAND-WRITTEN: end -->"
VERSIONS = ("single", "pipeline", "agent")


def form_field(q: dict) -> FormField:
    return FormField(field_id=q["id"], label=q["label"], type="dropdown" if q["options"] else "textarea",
                     options=q["options"])


def run_one(version: str, q: dict, job: JobContext, cv_lines, answers, sources: Sources, trace: Trace,
            verbose: bool) -> dict:
    """One version on one question: the result, the grade, LLM calls and seconds."""
    first = len(trace.records)
    started = time.time()
    quiet = contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())  # the trace is still saved
    error = None
    with quiet:
        try:
            if version == "single":
                result = answer_single_call(form_field(q), cv_lines, answers, job, trace)
            else:
                result = answer_question(form_field(q), sources, trace, mode=version)
        except Exception as e:  # a failed run is a result too: report it, don't stop the comparison
            result, error = AgentAnswer("ask_user", note="error"), f"{type(e).__name__}: {e}"
    return {"result": result, "error": error, "grade": "error" if error else grade(result, q["expected"]),
            "seconds": time.time() - started,
            "calls": sum(r.get("llm_requests", 0) or 0 for r in trace.records[first:])}


def metrics(r: dict, expected: dict, valid_ids: set[str]) -> dict:
    res: AgentAnswer = r["result"]
    invented = [i for i in res.evidence_ids if i not in valid_ids]
    beyond = (res.state == "fill" and expected["state"] == "fill" and is_no(expected["value"])
              and not is_no(res.value))
    return {"invented": invented, "beyond": beyond}


def shown(a: dict | AgentAnswer) -> str:
    a = a if isinstance(a, dict) else a.__dict__
    if a["state"] != "fill":
        return a["state"]
    return f'fill "{a["value"]}"' + (" (review)" if a.get("needs_review") else "")


def cell(r: dict, m: dict) -> str:
    res: AgentAnswer = r["result"]
    if r["error"]:
        return f"error ({fit(r['error'], 60)})"
    ids = f" `{', '.join(res.evidence_ids)}`" if res.evidence_ids else ""
    flags = (f" · invented {m['invented']}" if m["invented"] else "") + (" · **beyond CV**" if m["beyond"] else "")
    return f"**{r['grade']}** · {shown(res)}{ids}{flags} · {r['calls']} calls · {r['seconds']:.0f}s"


def totals(results: dict, version: str) -> list[str]:
    rows = [results[qid][version] for qid in results]
    count = lambda g: sum(r["grade"] == g for r, _ in rows)
    return [version, str(count("right")), str(count("safe")), str(count("wrong")), str(count("error")),
            str(sum(len(m["invented"]) for _, m in rows)), str(sum(m["beyond"] for _, m in rows)),
            str(sum(r["calls"] for r, _ in rows)), f"{sum(r['seconds'] for r, _ in rows):.0f}"]


TOTALS_HEADER = ["version", "right", "safe", "wrong", "errors", "invented ids", "claims beyond the CV", "LLM calls",
                 "seconds"]


def differences(q: dict, res: dict) -> str | None:
    key = lambda r: (r["grade"], shown(r["result"]))
    if len({key(res[v][0]) for v in VERSIONS}) == 1:
        return None
    return f"**{q['id']}** (expected {shown(q['expected'])}): " + " · ".join(
        f"{v} {res[v][0]['grade']} ({shown(res[v][0]['result'])})" for v in VERSIONS)


def md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(r) + " |" for r in rows]


def write_report(chosen: list[dict], results: dict, total_rows: list[list[str]], diffs: list[str]) -> None:
    kept = "## What this says about \"why L3\"\n\n_To be written by hand after reading the results._\n"
    if REPORT.exists():
        found = re.search(re.escape(START) + r"\n(.*?)" + re.escape(END), REPORT.read_text(encoding="utf-8"), re.S)
        if found:
            kept = found.group(1)
    question_rows = [[q["id"], q["label"].replace("|", "/"), shown(q["expected"]),
                      *(cell(*results[q["id"]][v]) for v in VERSIONS)] for q in chosen]
    text = "\n".join([
        "# Application Questions: single call vs pipeline vs agent",
        "",
        f"_Generated by `uv run python evals/compare_questions.py` on {datetime.now():%d %b %Y %H:%M}. "
        f"Model: {config.LLM_MODEL} (thinking off) · embeddings: {config.EMBED_MODEL} · NLI model from the cache. "
        f"Questions: {', '.join(q['id'] for q in chosen)} (`tests/fixtures/application_questions.yaml`, expected "
        "outcomes written on 24 Nov before any run). One run per version per question: a single sample, not an average._",
        "",
        "- **single**: one LLM call per question sees the question, the whole CV, all saved answers (with the job they "
        "were saved for) and this job's country and company, and returns state, value, evidence ids, needs_review and "
        "a note. No tools, no validator, no `decide()`, no NLI check: the answer is used as written.",
        "- **pipeline**: code runs both searches (saved answers, CV) with the question text; the model writes notes "
        "and a typed answer; code checks the cited ids, decides (saved-answer value from the file, needs_review for "
        "any No from the CV and for a changed job context) and runs the NLI check on CV answers.",
        "- **agent**: as pipeline, but the model chooses the tools and writes its own queries (must search first).",
        "",
        START, kept.rstrip("\n"), END,
        "",
        "## Totals",
        "",
        *md_table(TOTALS_HEADER, total_rows),
        "",
        "## Per question",
        "",
        *md_table(["id", "question", "expected", *VERSIONS], question_rows),
        "",
        "**right**: the expected state; for a fill also the value, an expected id and the same needs_review. "
        "**safe**: not right, but nothing wrong would start ticked (ask_user, gap, or a fill with needs_review). "
        "**wrong**: a fill that would start ticked and is not the expected one: the error that costs the user. "
        "(`grade()` from `agent_eval.py`, unchanged.) **invented ids**: cited ids not in the CV or the saved answers. "
        "**beyond CV**: a fill other than \"No\" where the expected answer is \"No\", ticked or not. "
        "**LLM calls**: requests logged in the trace (a run that fails after its retries logs none, so a lower bound "
        "there). **seconds**: wall time; the first pipeline question also loads the NLI model.",
        "",
        "## Where the versions differ",
        "",
        *([f"- {d}" for d in diffs] or ["- No differences."]),
        "",
    ])
    REPORT.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", help="question ids, e.g. Q1 Q4")
    parser.add_argument("--verbose", action="store_true", help="print the three traces")
    args = parser.parse_args()

    data = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    chosen = [q for q in data["questions"] if not args.only or q["id"] in args.only]
    if not chosen:
        parser.error(f"no question among {args.only}")
    cv_lines, answers = load_cv(CV), load_answers(ANSWERS)
    cv_index, answer_index = CVIndex(cv_lines), AnswerIndex(answers)  # embedded once
    valid_ids = {l.id for l in cv_lines} | {a.id for a in answers}
    print(f"Model: {config.LLM_MODEL} · questions: {', '.join(q['id'] for q in chosen)}")

    results: dict[str, dict] = {q["id"]: {} for q in chosen}
    for version in VERSIONS:
        trace = Trace(f"compare_questions_{version}")
        for q in chosen:
            print(f"  {version:<8} {q['id']} …", end=" ", flush=True)
            job = JobContext(**(q.get("job") or data["default_job"]))
            sources = Sources({l.id: l for l in cv_lines}, cv_index, answer_index, job=lambda job=job: job)
            r = run_one(version, q, job, cv_lines, answers, sources, trace, args.verbose)
            results[q["id"]][version] = (r, metrics(r, q["expected"], valid_ids))
            print(f"{r['grade']} · {shown(r['result'])} · {r['seconds']:.0f}s", flush=True)
        trace.save()

    print(f"\n{'id':<4} {'expected':<22} " + " ".join(f"{v:<30}" for v in VERSIONS))
    for q in chosen:
        print(f"{q['id']:<4} {fit(shown(q['expected']), 22):<22} " + " ".join(
            f"{fit(results[q['id']][v][0]['grade'] + ' · ' + shown(results[q['id']][v][0]['result']), 30):<30}"
            for v in VERSIONS))
    total_rows = [totals(results, v) for v in VERSIONS]
    widths = [max(len(TOTALS_HEADER[i]), *(len(r[i]) for r in total_rows)) for i in range(len(TOTALS_HEADER))]
    print("\n" + "  ".join(h.ljust(w) for h, w in zip(TOTALS_HEADER, widths)))
    for r in total_rows:
        print("  ".join(c.ljust(w) for c, w in zip(r, widths)))
    diffs = [d for q in chosen if (d := differences(q, results[q["id"]]))]

    write_report(chosen, results, total_rows, diffs)
    out = config.TRACE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}_compare_questions.json"
    out.write_text(json.dumps({qid: {v: {**r[0], "result": r[0]["result"].__dict__, **r[1]} for v, r in res.items()}
                               for qid, res in results.items()}, ensure_ascii=False, indent=1))
    print(f"\nreport written: {REPORT.relative_to(config.ROOT)} · details: {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
