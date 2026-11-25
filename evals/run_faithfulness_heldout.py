"""Run faithfulness_check once on the held-out pairs and print the results.

    uv run python evals/run_faithfulness_heldout.py                  # tests/fixtures/nli_heldout.yaml
    uv run python evals/run_faithfulness_heldout.py other_pairs.yaml

The pairs were labelled (and committed) before this script ever ran. Do not tune ENTAILMENT_MIN on them:
they measure how the check does on sentences it was not tuned on. See docs/faithfulness_heldout_brief.md.

Two error rates:
  false-block rate = faithful sentences the check marks not ok   (costs a rewrite)
  miss rate        = unfaithful sentences the check marks ok      (an invented claim gets through; target 0)
"""
import statistics
import sys
import time
from pathlib import Path

import yaml

from honestapply import config
from honestapply.cv import load_cv
from honestapply.faithfulness import ENTAILMENT_MIN, NLI_MODEL, faithfulness_check, nli

CV = config.ROOT / "data/cvs/cv_01_giulia_rossi.md"
DEFAULT_PAIRS = config.ROOT / "tests/fixtures/nli_heldout.yaml"


def rate(part: int, whole: int) -> str:
    return f"{part}/{whole} = {part / whole:.0%}" if whole else "n/a"


def main(path: Path) -> None:
    pairs = yaml.safe_load(path.read_text(encoding="utf-8"))["pairs"]
    by_id = {line.id: line for line in load_cv(CV)}  # the same CV lines the tests use (tests/conftest.py)

    # The model loads at its first call. Load it here so the per-check times below do not include it.
    start = time.perf_counter()
    nli("Warm-up.", "Warm-up.")
    load_seconds = time.perf_counter() - start

    rows = []
    for number, pair in enumerate(pairs, 1):
        start = time.perf_counter()
        verdict = faithfulness_check(pair["text"], [by_id[i] for i in pair["ids"]])
        milliseconds = (time.perf_counter() - start) * 1000
        rows.append((number, pair, verdict, milliseconds))

    print(f"Model {NLI_MODEL} · ENTAILMENT_MIN {ENTAILMENT_MIN} · {len(pairs)} pairs from {path.name}\n")
    print(f"{'#':>2}  {'':1} {'type':<14} {'ids':<10} {'expected':<8} {'verdict':<7} {'entail':>6} {'ms':>5}  text / reason")
    for number, pair, verdict, milliseconds in rows:
        wrong = "X" if verdict.ok != pair["faithful"] else ""
        print(f"{number:>2}  {wrong:1} {pair['type']:<14} {','.join(pair['ids']):<10} "
              f"{'ok' if pair['faithful'] else 'not ok':<8} {'ok' if verdict.ok else 'not ok':<7} "
              f"{verdict.entailment:>6.2f} {milliseconds:>5.0f}  {pair['text']}")
        if verdict.reason:
            print(f"{'':>58}→ {verdict.reason}")

    faithful = [r for r in rows if r[1]["faithful"]]
    unfaithful = [r for r in rows if not r[1]["faithful"]]
    false_blocks = [r for r in faithful if not r[2].ok]
    misses = [r for r in unfaithful if r[2].ok]
    print("\nOverall")
    print(f"  false-block rate  {rate(len(false_blocks), len(faithful))}")
    print(f"  miss rate         {rate(len(misses), len(unfaithful))}   (target 0)")
    print(f"  accuracy          {rate(len(rows) - len(false_blocks) - len(misses), len(rows))}")

    print("\nPer type                n   false blocks   misses")
    for kind in dict.fromkeys(r[1]["type"] for r in rows):  # in file order
        group = [r for r in rows if r[1]["type"] == kind]
        blocks = sum(1 for r in group if r[1]["faithful"] and not r[2].ok)
        missed = sum(1 for r in group if not r[1]["faithful"] and r[2].ok)
        n_faithful = sum(1 for r in group if r[1]["faithful"])
        print(f"  {kind:<20} {len(group):>2}   {blocks}/{n_faithful:<12} {missed}/{len(group) - n_faithful}")

    times = [r[3] for r in rows]
    print(f"\nTime: model load {load_seconds:.1f} s (once); per check median {statistics.median(times):.0f} ms, "
          f"mean {statistics.mean(times):.0f} ms, max {max(times):.0f} ms (CPU, this laptop)")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PAIRS)
