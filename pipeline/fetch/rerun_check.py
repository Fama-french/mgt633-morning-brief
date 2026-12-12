"""Evidence for Issue #3 "Re-running uses the cache (0 new API calls)". Owner: Karl.

Blocks the network (any HTTP request raises), then replays the fetches for a universe from the cache:
Alpha Vantage prices/dividends/splits, FRED series as known for each snapshot date under both date rules, and EDGAR
recent filings + press-release exhibits. Reports what was served from the cache, what is not cached yet (never fetched
here), and the number of network calls attempted (must be 0).

    python -m pipeline.fetch.rerun_check --universe data/calibration/universe_draft.yaml \
        --dates 2026-12-10,2026-12-11 --since 2026-09-01 [--out tests/results/<date>_fetch-rerun-check.txt]
"""
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from unittest import mock

import requests

from pipeline.fetch import alpha_vantage, cache, edgar, fred

FRED_SERIES = ["DCOILWTICO", "DCOILBRENTEU", "DHHNGSP", "DGS10", "BAMLC0A0CM", "FEDFUNDS"]
ETFS = {"XOP", "XLRE"}


class NetworkBlocked(RuntimeError):
    pass


def _blocked(*args, **kwargs):
    raise NetworkBlocked("network call attempted during re-run check")


def check(universe: Path, dates: list[str], since: str) -> list[str]:
    lines: list[str] = []
    symbols = alpha_vantage.symbols_from_universe(universe)
    with mock.patch.object(requests, "get", side_effect=_blocked):
        calls_before = cache.network_calls
        todo, refused = alpha_vantage.plan(symbols)
        served = 0
        for f in alpha_vantage.REQUEST_ORDER:
            for s in symbols:
                if (f, s.upper()) not in todo and s not in refused:
                    assert alpha_vantage.fetch(f, s)["status"] == "cached"
                    served += 1
        lines.append(f"Alpha Vantage: {served} responses served from cache; {len(todo)} not cached yet (not fetched): "
                     + (", ".join(f"{f}:{s}" for f, s in todo) or "none"))

        n = 0
        for d in dates:
            for rule in fred.RULES:
                for s in FRED_SERIES:
                    known = fred.as_known_on(d, rule)
                    if fred._cached_superset(s, known, fred.DEFAULT_START):
                        fred.fetch(s, d, rule=rule)
                        n += 1
                    else:
                        lines.append(f"FRED: {s} as known on {known} not cached yet")
        lines.append(f"FRED: {n} series-date-rule combinations served from cache")

        filings = exhibits = 0
        for s in symbols:
            if s in ETFS or s in refused:
                continue
            for d in dates:
                try:
                    fs = edgar.recent_filings(s, since=since, until=f"{d}T06:00:00-05:00")
                except NetworkBlocked:
                    lines.append(f"EDGAR: {s} filings list not cached yet")
                    continue
                filings += len(fs)
                for f in fs:
                    if f["form"].startswith("8-K"):
                        try:
                            exhibits += len(edgar.press_releases(f))
                        except NetworkBlocked:
                            lines.append(f"EDGAR: {s} {f['accession']} index not cached yet")
        lines.append(f"EDGAR: {filings} filing records and {exhibits} EX-99 exhibits served from cache")
        attempted = cache.network_calls - calls_before
    lines.append(f"NETWORK CALLS ATTEMPTED: {attempted}")
    return lines


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--universe", type=Path, required=True)
    ap.add_argument("--dates", default="2026-12-10,2026-12-11")
    ap.add_argument("--since", default="2026-09-01")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    lines = [f"Re-run check {datetime.now(cache.ET).isoformat(timespec='seconds')} universe={a.universe.name} "
             f"dates={a.dates} since={a.since}"] + check(a.universe, a.dates.split(","), a.since)
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
