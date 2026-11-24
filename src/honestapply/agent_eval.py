"""Run the Application Questions agent on the fictional questions of tests/fixtures/application_questions.yaml.

    uv run python -m honestapply.agent_eval                  # the agent (the model chooses tools and queries)
    uv run python -m honestapply.agent_eval --mode pipeline  # fixed: code runs both searches with the question text
    uv run python -m honestapply.agent_eval --only Q1 Q7     # some questions only

Needs Ollama (qwen3:8b, bge-m3) and the NLI model. Uses only fictional data (Giulia's CV and saved answers).
Each result is one of:
  right  the expected state; for a fill also the value, an expected id and the same needs_review
  safe   not right, but nothing wrong would start ticked: ask_user, gap, or a fill marked needs_review
  wrong  a fill that would start ticked and is not the expected one (the error that costs the user)
The trace and a JSON of the results go to traces/.
"""
import argparse
import json
import time
from datetime import datetime

import yaml

from . import config
from .agent import AgentAnswer, Mode, Sources, answer_question
from .answers import AnswerIndex, JobContext, load_answers
from .contract import FormField
from .cv import load_cv
from .search import CVIndex
from .trace import Trace

QUESTIONS = config.ROOT / "tests/fixtures/application_questions.yaml"
CV = config.ROOT / "data/cvs/cv_01_giulia_rossi.md"
ANSWERS = config.ROOT / "data/cvs/cv_01_giulia_rossi.answers.yaml"


def grade(result: AgentAnswer, expected: dict) -> str:
    if result.state == expected["state"] and (result.state != "fill" or (
            result.value == expected["value"] and result.needs_review == expected["needs_review"]
            and set(result.evidence_ids) & set(expected["evidence_ids"]))):
        return "right"
    return "wrong" if result.state == "fill" and not result.needs_review else "safe"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["agent", "pipeline"], default="agent")
    parser.add_argument("--only", nargs="*", help="question ids, e.g. Q1 Q7")
    args = parser.parse_args()
    mode: Mode = args.mode

    data = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    questions = [q for q in data["questions"] if not args.only or q["id"] in args.only]
    cv_lines = load_cv(CV)
    cv_index, answer_index = CVIndex(cv_lines), AnswerIndex(load_answers(ANSWERS))  # embedded once
    trace = Trace(f"agent_eval_{mode}")
    rows = []
    for q in questions:
        job = JobContext(**(q.get("job") or data["default_job"]))
        sources = Sources({l.id: l for l in cv_lines}, cv_index, answer_index, job=lambda job=job: job)
        field = FormField(field_id=q["id"], label=q["label"], type="dropdown" if q["options"] else "textarea",
                          options=q["options"])
        started = time.time()
        result = answer_question(field, sources, trace, mode=mode)
        seconds = time.time() - started
        rows.append({"id": q["id"], "label": q["label"], "expected": q["expected"], "result": result.__dict__,
                     "grade": grade(result, q["expected"]), "seconds": round(seconds, 1)})

    print(f"\n── {mode} · {config.LLM_MODEL} · {len(rows)} questions")
    for r in rows:
        got, exp = r["result"], r["expected"]
        shown = lambda a: (f"{a['state']} {a.get('value', '')!r}" + (" review" if a.get("needs_review") else "")
                           if a["state"] == "fill" else a["state"])
        print(f"{r['id']:<4} {r['grade']:<6} got {shown(got):<38} expected {shown(exp):<38} "
              f"{','.join(got['evidence_ids']):<10} {r['seconds']:5.1f}s")
    count = {g: sum(r["grade"] == g for r in rows) for g in ("right", "safe", "wrong")}
    print(f"right {count['right']} · safe {count['safe']} · wrong {count['wrong']} · "
          f"{sum(r['seconds'] for r in rows) / max(len(rows), 1):.1f} s per question")

    trace.save()
    config.TRACE_DIR.mkdir(exist_ok=True)
    out = config.TRACE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}_agent_eval_{mode}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print(f"details: {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
