"""Compare the two labellers of each eval case: how many disagreements, and on what (labelling README, step 2).

    uv run python evals/compare_labels.py --dry-run          # print the report, write no file
    uv run python evals/compare_labels.py                    # also write the three files below
    uv run python evals/compare_labels.py --case T1 --threshold 0.75

Reads evals/labelling/*_labels.xlsx (read-only). Writes, in the same folder:
  alignment.yaml      which row of one labeller is the same requirement as which row of the other. Proposed with
                      bge-m3 embeddings (greedy, highest cosine first, above the threshold). Humans correct it by
                      editing the file: an entry already there is used as it is, never recomputed or rewritten.
  agreement.md        per case "k of n", minutes, the disagreements to discuss side by side, total and Cohen's kappa.
  agreed_draft.yaml   per finished case, the requirements in the format of cases.yaml, "# TODO: agree" where the two
                      labellers differ. evals/cases.yaml is never written: the team copies the agreed version in.

README rule 2: nobody looks at the other labeller's work before both have finished. So a case is compared only when
both sheets are finished; otherwise the script says "T4: waiting for CB" and shows nothing else of that case.
  - a sheet is finished when it has at least one requirement row;
  - a check sheet (E1, A1, A2: the rows are Claude's draft) is finished when every draft row has Agree? filled.
    The draft rows are the first rows of the sheet, as many as the draft in cases.yaml has.

A disagreement (README): a requirement only one labeller listed, or the same requirement with a different Kind or
Status. Different evidence is shown but not counted. n = aligned pairs + rows left alone.
On check cases, Agree? = no is a disagreement with Claude's draft, counted separately.
"""
import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FOLDER = ROOT / "evals/labelling"
DEFAULT_CASES = ROOT / "evals/cases.yaml"
CHECK_CASES = {"E1", "A1", "A2"}
NOT_CASES = {"Guide", "CV"}   # template sheets, skipped without a note
STATUSES = ["covered", "partial", "missing"]

# header in row 8 → field; a header matches when it starts with the key ("Requirement (short, English)")
COLUMNS = {"#": "number", "Requirement": "text", "Kind": "kind", "Status": "status",
           "Evidence": "evidence", "Notes": "notes"}
CHECK_COLUMNS = {"Agree?": "agree", "Why": "why"}


@dataclass
class Row:
    row: int                 # row number in the sheet, as Excel shows it
    text: str
    kind: str = ""
    status: str = ""
    evidence: str = ""
    notes: str = ""
    agree: str = ""
    why: str = ""


@dataclass
class Sheet:
    labeller: str
    case: str
    rows: list[Row]
    minutes: str = ""
    questions: dict[str, str] = field(default_factory=dict)   # E3: "Enough information ...?" → answer
    finished: bool = False
    draft_rows: int = 0      # check sheets: how many of the first rows are Claude's draft


# ------------------------------------------------------------------ reading

def _cell(value) -> str:
    return "" if value is None else str(value).strip()


def _value_after(cells: list[str], i: int) -> str:
    """The first non-empty cell to the right of a label ("Minutes spent:" in A4, its value in C4)."""
    return next((c for c in cells[i + 1:] if c), "")


