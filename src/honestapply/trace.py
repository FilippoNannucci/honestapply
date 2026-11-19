"""The trace: what the system did, step by step. "The trace is your debugger" (Lab 2).

Every step is printed in the terminal and, at the end, saved as one JSON line per step in traces/.
The terminal shows a short, readable version of each step; the file keeps every detail.
"""
import json
import shutil
import textwrap
import time
from datetime import datetime
from pathlib import Path

from . import config

STEP_WIDTH = len("extract_requirements")      # the longest step name
PREFIX_WIDTH = len("[ 123.4s] ") + STEP_WIDTH + 1  # the time and step columns


def width() -> int:
    """Columns of the terminal, so lines never wrap even with a large font (110 if the output is not a terminal)."""
    return shutil.get_terminal_size((110, 40)).columns


def text_room() -> int:
    """Characters left for the text of a step, after the time and step columns."""
    return max(width() - PREFIX_WIDTH, 40)


def fit(text: str, room: int) -> str:
    """The text on one line, cut with … if it is longer than room."""
    text = " ".join(text.split())
    return text if len(text) <= room else text[: max(room - 1, 1)] + "…"


def rule(title: str) -> str:
    """A section title drawn as a line: ── TITLE ──────"""
    return f"── {title} ".ljust(min(width(), 90), "─")


class Trace:
    def __init__(self, case_id: str):
        self.case_id = case_id
        self.records: list[dict] = []
        self.started = time.time()

    def log(self, step: str, summary: str, *, show: str | None = None, hang: int = 2, **details) -> None:
        """Print the step in the terminal and keep its details for the file.

        The terminal shows `summary`, or `show` when given (a more readable version, possibly several lines).
        A line too long for the terminal continues below, indented by `hang`, at most 3 lines.
        """
        record = {"t": round(time.time() - self.started, 2), "step": step, "summary": summary, **details}
        self.records.append(record)
        lines: list[str] = []
        for text in (summary if show is None else show).split("\n"):
            lines += textwrap.wrap(text, text_room(), subsequent_indent=" " * hang,
                                   max_lines=3, placeholder=" …") or [""]
        print(f"[{record['t']:6.1f}s] {step:<{STEP_WIDTH}} {lines[0]}")
        for line in lines[1:]:
            print(" " * PREFIX_WIDTH + line)

    def heading(self, text: str = "") -> None:
        """An empty line, then a title (e.g. the next requirement). Terminal only: not a step, not saved."""
        print()
        if text:
            print(fit(text, width()))

    def save(self) -> Path:
        config.TRACE_DIR.mkdir(exist_ok=True)
        path = config.TRACE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}_{self.case_id}.jsonl"
        with path.open("w") as f:
            for record in self.records:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        return path
