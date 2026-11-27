"""Audit trail: every run writes JSONL traces.

One event per line: timestamp, run id, step, event, detail, outcome.
Traces are the live-monitoring + audit-trail evidence for the safety
bonus, and the raw material for the Trap Pack RESULTS.md table.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]


class TraceWriter:
    def __init__(self, trace_dir: str, run_id: str | None = None):
        self.run_id = run_id or new_run_id()
        self.dir = trace_dir
        os.makedirs(trace_dir, exist_ok=True)
        self.path = os.path.join(trace_dir, f"run-{self.run_id}.jsonl")
        self._n = 0

    def event(self, step: str, event: str, detail: dict | None = None,
              outcome: str = "") -> dict:
        rec = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "seq": self._n,
            "step": step,
            "event": event,
            "detail": detail or {},
            "outcome": outcome,
        }
        self._n += 1
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    @property
    def count(self) -> int:
        return self._n
