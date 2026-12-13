"""Alpha Vantage fetcher (Issue #3). Owner: Karl.

Free tier, verified 2026-12-12 with a free key (Issue #1 probe): TIME_SERIES_DAILY compact (latest 100 bars),
SPLITS and DIVIDENDS return data. NEWS_SENTIMENT answers "This is a premium endpoint", so news() returns
status "unavailable" (see data/README.md, "News"). Commodity prices come from FRED (fred.py). Alpha Vantage's own
WTI/BRENT/NATURAL_GAS data is documented as "retrieved from FRED", so it is not more timely.

Every call goes through pipeline.fetch.cache: cached forever, daily budget enforced, keys never printed.
Returns raw JSON. Trimming to as_of and normalizing happen in snapshot.py (#4).

    python -m pipeline.fetch.alpha_vantage --symbols XOP,XLRE,HPK --plan     # what would be sent; sends nothing
    python -m pipeline.fetch.alpha_vantage --symbols XOP,XLRE,HPK            # fetch what is missing, within budget
    python -m pipeline.fetch.alpha_vantage --universe data/calibration/universe_draft.yaml --plan
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

from pipeline.fetch import cache

PLACEHOLDER = re.compile(r"^(OG|CRE)\d+$")       # profiles/*.yaml placeholders until D5 is signed
REQUEST_ORDER = ("TIME_SERIES_DAILY", "DIVIDENDS", "SPLITS")   # prices first: they matter most


def fetch(function: str, symbol: str = "", *, budget: int = cache.AV_DAILY_LIMIT, **params) -> dict:
    """Generic cached request. Returns {"status": ..., "data": ...} (statuses: see cache.av_get)."""
    status, data = cache.av_get(function, symbol, extra_params={k: str(v) for k, v in params.items()}, budget=budget)
    return {"status": status, "data": data}


def daily(symbol: str, *, budget: int = cache.AV_DAILY_LIMIT) -> dict:
    """TIME_SERIES_DAILY compact: raw, as-traded OHLCV (not split/dividend adjusted), latest 100 bars."""
    return fetch("TIME_SERIES_DAILY", symbol, budget=budget, outputsize="compact")


def dividends(symbol: str, *, budget: int = cache.AV_DAILY_LIMIT) -> dict:
    return fetch("DIVIDENDS", symbol, budget=budget)


def splits(symbol: str, *, budget: int = cache.AV_DAILY_LIMIT) -> dict:
    return fetch("SPLITS", symbol, budget=budget)


def news(tickers: str, time_from: str, time_to: str, *, budget: int = cache.AV_DAILY_LIMIT) -> dict:
    """NEWS_SENTIMENT for a fixed window (YYYYMMDDTHHMM). Premium on the free tier: returns status 'unavailable'
    with the provider's message instead of raising, so callers can fall back (data/README.md, "News").
    Each call that is not cached spends one request, so callers should not loop over it."""
    status, data = cache.av_get("NEWS_SENTIMENT", "", cache_extra=f"{tickers}__{time_from}-{time_to}", budget=budget,
                                extra_params={"tickers": tickers, "time_from": time_from, "time_to": time_to,
                                              "sort": "EARLIEST", "limit": "1000"})
    return {"status": "unavailable" if status == "av_message" else status, "data": data}


# ---------------------------------------------------------------- planning a universe within the budget
def symbols_from_universe(path: Path) -> list[str]:
    """Benchmarks + tickers (+ supplementary) from a universe YAML (data/calibration format), a profile YAML,
    or a directory of profile YAMLs (profiles/)."""
    out: list[str] = []
    files = sorted(path.glob("*.yaml")) if path.is_dir() else [path]
    for f in files:
        doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        blocks = list(doc["profiles"].values()) if "profiles" in doc else [doc.get("universe", doc)]
        for b in blocks:
            for s in b.get("benchmarks", []) + b.get("tickers", []) + b.get("supplementary", []):
                if s not in out:
                    out.append(s)
    return out


def plan(symbols: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """Missing (function, symbol) requests in priority order, and the placeholder symbols that were refused."""
    refused = [s for s in symbols if PLACEHOLDER.match(s)]
    real: list[str] = []
    for s in symbols:
        if s not in refused and s.upper() not in real:
            real.append(s.upper())
    todo = [(f, s) for f in REQUEST_ORDER for s in real if not cache.av_cache_path(f, s).exists()]
    return todo, refused


def run(symbols: list[str], *, budget: int = cache.AV_DAILY_LIMIT, dry: bool = False) -> dict:
    todo, refused = plan(symbols)
    summary = {"missing": len(todo), "refused_placeholders": refused, "sent": 0, "fetched": 0, "messages": [],
               "stopped_over_budget": False, "used_today_before": cache.av_requests_today(), "todo": todo}
    if dry:
        return summary
    for function, symbol in todo:
        extra = {"outputsize": "compact"} if function == "TIME_SERIES_DAILY" else {}
        r = fetch(function, symbol, budget=budget, **extra)
        if r["status"] == "over_budget":
            summary["stopped_over_budget"] = True
            break
        summary["sent"] += 1
        if r["status"] == "fetched":
            summary["fetched"] += 1
        elif r["status"] == "av_message":
            summary["messages"].append({"function": function, "symbol": symbol, **r["data"]})
    summary["used_today_after"] = cache.av_requests_today()
    return summary


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--symbols", help="comma-separated symbols")
    src.add_argument("--universe", type=Path, help="universe YAML, profile YAML or the profiles/ directory")
    ap.add_argument("--plan", action="store_true", help="list missing requests; sends nothing")
    ap.add_argument("--budget", type=int, default=cache.AV_DAILY_LIMIT, help="stop at this many requests today (max 25)")
    a = ap.parse_args(argv)
    symbols = [s.strip() for s in a.symbols.split(",") if s.strip()] if a.symbols else symbols_from_universe(a.universe)
    s = run(symbols, budget=a.budget, dry=a.plan)
    if s["refused_placeholders"]:
        print(f"refused placeholder symbols (fill in profiles first, D5): {', '.join(s['refused_placeholders'])}")
    print(f"{len(symbols)} symbols; {s['missing']} requests missing from cache; "
          f"used today: {s['used_today_before']}/{min(a.budget, cache.AV_DAILY_LIMIT)}")
    if a.plan:
        for f, sym in s["todo"]:
            print(f"  todo {f} {sym}")
        return
    print(f"sent {s['sent']}, new cached {s['fetched']}; used today now {s['used_today_after']}"
          + ("; STOPPED at the daily budget - run again tomorrow (US/Eastern)" if s["stopped_over_budget"] else ""))
    for m in s["messages"]:
        print(f"  message, not cached: {m['function']} {m['symbol']}: {m['message'][:140]}")


if __name__ == "__main__":
    main()