def read_sheet(ws, labeller: str, case: str, source: str, draft_count: int = 0) -> Sheet:
    grid = [[_cell(v) for v in row] for row in ws.iter_rows(values_only=True)]
    header_at = next((i for i, cells in enumerate(grid) if any(c.startswith("Requirement") for c in cells)), None)
    if header_at is None:
        raise ValueError(f"sheet {case} in {source}: no 'Requirement' header")
    header = grid[header_at]
    wanted = COLUMNS | (CHECK_COLUMNS if case in CHECK_CASES else {})
    where = {}
    for key, name in wanted.items():
        col = next((j for j, h in enumerate(header) if h.startswith(key)), None)
        if col is None:
            raise ValueError(f"sheet {case} in {source}: no '{key}' header in row {header_at + 1}")
        where[name] = col

    minutes, questions = "", {}
    for cells in grid[:header_at]:
        for i, c in enumerate(cells):
            if c.startswith("Minutes spent"):
                minutes = _value_after(cells, i)
            elif c.endswith("?"):
                questions[c] = _value_after(cells, i)

    rows = []
    for i, cells in enumerate(grid[header_at + 1:], start=header_at + 2):
        cells = cells + [""] * (len(header) - len(cells))
        if cells[where["number"]].lower().startswith("e.g") or not cells[where["text"]]:
            continue
        values = {name: cells[col] for name, col in where.items() if name != "number"}
        for name in ("kind", "status", "agree"):
            if name in values:
                values[name] = values[name].lower()
        rows.append(Row(row=i, **values))

    sheet = Sheet(labeller, case, rows, minutes, questions)
    if case in CHECK_CASES:
        sheet.draft_rows = draft_count or len(rows)
        draft = rows[:sheet.draft_rows]
        sheet.finished = bool(draft) and all(r.agree for r in draft)
    else:
        sheet.finished = bool(rows)
    return sheet


def draft_counts(cases_file: Path) -> dict[str, int]:
    """How many requirements Claude's draft has, per check case (only expected.requirements is used)."""
    if not cases_file.exists():
        return {}
    cases = yaml.safe_load(cases_file.read_text(encoding="utf-8"))["cases"]
    return {c["id"]: len(c["expected"]["requirements"]) for c in cases
            if c["id"] in CHECK_CASES and isinstance(c["expected"].get("requirements"), list)}


def case_ids(cases_file: Path) -> set[str] | None:
    """The case ids in cases.yaml; None when there is no cases file (then every sheet but Guide and CV is read)."""
    if not cases_file.exists():
        return None
    return {c["id"] for c in yaml.safe_load(cases_file.read_text(encoding="utf-8"))["cases"]}


def read_folder(folder: Path, drafts: dict[str, int],
                cases: set[str] | None = None) -> tuple[dict[str, dict[str, Sheet]], list[str]]:
    """case → labeller → sheet, for every *_labels.xlsx in the folder, and a note per sheet skipped.

    Only sheets named like a case in cases.yaml are read: a sheet a labeller added for themselves
    ("Confronto CB-LE") is skipped with a note."""
    by_case: dict[str, dict[str, Sheet]] = {}
    skipped: list[str] = []
    for path in sorted(folder.glob("*_labels.xlsx")):
        if path.name.startswith("~$"):   # Excel lock file
            continue
        labeller = path.name.removesuffix("_labels.xlsx")
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            for ws in wb.worksheets:
                if ws.title in NOT_CASES:
                    continue
                if cases is not None and ws.title not in cases:
                    skipped.append(f"skipped sheet '{ws.title}' in {path.name}: not a case id in cases.yaml")
                    continue
                sheet = read_sheet(ws, labeller, ws.title, path.name, drafts.get(ws.title, 0))
                by_case.setdefault(ws.title, {})[labeller] = sheet
        finally:
            wb.close()
    return by_case, skipped


# ------------------------------------------------------------------ aligning

def propose_alignment(a: Sheet, b: Sheet, embed, threshold: float) -> dict:
    """Greedy one-to-one matching by meaning: the most similar pair first, each row used once."""
    pairs, used_a, used_b = [], set(), set()
    if a.rows and b.rows:
        vectors = np.asarray(embed([r.text for r in a.rows] + [r.text for r in b.rows]), dtype=float)
        vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        sim = vectors[:len(a.rows)] @ vectors[len(a.rows):].T
        for flat in np.argsort(-sim, axis=None):
            i, j = (int(x) for x in np.unravel_index(flat, sim.shape))
            if sim[i, j] < threshold:
                break
            if i in used_a or j in used_b:
                continue
            used_a.add(i)
            used_b.add(j)
            ra, rb = a.rows[i], b.rows[j]
            pairs.append({a.labeller: ra.row, b.labeller: rb.row, "similarity": round(float(sim[i, j]), 3),
                          f"{a.labeller}_text": ra.text, f"{b.labeller}_text": rb.text})
    pairs.sort(key=lambda p: p[a.labeller])
    return {"labellers": [a.labeller, b.labeller], "pairs": pairs,
            f"only_{a.labeller}": [{"row": r.row, "text": r.text} for k, r in enumerate(a.rows) if k not in used_a],
            f"only_{b.labeller}": [{"row": r.row, "text": r.text} for k, r in enumerate(b.rows) if k not in used_b]}


