"""One run of the form-fill eval on the mock Workday page, keeping the real /fill responses for the demo slide.

    uv run python presentation/capture_demo.py

Uses evals/form_fill_eval.py as it is: the same requests (evals/form_fill/requests/), the same second round for the
lists, the real backend in-process (Ollama qwen3:8b + bge-m3, NLI model from the cache). It does NOT rewrite
evals/form_fill_results.md. It saves, under presentation/demo/:
    my_information.json, my_experience.json, my_experience_lists.json, application_questions.json
        {"request": <what was sent to /fill>, "response": <what /fill answered>}
    run.json   date, model, code commit, seconds per step, and the eval's grades counted per step
Fictional data only (Giulia Rossi's CV, profile and saved answers).
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "demo"
sys.path.insert(0, str(ROOT / "evals"))

import form_fill_eval as ffe  # noqa: E402  (sets HF_HUB_OFFLINE before the backend loads)
import yaml  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from honestapply import config, server  # noqa: E402

captured: list[tuple[dict, dict]] = []
_call = ffe.call


def call(client, path, body, verbose):
    answer, seconds = _call(client, path, body, verbose)
    if path == "/fill":
        captured.append((body, answer))
    return answer, seconds


ffe.call = call


def main() -> None:
    expected = {(e["step"], e["field_id"]): e for e in yaml.safe_load(ffe.EXPECTED.read_text(encoding="utf-8"))["fields"]}
    posting = (ffe.REQUESTS / "posting.txt").read_text(encoding="utf-8")
    client = TestClient(server.app)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "src"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
    started = datetime.now()
    print(f"Model: {config.LLM_MODEL} · code {commit}{' (src/ changed)' if dirty else ''} · one run", flush=True)

    run = ffe.run_once(client, posting, list(ffe.STEPS), expected, verbose=False)

    # /fill calls in order: my_information, my_experience, my_experience_lists (if any), application_questions
    names = ["my_information", "my_experience"] + (["my_experience_lists"] if run["second_request"] else []) + ["application_questions"]
    if len(names) != len(captured):
        raise SystemExit(f"expected {len(names)} /fill calls, got {len(captured)}")
    OUT.mkdir(exist_ok=True)
    for name, (request, response) in zip(names, captured):
        request = {k: v for k, v in request.items() if k != "posting_text"}  # the posting is in evals/form_fill/requests/
        (OUT / f"{name}.json").write_text(json.dumps({"request": request, "response": response}, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    grades = {step: dict(Counter(g["outcome"] for g in run["grades"].get(step, []))) for step in ffe.STEPS}
    meta = {
        "date": started.strftime("%-d %b %Y"),
        "time": started.strftime("%H:%M"),
        "model": config.LLM_MODEL,
        "code_commit": commit,
        "src_changed": dirty,
        "seconds": {k: round(v) for k, v in run["seconds"].items()},
        "grades": grades,
        "note": "One run of evals/form_fill_eval.py (run_once) on the mock Workday page, posting E1, fictional CV.",
    }
    (OUT / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(names)} responses and run.json in {OUT.relative_to(ROOT)}")
    for step, g in grades.items():
        print(f"  {step:<22} {g}")


if __name__ == "__main__":
    main()
