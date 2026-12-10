"""Detect sharp price declines in code, BEFORE the AI sees anything (Contract 2). Owner: Karl.

Rules (decision D8, thresholds per profile in profiles/*.yaml):
  - daily % change <= daily_drop_pct  AND  (change - benchmark change) <= relative_to_benchmark_pct
  - On a split date: recompute with split-adjusted prev close; a split-only move is NOT an event.
  - On an ex-dividend date: subtract the dividend from prev close; add "ex_dividend" to adjustments.
  - explain_cutoff = market close of the event date (16:00 ET). Sources published later may be
    reported, but must not be used to explain the move (checked in pipeline/verify).
"""
from __future__ import annotations


def detect_events(snapshot: dict, daily_drop_pct: float = -5.0, relative_pct: float = -3.0) -> list[dict]:
    """Return a list of Event dicts (pipeline/schemas.py) for the last trading day in the snapshot."""
    raise NotImplementedError("TODO (Karl)")
