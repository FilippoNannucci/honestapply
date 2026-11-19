"""Experiment (19 Nov): can qwen3:8b call the search_cv tool ITSELF and still return a typed Judgement?

Our blocker: with a tool and typed output in the same request, the model seemed to skip the tool and guess.
Here the model gets ONLY the requirement: the CV lines reach it only if it calls search_cv.
Three recipes, same requirements (our labelled cases E1, A1, A2), thinking off:
  1. imposed    NativeOutput: Ollama forces the answer into the schema (as in today's pipeline)
  2. described  PromptedOutput: the schema is described in the instructions; the model is free to call the tool first
  3. two_step   a tool loop with plain-text notes, then a separate typed call that copies the notes into the form
Measured per recipe: did it call search_cv, is the status equal to ours, are the cited ids lines the tool
returned (grounded), seconds and LLM requests.

    uv run python experiments/tool_and_schema.py           # all three recipes on the 20 labelled requirements
    uv run python experiments/tool_and_schema.py --quick   # 2 requirements per recipe (smoke test)

The demo pipeline is not touched. Results go to traces/ (git-ignored: they contain CV text).
"""
import argparse
import json
import time
from dataclasses import dataclass, field
from datetime import datetime

import yaml
from pydantic_ai import Agent, NativeOutput, PromptedOutput, RunContext
from pydantic_ai.messages import ToolCallPart

from honestapply import config
from honestapply.cv import load_cv
from honestapply.llm import chat_model, settings_for
from honestapply.pipeline import JUDGE_INSTRUCTIONS
from honestapply.schemas import Judgement
from honestapply.search import CVIndex

CASES = ("E1", "A1", "A2")  # only cases whose labels are agreed (rule: never run the unlabelled ones)
RECIPES = ("imposed", "described", "two_step")

TOOL_INTRO = """You cannot see the CV. Before answering, call the search_cv tool to get the CV lines closest
to the requirement; you may call it again with other words. Use ONLY lines returned by the tool.
"""
NOTES_INSTRUCTIONS = TOOL_INTRO + JUDGE_INSTRUCTIONS + """
Answer in plain text: the status (covered, partial or missing), the ids of the CV lines that support it,
and one short reason."""
FORM_INSTRUCTIONS = """You turn a reviewer's notes into a form. Copy the status, the CV line ids and the reason
from the notes. Do not add anything that is not in the notes."""


@dataclass
class Deps:
    index: CVIndex
    seen: set[str] = field(default_factory=set)  # ids the tool returned during this run


def search_cv(ctx: RunContext[Deps], query: str) -> str:
    """Find the 3 CV lines closest in meaning to the query. Returns one line per hit, as 'ID: text'."""
    hits = ctx.deps.index.search_cv(query, k=3)
    ctx.deps.seen.update(line.id for line, _ in hits)
    return "\n".join(f"{l.id}: {l.text}" + (f" (part of: {l.context})" if l.context else "") for l, _ in hits)


def _agent(output_type, instructions: str, tools: bool = True) -> Agent:
    return Agent(chat_model(), output_type=output_type, instructions=instructions, deps_type=Deps,
                 tools=[search_cv] if tools else [], model_settings=settings_for("judge"), retries=2)


AGENTS = {
    "imposed": _agent(NativeOutput(Judgement), TOOL_INTRO + JUDGE_INSTRUCTIONS),
    "described": _agent(PromptedOutput(Judgement), TOOL_INTRO + JUDGE_INSTRUCTIONS),
    "notes": _agent(str, NOTES_INSTRUCTIONS),
    "form": _agent(NativeOutput(Judgement), FORM_INSTRUCTIONS, tools=False),
}


def tool_queries(result) -> list[str]:
    """The queries the model sent to search_cv, read from the conversation (the trace)."""
    return [str(p.args_as_dict().get("query", "")) for m in result.all_messages() for p in getattr(m, "parts", [])
            if isinstance(p, ToolCallPart) and p.tool_name == "search_cv"]


