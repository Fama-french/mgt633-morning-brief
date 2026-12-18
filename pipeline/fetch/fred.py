"""FRED fetcher (Issue #3). Owner: Karl.

Series "as known on" a date: FRED's real-time period (realtime_start = realtime_end = that date) returns the values
that had been published by then, with no later revisions.

WHICH date is configurable, pending team approval (do not change the default without a "Contract change" PR):
  FRED_AS_KNOWN_RULE=as_of_date   (default; docs/architecture.md Contract 1 as written today)
                                  -> real-time date = the snapshot date
  FRED_AS_KNOWN_RULE=day_before   (proposed) -> real-time date = the calendar day before the snapshot date
Why it matters: FRED dates releases by calendar day only. A value first published ON the snapshot date may have come
out after the 06:00 ET cutoff. Measured for WTI/Brent/Henry Hub, Jul-Dec 2026: no daily value was published on its
own observation day; at 06:00 ET on Dec 10 and on Dec 11 the latest published value was Dec 8
(data/calibration/results/fred_publication_lag.json).

    python -m pipeline.fetch.fred --series DCOILWTICO,DGS10 --snapshot-date 2026-12-10 [--rule day_before] [--plan]
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date, timedelta

from pipeline.fetch import cache

RULES = ("as_of_date", "day_before")
DEFAULT_START = "2021-12-01"
COMMODITIES = ["DCOILWTICO", "DCOILBRENTEU", "DHHNGSP"]


def as_known_on(snapshot_date: str, rule: str | None = None) -> str:
    """The FRED real-time date to use for a snapshot, under the configured rule."""
    rule = rule or os.getenv("FRED_AS_KNOWN_RULE", "as_of_date")
    if rule not in RULES:
        raise ValueError(f"FRED_AS_KNOWN_RULE must be one of {RULES}, got {rule!r}")
    d = date.fromisoformat(snapshot_date)
    return (d - timedelta(days=1) if rule == "day_before" else d).isoformat()


def _cached_superset(series_id: str, known_on: str, start: str) -> dict | None:
    """Reuse an existing as-known file if it starts on or before the requested start (e.g. from Issue #1)."""
    p = cache.fred_cache_path(series_id, f"asof_{known_on}")
    if not p.exists():
        return None
    doc = json.loads(p.read_text(encoding="utf-8"))
    return doc if doc.get("_request", {}).get("observation_start", "9999") <= start else None


def observations(series_id: str, known_on: str, *, start: str = DEFAULT_START) -> dict:
    """Raw FRED response for series_id as known on `known_on` (an explicit date; see as_known_on()).
    Observations before `start` may be included when a wider cached file is reused."""
    hit = _cached_superset(series_id, known_on, start)
    if hit:
        return hit
    tag = f"asof_{known_on}" if not cache.fred_cache_path(series_id, f"asof_{known_on}").exists() \
        else f"asof_{known_on}__from_{start}"
    return cache.fred_observations(series_id, observation_start=start, realtime_start=known_on,
                                   realtime_end=known_on, tag=tag)


def fetch(series_id: str, snapshot_date: str, *, rule: str | None = None, start: str = DEFAULT_START) -> dict:
    """Series as known for a snapshot date, under the configured rule. Returns {"known_on", "rule", "data"}."""
    known_on = as_known_on(snapshot_date, rule)
    return {"known_on": known_on, "rule": rule or os.getenv("FRED_AS_KNOWN_RULE", "as_of_date"),
            "data": observations(series_id, known_on, start=start)}


def values(doc: dict) -> list[tuple[str, float]]:
    """(date, value) pairs from a FRED response, skipping missing values ('.')."""
    obs = doc["response"]["observations"]
    return [(o["date"], float(o["value"])) for o in obs if o.get("value") not in (".", "", None)]


def vintages(series_id: str, start: str, end: str) -> dict:
    """Every published vintage between start and end (for publication-lag evidence)."""
    return cache.fred_observations(series_id, observation_start=start, realtime_start=start, realtime_end=end,
                                   tag=f"vintages_{start}_{end}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--series", required=True, help="comma-separated FRED series ids")
    ap.add_argument("--snapshot-date", required=True)
    ap.add_argument("--rule", choices=RULES, help="overrides FRED_AS_KNOWN_RULE")
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--plan", action="store_true", help="show what is cached / missing; sends nothing")
    a = ap.parse_args(argv)
    known_on = as_known_on(a.snapshot_date, a.rule)
    for s in [x.strip() for x in a.series.split(",") if x.strip()]:
        if a.plan:
            print(f"{s}: as known on {known_on} -> {'cached' if _cached_superset(s, known_on, a.start) else 'missing'}")
            continue
        vals = values(observations(s, known_on, start=a.start))
        print(f"{s}: as known on {known_on}: {len(vals)} values, latest {vals[-1] if vals else None}")


if __name__ == "__main__":
    main()
