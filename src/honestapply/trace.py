"""The trace: what the system did, step by step. "The trace is your debugger" (Lab 2).

Every step is printed in the terminal and, at the end, saved as one JSON line per step in traces/.
"""
import json
import time
from datetime import datetime
from pathlib import Path

from . import config


class Trace:
    def __init__(self, case_id: str):
        self.case_id = case_id
        self.records: list[dict] = []
        self.started = time.time()

    def log(self, step: str, summary: str, **details) -> None:
        """One line in the terminal; the full details go to the file."""
        record = {"t": round(time.time() - self.started, 2), "step": step, "summary": summary, **details}
        self.records.append(record)
        print(f"[{record['t']:6.1f}s] {step:<22} {summary}")

    def save(self) -> Path:
        config.TRACE_DIR.mkdir(exist_ok=True)
        path = config.TRACE_DIR / f"{datetime.now():%Y-%m-%d_%H%M%S}_{self.case_id}.jsonl"
        with path.open("w") as f:
            for record in self.records:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        return path