def run_one(recipe: str, case_id: str, req: dict, index: CVIndex) -> dict:
    deps, prompt = Deps(index), f"Requirement ({req['kind']}): {req['text']}"
    started, notes, error = time.time(), None, None
    judgement, queries, requests = None, [], 0
    try:
        if recipe == "two_step":
            first = AGENTS["notes"].run_sync(prompt, deps=deps)
            notes = first.output
            second = AGENTS["form"].run_sync(f"Requirement: {req['text']}\n\nNotes:\n{notes}", deps=deps)
            judgement, queries = second.output, tool_queries(first)
            requests = first.usage.requests + second.usage.requests
        else:
            result = AGENTS[recipe].run_sync(prompt, deps=deps)
            judgement, queries, requests = result.output, tool_queries(result), result.usage.requests
    except Exception as e:  # an experiment records failures instead of stopping
        error = f"{type(e).__name__}: {e}"[:300]
    return {
        "recipe": recipe, "case": case_id, "requirement": req["text"], "ours": req["status"],
        "status": judgement.status if judgement else None,
        "correct": bool(judgement and judgement.status == req["status"]),
        "tool_calls": len(queries), "queries": queries, "seen": sorted(deps.seen),
        "evidence_ids": judgement.evidence_ids if judgement else [],
        # grounded: it searched, and every cited id is a line the tool returned ("missing" without searching is a guess)
        "grounded": bool(judgement and queries and all(i in deps.seen for i in judgement.evidence_ids)),
        "reason": judgement.reason if judgement else None, "notes": notes,
        "seconds": round(time.time() - started, 1), "requests": requests, "error": error,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="2 requirements per recipe")
    args = parser.parse_args()

    data = yaml.safe_load((config.ROOT / "evals" / "cases.yaml").read_text(encoding="utf-8"))
    reqs = [(c["id"], r) for c in data["cases"] if c["id"] in CASES for r in c["expected"]["requirements"]]
    if args.quick:
        reqs = [x for x in reqs if x[0] == "E1" and ("SQL" in x[1]["text"] or "German" in x[1]["text"])]
    index = CVIndex(load_cv(config.ROOT / data["cv"]))
    print(f"Model: {config.LLM_MODEL} · thinking off · {len(reqs)} requirements × {len(RECIPES)} recipes\n")

    rows = []
    for recipe in RECIPES:
        for case_id, req in reqs:
            row = run_one(recipe, case_id, req, index)
            rows.append(row)
            got = row["status"] or "ERROR"
            print(f"{recipe:<10} {case_id} {'✓' if row['correct'] else '✗'} ours {row['ours']:<8} got {got:<8} "
                  f"search_cv×{row['tool_calls']} {'grounded' if row['grounded'] else 'NOT grounded':<12} "
                  f"{row['seconds']:5.1f}s  {req['text'][:38]}" + (f"  [{row['error'][:60]}]" if row["error"] else ""))
        print()

    print(f"{'recipe':<11}{'used tool':<11}{'correct':<10}{'grounded':<10}{'errors':<8}{'s/req':<7}LLM calls/req")
    for recipe in RECIPES:
        rs = [r for r in rows if r["recipe"] == recipe]
        n = len(rs)
        print(f"{recipe:<11}{sum(r['tool_calls'] > 0 for r in rs):>2}/{n:<8}{sum(r['correct'] for r in rs):>2}/{n:<7}"
              f"{sum(r['grounded'] for r in rs):>2}/{n:<7}{sum(bool(r['error']) for r in rs):<8}"
              f"{sum(r['seconds'] for r in rs) / n:<7.1f}{sum(r['requests'] for r in rs) / n:.1f}")

    config.TRACE_DIR.mkdir(exist_ok=True)
    out = config.TRACE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}_experiment_tool_and_schema.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    print(f"\ndetails saved: {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
