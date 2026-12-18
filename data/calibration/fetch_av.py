"""Alpha Vantage requests for Issue #1, in priority order, within the daily budget. Owner: Karl.

    python -m data.calibration.fetch_av --probe                 # 6 requests: test free-tier access (all reusable)
    python -m data.calibration.fetch_av --universe              # prices, then dividends, then splits for universe_draft.yaml
    python -m data.calibration.fetch_av --status                # what is cached / missing, requests used today
    options: --budget N   stop after N requests today (default and maximum: 25)

Re-running is free for anything already cached. Nothing here prints the key or a request URL.
The probe writes data/calibration/results/av_endpoint_probe.json (commit it: evidence of what the free key returned).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime

import yaml

from data.calibration import common

# Every probe is a request we need anyway, so no request is spent only on testing.
PROBES = [
    ("TIME_SERIES_DAILY", "XOP", {"outputsize": "compact"}, ""),
    ("TIME_SERIES_DAILY", "XLRE", {"outputsize": "compact"}, ""),
    ("DIVIDENDS", "XOP", {}, ""),
    ("SPLITS", "XOP", {}, ""),
    ("ETF_PROFILE", "XOP", {}, ""),          # candidate pool for Maya (holdings), if free
    ("NEWS_SENTIMENT", "", {"tickers": "XOP", "time_from": "20261201T0000", "time_to": "20261210T0600",
                            "sort": "EARLIEST", "limit": "50"}, "XOP__20261201-20261210T0600"),
]


def load_universe() -> dict:
    return yaml.safe_load((common.CALIBRATION / "universe_draft.yaml").read_text(encoding="utf-8"))


def universe_requests(u: dict) -> list[tuple[str, str, dict]]:
    symbols: list[str] = []
    for prof in u["profiles"].values():
        for s in prof.get("benchmarks", []) + prof.get("tickers", []):
            if s and s not in symbols:
                symbols.append(s)
    reqs = [("TIME_SERIES_DAILY", s, {"outputsize": "compact"}) for s in symbols]   # 1. prices first
    reqs += [("DIVIDENDS", s, {}) for s in symbols]                                  # 2. ex-div adjustments
    reqs += [("SPLITS", s, {}) for s in symbols]                                     # 3. split adjustments
    return reqs


def summarize(status: str, data) -> dict:
    if status == "av_message":
        return {"outcome": "message_not_data", **data}
    if status == "over_budget":
        return {"outcome": "not_sent_over_budget"}
    resp = data["response"]
    keys = list(resp)[:6] if isinstance(resp, dict) else []
    n = None
    if isinstance(resp, dict):
        for k, v in resp.items():
            if isinstance(v, (list, dict)) and k != "Meta Data":
                n = len(v)
                break
    return {"outcome": "data", "top_level_keys": keys, "records_in_first_collection": n}


def run_probe(budget: int) -> None:
    out = []
    for function, symbol, params, extra in PROBES:
        status, data = common.av_get(function, symbol, extra_params=params, cache_extra=extra, budget=budget)
        row = {"function": function, "symbol": symbol or params.get("tickers"),
               "params": {k: v for k, v in params.items()}, "status": status, **summarize(status, data)}
        out.append(row)
        print(f"{function:18} {row['symbol']:5} -> {row['outcome']}")
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    path = common.RESULTS / "av_endpoint_probe.json"
    path.write_text(json.dumps({"probed_at": datetime.now(common.ET).isoformat(timespec="seconds"),
                                "note": "Free Alpha Vantage key. 'message_not_data' = the API answered with a "
                                        "message (premium / limit / error) instead of data; message text is quoted.",
                                "results": out}, indent=2), encoding="utf-8")
    print(f"wrote {path.relative_to(common.CALIBRATION.parent.parent)}  (requests today: {common.av_requests_today()})")


def run_universe(budget: int, dry: bool) -> None:
    reqs = universe_requests(load_universe())
    missing = [r for r in reqs if not common.av_cache_path(r[0], r[1]).exists()]
    print(f"{len(reqs)} requests needed, {len(reqs) - len(missing)} cached, {len(missing)} to fetch; "
          f"used today: {common.av_requests_today()}/{min(budget, common.AV_DAILY_LIMIT)}")
    if dry:
        for f, s, _ in missing:
            print(f"  todo {f} {s}")
        return
    for f, s, p in missing:
        status, data = common.av_get(f, s, extra_params=p, budget=budget)
        print(f"{f:18} {s:6} -> {status}" + (f" ({data['message_key']}: {data['message'][:120]})" if status == "av_message" else ""))
        if status == "over_budget":
            print("Daily budget reached. Run again tomorrow (ET); cached files are kept.")
            break


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--universe", action="store_true")
    ap.add_argument("--status", action="store_true", help="list what is missing; sends nothing")
    ap.add_argument("--prices", help="comma-separated symbols: daily prices only (price checks for candidates)")
    ap.add_argument("--adjustments", help="comma-separated symbols: DIVIDENDS then SPLITS (e.g. supplementary names)")
    ap.add_argument("--budget", type=int, default=common.AV_DAILY_LIMIT)
    a = ap.parse_args()
    if a.probe:
        run_probe(a.budget)
    if a.prices:
        for sym in [s.strip().upper() for s in a.prices.split(",") if s.strip()]:
            status, data = common.av_get("TIME_SERIES_DAILY", sym, extra_params={"outputsize": "compact"}, budget=a.budget)
            print(f"TIME_SERIES_DAILY  {sym:6} -> {status}")
            if status == "over_budget":
                break
    if a.adjustments:
        syms = [s.strip().upper() for s in a.adjustments.split(",") if s.strip()]
        for function in ("DIVIDENDS", "SPLITS"):
            for sym in syms:
                status, _ = common.av_get(function, sym, budget=a.budget)
                print(f"{function:18} {sym:6} -> {status}")
                if status == "over_budget":
                    raise SystemExit("Daily budget reached; cached files are kept.")
    if a.universe or a.status:
        run_universe(a.budget, dry=a.status)
