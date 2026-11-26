"""Run two versions of faithfulness_check on the same held-out pairs and print old vs new.

    HF_HUB_OFFLINE=1 uv run python evals/compare_faithfulness_versions.py            # tests/fixtures/nli_heldout_v2.yaml
    HF_HUB_OFFLINE=1 uv run python evals/compare_faithfulness_versions.py --pairs other_pairs.yaml

"old" is src/honestapply/faithfulness.py as it was before commit 1073c70 (one CV entry per sentence, numbers by
value), read with `git show 1073c70^:...` into a temporary module. Nothing in src/ is changed. "new" is the current file.
Both files have the same NLI code (_model, nli), so the old module is given the model the new one loads: the weights
load once and both versions get the same scores for the same premise and sentence.

The pairs were labelled and committed before this script ever ran (docs/faithfulness_heldout_v2_brief.md).
Do not tune ENTAILMENT_MIN or anything else on them. One run, reported as it comes out.

Two error rates, per version:
  false-block rate = faithful sentences the check marks not ok   (costs a rewrite)
  miss rate        = unfaithful sentences the check marks ok      (an invented claim gets through; target 0)
"""
import argparse
import importlib.util
import statistics
import subprocess
import sys
import time
from pathlib import Path

import yaml

from honestapply import config
from honestapply import faithfulness as new
from honestapply.cv import load_cv
from run_faithfulness_heldout import CV, rate  # evals/ is on sys.path when this script runs

OLD_COMMIT = "1073c70^"
SOURCE = "src/honestapply/faithfulness.py"
DEFAULT_PAIRS = config.ROOT / "tests/fixtures/nli_heldout_v2.yaml"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()


def load_old():
    """faithfulness.py as of OLD_COMMIT, as a module inside the honestapply package (so `from .cv import` works)."""
    spec = importlib.util.spec_from_loader("honestapply._faithfulness_old", loader=None)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = "honestapply"
    exec(compile(git("show", f"{OLD_COMMIT}:{SOURCE}"), f"{OLD_COMMIT}:{SOURCE}", "exec"), module.__dict__)
    module._model = new._model  # same NLI code in both files: load the weights once
    return module


def errors(rows, version: str) -> tuple[list, list]:
    """(false blocks, misses) of one version."""
    blocks = [r for r in rows if r["pair"]["faithful"] and not r[version].ok]
    misses = [r for r in rows if not r["pair"]["faithful"] and r[version].ok]
    return blocks, misses


def main(path: Path) -> None:
    pairs = yaml.safe_load(path.read_text(encoding="utf-8"))["pairs"]
    unlabelled = [i for i, p in enumerate(pairs, 1) if not isinstance(p.get("faithful"), bool)]
    if unlabelled:
        sys.exit(f"Pairs {unlabelled} have no faithful label. Label and commit the set before running anything.")

    old = load_old()
    by_id = {line.id: line for line in load_cv(CV)}

    start = time.perf_counter()
    new.nli("Warm-up.", "Warm-up.")  # the model loads at its first call; keep that out of the per-check times
    load_seconds = time.perf_counter() - start

    rows = []
    for number, pair in enumerate(pairs, 1):
        lines = [by_id[i] for i in pair["ids"]]
        row = {"n": number, "pair": pair}
        for name, module in (("old", old), ("new", new)):
            start = time.perf_counter()
            row[name] = module.faithfulness_check(pair["text"], lines)
            row[f"{name}_ms"] = (time.perf_counter() - start) * 1000
        rows.append(row)

    rel = path.resolve().relative_to(config.ROOT) if path.resolve().is_relative_to(config.ROOT) else path
    print(f"Model {new.NLI_MODEL} · ENTAILMENT_MIN old {old.ENTAILMENT_MIN}, new {new.ENTAILMENT_MIN} · "
          f"{len(pairs)} pairs from {rel}")
    print(f"HEAD {git('rev-parse', '--short', 'HEAD')} · old = {git('rev-parse', '--short', OLD_COMMIT)} ({OLD_COMMIT}) · "
          f"new = {git('log', '-1', '--format=%h', '--', SOURCE)} (last change to {SOURCE}) · "
          f"pairs last committed in {git('log', '-1', '--format=%h', '--', str(rel)) or 'n/a'}\n")

    def word(ok: bool) -> str:
        return "ok" if ok else "not ok"

    print(f"{'#':>2}  {'':2} {'type':<14} {'ids':<15} {'expected':<8} {'old':<7} {'new':<7} "
          f"{'e_old':>5} {'e_new':>5}  text / reasons")
    for r in rows:
        p, o, n = r["pair"], r["old"], r["new"]
        flag = ("≠" if o.ok != n.ok else " ") + ("X" if n.ok != p["faithful"] else " ")
        print(f"{r['n']:>2}  {flag:2} {p['type']:<14} {','.join(p['ids']):<15} {word(p['faithful']):<8} "
              f"{word(o.ok):<7} {word(n.ok):<7} {o.entailment:>5.2f} {n.entailment:>5.2f}  {p['text']}")
        for name, verdict in (("old", o), ("new", n)):
            if verdict.reason:
                print(f"{'':>70}{name} → {verdict.reason}")
    print("\n≠ = the two versions differ · X = the new version is wrong")

    n_faithful = sum(1 for r in rows if r["pair"]["faithful"])
    n_unfaithful = len(rows) - n_faithful
    print(f"\nOverall{'':<12}{'old':<18}{'new':<18}")
    totals = {v: errors(rows, v) for v in ("old", "new")}
    print(f"  false-block rate {rate(len(totals['old'][0]), n_faithful):<18}{rate(len(totals['new'][0]), n_faithful)}")
    print(f"  miss rate        {rate(len(totals['old'][1]), n_unfaithful):<18}{rate(len(totals['new'][1]), n_unfaithful)}"
          "   (target 0)")
    print(f"  accuracy         {rate(len(rows) - sum(map(len, totals['old'])), len(rows)):<18}"
          f"{rate(len(rows) - sum(map(len, totals['new'])), len(rows))}")

    print(f"\nPer type             n   false blocks old/new   misses old/new")
    for kind in dict.fromkeys(r["pair"]["type"] for r in rows):  # in file order
        group = [r for r in rows if r["pair"]["type"] == kind]
        f = sum(1 for r in group if r["pair"]["faithful"])
        (bo, mo), (bn, mn) = errors(group, "old"), errors(group, "new")
        print(f"  {kind:<16} {len(group):>2}   {len(bo)}/{f} → {len(bn)}/{f:<14} {len(mo)}/{len(group) - f} → "
              f"{len(mn)}/{len(group) - f}")

    differ = [r["n"] for r in rows if r["old"].ok != r["new"].ok]
    wrong_new = [r["n"] for r in rows if r["new"].ok != r["pair"]["faithful"]]
    print(f"\nPairs where old and new differ: {differ or 'none'}")
    print(f"Pairs the new version gets wrong: {wrong_new or 'none'}")

    for name in ("old", "new"):
        times = [r[f"{name}_ms"] for r in rows]
        print(f"Time {name}: per check median {statistics.median(times):.0f} ms, mean {statistics.mean(times):.0f} ms, "
              f"max {max(times):.0f} ms")
    print(f"Model load {load_seconds:.1f} s (once, shared). CPU, this laptop.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pairs", type=Path, default=DEFAULT_PAIRS, help="YAML file of labelled pairs")
    main(parser.parse_args().pairs)