def apply_alignment(entry: dict, a: Sheet, b: Sheet) -> tuple[list[tuple[Row, Row]], list[Row], list[Row]]:
    """Pairs and unpaired rows from an alignment entry. Rows not in any pair are unpaired, whatever only_* says."""
    rows_a, rows_b = {r.row: r for r in a.rows}, {r.row: r for r in b.rows}
    pairs = []
    for p in entry.get("pairs") or []:
        ra, rb = rows_a.get(p.get(a.labeller)), rows_b.get(p.get(b.labeller))
        if ra is None or rb is None:
            raise ValueError(f"alignment.yaml, case {a.case}: pair {p} names a row with no requirement "
                             f"in {a.labeller}'s or {b.labeller}'s sheet")
        pairs.append((ra, rb))
    paired_a, paired_b = {ra.row for ra, _ in pairs}, {rb.row for _, rb in pairs}
    if len(paired_a) < len(pairs) or len(paired_b) < len(pairs):
        raise ValueError(f"alignment.yaml, case {a.case}: a row is used in two pairs")
    return (pairs, [r for r in a.rows if r.row not in paired_a], [r for r in b.rows if r.row not in paired_b])


# ------------------------------------------------------------------ counting

def differs(ra: Row, rb: Row) -> list[str]:
    return [name for name in ("kind", "status") if getattr(ra, name) != getattr(rb, name)]


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Agreement on Status beyond chance. None when it is undefined (no pairs, or one category only)."""
    if not pairs:
        return None
    cats = sorted({x for p in pairs for x in p})
    index = {c: i for i, c in enumerate(cats)}
    table = np.zeros((len(cats), len(cats)))
    for x, y in pairs:
        table[index[x], index[y]] += 1
    table /= table.sum()
    observed = np.trace(table)
    expected = float(table.sum(axis=1) @ table.sum(axis=0))
    if expected == 1:
        return None
    return float((observed - expected) / (1 - expected))


@dataclass
class CaseResult:
    case: str
    a: Sheet
    b: Sheet
    pairs: list[tuple[Row, Row]]
    only_a: list[Row]
    only_b: list[Row]

    @property
    def n(self) -> int:
        return len(self.pairs) + len(self.only_a) + len(self.only_b)

    @property
    def disagreeing_pairs(self) -> list[tuple[Row, Row]]:
        return [(ra, rb) for ra, rb in self.pairs if differs(ra, rb)]

    @property
    def k(self) -> int:
        return len(self.only_a) + len(self.only_b) + len(self.disagreeing_pairs)


def draft_disagreements(sheet: Sheet) -> tuple[list[Row], list[Row]]:
    """Check sheets: the draft rows with Agree? = no, and the rows the labeller added after the draft."""
    draft = sheet.rows[:sheet.draft_rows]
    return [r for r in draft if r.agree == "no"], sheet.rows[sheet.draft_rows:]


# ------------------------------------------------------------------ writing

def _md(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ")


def _version(r: Row) -> str:
    out = f"**{_md(r.text)}** · {r.kind or '?'} · {r.status or '?'}"
    if r.evidence:
        out += f"<br>evidence: {_md(r.evidence)}"
    if r.notes:
        out += f"<br>notes: {_md(r.notes)}"
    return out


def report(results: list[CaseResult], waiting: list[str]) -> str:
    lines = ["# Label agreement", "",
             "Made by `evals/compare_labels.py`. Disagreement = a requirement only one labeller listed, or a different "
             "Kind or Status (labelling README, step 2). Evidence differences are shown, not counted.", ""]
    if results:
        lines += ["| Case | Labellers | Disagreements | Minutes | Disagreements with Claude's draft |",
                  "|---|---|---|---|---|"]
        for r in results:
            draft = ""
            if r.case in CHECK_CASES:
                draft = ", ".join(f"{s.labeller}: {len(draft_disagreements(s)[0])} of {s.draft_rows}"
                                  for s in (r.a, r.b))
            lines.append(f"| {r.case} | {r.a.labeller}, {r.b.labeller} | {r.k} of {r.n} | "
                         f"{r.a.labeller} {r.a.minutes or '?'}, {r.b.labeller} {r.b.minutes or '?'} | {draft} |")
        k, n = sum(r.k for r in results), sum(r.n for r in results)
        status_pairs = [(ra.status, rb.status) for r in results for ra, rb in r.pairs]
        kappa = cohen_kappa(status_pairs)
        lines += ["", f"**Total: {k} of {n}** disagreements ({100 * k / n:.0f}%)." if n else "**Total: 0 of 0.**",
                  f"**Cohen's kappa on Status**, aligned pairs of all cases: "
                  f"{'n/a' if kappa is None else f'{kappa:.2f}'} (small sample: {len(status_pairs)} pairs, "
                  "read it as a rough number).", ""]
    if waiting:
        lines += ["## Waiting", ""] + [f"- {w}" for w in waiting] + [""]

    for r in results:
        a, b = r.a.labeller, r.b.labeller
        lines += [f"## {r.case}: {r.k} of {r.n}", ""]
        for q in sorted(set(r.a.questions) | set(r.b.questions)):
            lines.append(f"- {_md(q)} {a}: {_md(r.a.questions.get(q, '')) or '?'} · "
                         f"{b}: {_md(r.b.questions.get(q, '')) or '?'}")
        to_discuss = ([(ra, rb, "different " + " and ".join(differs(ra, rb))) for ra, rb in r.disagreeing_pairs]
                      + [(ra, None, f"only {a} listed it") for ra in r.only_a]
                      + [(None, rb, f"only {b} listed it") for rb in r.only_b])
        evidence_only = [(ra, rb) for ra, rb in r.pairs if not differs(ra, rb) and ra.evidence != rb.evidence]
        if to_discuss:
            lines += ["", f"| {a} (row) | {b} (row) | Why it counts |", "|---|---|---|"]
            for ra, rb, why in to_discuss:
                left = f"{ra.row}: {_version(ra)}" if ra else ""
                right = f"{rb.row}: {_version(rb)}" if rb else ""
                lines.append(f"| {left} | {right} | {why} |")
        else:
            lines += ["", "No disagreements."]
        if evidence_only:
            lines += ["", "Same Kind and Status, different evidence (not counted):", ""]
            lines += [f"- {a} row {ra.row} / {b} row {rb.row} ({_md(ra.text)}): {a} \"{_md(ra.evidence)}\" · "
                      f"{b} \"{_md(rb.evidence)}\"" for ra, rb in evidence_only]
        if r.case in CHECK_CASES:
            for s in (r.a, r.b):
                no, added = draft_disagreements(s)
                lines += ["", f"{s.labeller} vs Claude's draft: {len(no)} of {s.draft_rows} rows marked *no*"
                          + (f", {len(added)} rows added" if added else "") + "."]
                lines += [f"- row {x.row}: {_md(x.text)} · {x.kind} · {x.status}. Why: {_md(x.why) or '?'}" for x in no]
                lines += [f"- added, row {x.row}: {_md(x.text)} · {x.kind} · {x.status}" for x in added]
        lines.append("")
    return "\n".join(lines)


def _yaml_requirement(r: Row) -> str:
    evidence = json.dumps(r.evidence, ensure_ascii=False) if r.evidence else "null"
    return (f"{{text: {json.dumps(r.text, ensure_ascii=False)}, kind: {r.kind or 'null'}, "
            f"status: {r.status or 'null'}, evidence: {evidence}}}")


def agreed_draft(results: list[CaseResult]) -> str:
    lines = ["# Made by evals/compare_labels.py. NOT the agreed labels: discuss every '# TODO: agree' line,",
             "# then copy the agreed version into evals/cases.yaml by hand.", ""]
    for r in results:
        a, b = r.a.labeller, r.b.labeller
        lines += [f"{r.case}:", f"  labelled_by: [{a}, {b}]", "  requirements:"]
        for ra, rb in r.pairs:
            line = f"    - {_yaml_requirement(ra)}"
            if differs(ra, rb):
                line += f"   # TODO: agree. {b}: {_yaml_requirement(rb)}"
            elif ra.evidence != rb.evidence:
                line += f"   # evidence of {a}; {b} wrote {json.dumps(rb.evidence, ensure_ascii=False)}"
            lines.append(line)
        lines += [f"    - {_yaml_requirement(x)}   # TODO: agree. Only {a} listed it" for x in r.only_a]
        lines += [f"    - {_yaml_requirement(x)}   # TODO: agree. Only {b} listed it" for x in r.only_b]
        lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------------ main

def _default_embed(texts: list[str]) -> np.ndarray:
    from honestapply.search import embed   # imported here: Ollama is needed only when a new alignment is proposed
    return embed(texts)


def run(folder: Path, cases_file: Path, only_case: str | None, threshold: float, dry_run: bool,
        embed=None) -> tuple[str, list[str]]:
    embed = embed or _default_embed
    by_case, skipped = read_folder(folder, draft_counts(cases_file), case_ids(cases_file))
    for note in skipped:
        print(note, file=sys.stderr)
    if only_case and only_case not in by_case:
        raise SystemExit(f"no sheet called {only_case} in {folder}")
    alignment_file = folder / "alignment.yaml"
    alignments = (yaml.safe_load(alignment_file.read_text(encoding="utf-8")) or {}) if alignment_file.exists() else {}

    results, waiting, new_entries = [], [], {}
    for case in sorted(by_case, key=lambda c: ("TEA".index(c[0]) if c[0] in "TEA" else 9, c)):
        if only_case and case != only_case:
            continue
        sheets = by_case[case]
        unfinished = sorted(name for name, s in sheets.items() if not s.finished)
        if unfinished or len(sheets) != 2:
            reason = f"waiting for {', '.join(unfinished)}" if unfinished else f"{len(sheets)} labeller(s), need 2"
            waiting.append(f"{case}: {reason}")
            continue
        a, b = (sheets[name] for name in sorted(sheets))
        entry = alignments.get(case)
        if entry is None:
            entry = propose_alignment(a, b, embed, threshold)
            new_entries[case] = entry
        results.append(CaseResult(case, a, b, *apply_alignment(entry, a, b)))

    text = report(results, waiting)
    written = []
    if not dry_run and results:   # nothing finished yet → no file at all
        if new_entries:   # appended as text, so the entries (and comments) humans edited stay exactly as they are
            dumped = yaml.safe_dump(new_entries, sort_keys=False, allow_unicode=True, width=120)
            separator = "\n" if alignment_file.exists() and alignment_file.stat().st_size else ""
            with alignment_file.open("a", encoding="utf-8") as f:
                f.write(separator + dumped)
            written.append(f"alignment.yaml (proposals added for {', '.join(new_entries)})")
        (folder / "agreement.md").write_text(text, encoding="utf-8")
        (folder / "agreed_draft.yaml").write_text(agreed_draft(results), encoding="utf-8")
        written += ["agreement.md", "agreed_draft.yaml"]
    return text, written


def main(argv: list[str] | None = None, embed=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--case", help="only this case, e.g. T1")
    parser.add_argument("--threshold", type=float, default=0.75, help="minimum cosine similarity to pair two rows")
    parser.add_argument("--dry-run", action="store_true", help="print the report, write no file")
    parser.add_argument("--folder", type=Path, default=DEFAULT_FOLDER, help=argparse.SUPPRESS)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        text, written = run(args.folder, args.cases, args.case, args.threshold, args.dry_run, embed)
    except ValueError as error:
        raise SystemExit(f"error: {error}")
    print(text)
    if args.dry_run:
        print("(dry run: no file written)")
    elif written:
        print(f"written in {args.folder}: " + ", ".join(written))
    else:
        print("no case finished by both labellers: no file written")


if __name__ == "__main__":
    sys.exit(main())
