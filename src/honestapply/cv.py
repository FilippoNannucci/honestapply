"""Load the CV as a list of numbered facts (CON1, EDU1, EXP3, ...).

Rules, not an LLM: a Markdown CV is already structured, so plain code is enough and never invents.
Every claim HonestApply makes later must point to one of these ids.
(For PDF CVs an LLM-based parse_cv can replace this function later.)
"""
from dataclasses import dataclass
from pathlib import Path

PREFIX = {"education": "EDU", "experience": "EXP", "projects": "PRJ", "skills": "SKL", "languages": "LNG"}


@dataclass
class CVLine:
    id: str              # e.g. "EXP2"
    section: str         # e.g. "Experience"
    text: str            # the fact, as written in the CV
    context: str | None  # for a sub-bullet, the line above it (e.g. which internship)


def load_cv(path: str | Path) -> list[CVLine]:
    lines: list[CVLine] = []
    counters: dict[str, int] = {}
    section, parent = "Other", None
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if stripped.startswith("## "):          # a new section, e.g. "## Experience"
            section, parent = stripped[3:].strip(), None
            continue
        if not stripped.startswith("- "):        # only bullet points are facts
            continue
        text = stripped[2:].replace("**", "").strip()
        is_sub_bullet = raw.startswith((" ", "\t"))
        prefix = PREFIX.get(section.lower(), "OTH")
        counters[prefix] = counters.get(prefix, 0) + 1
        lines.append(CVLine(f"{prefix}{counters[prefix]}", section, text, parent if is_sub_bullet else None))
        if not is_sub_bullet:
            parent = text
    return lines
