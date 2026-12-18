"""Calibrate the sharp-decline thresholds (D6) on data through 2026-12-09. Owner: Karl.

    python -m data.calibration.calibrate --fetch-fred     # 6 FRED requests (cached): commodity history + vintages
    python -m data.calibration.calibrate                  # offline: reads data/cache/, writes data/calibration/results/

Method (data/calibration/README.md):
  Equities  daily % change = close / split-adjusted prev close - 1: prev close is divided by the split factor of any
            split dated after the previous bar up to this one. An ex-dividend day is measured as traded and only
            FLAGGED (not subtracted). This is exactly the Issue #8 rule in pipeline/detect/events.py, so a dividend-
            driven drop counts as an event here too (labelled ex_dividend), as it will in the live pipeline.
            relative = stock % - benchmark % (XOP for Maya, XLRE for Daniel), same date.
            Grid: absolute in ABS_GRID and/or relative in REL_GRID. An event = every active condition holds.
  Commodity WTI, Brent, Henry Hub from FRED, values AS KNOWN ON 2026-12-09 (real-time period = that day), so no
            later revision is used. Absolute threshold only (no benchmark). Separate grid.
  Publication lag  from FRED vintages: a value is counted as available on morning M only if its first
            publication date is strictly before M (a release ON day M might come after 06:00 ET).
Nothing here is tuned on 2026-12-10 or 2026-12-11.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import date, timedelta

import yaml

from data.calibration import common

END = "2026-12-09"
ABS_GRID = [None, -3.0, -4.0, -5.0, -6.0, -7.0, -8.0, -10.0]
REL_GRID = [None, -2.0, -3.0, -5.0]
COMMODITY_GRID = [-2.0, -3.0, -4.0, -5.0, -6.0, -8.0, -10.0]
COMMODITY_LONG_START = "2021-12-01"          # ~5 years; avoids the April 2020 negative-WTI print
VINTAGE_START = "2026-07-01"
TARGET = (0.5, 2.0)                          # indicative alerts per trading day per analyst (not a hard rule)
TRADING_DAYS_PER_MONTH = 21


class DataFormatError(ValueError):
    pass


# ------------------------------------------------------------------ loading (cached files only)
def _cached(function: str, symbol: str):
    p = common.av_cache_path(function, symbol)
    return json.loads(p.read_text(encoding="utf-8"))["response"] if p.exists() else None


def load_daily(symbol: str) -> dict[str, tuple[float, float]] | None:
    resp = _cached("TIME_SERIES_DAILY", symbol)
    if resp is None:
        return None
    ts = resp.get("Time Series (Daily)")
    if ts is None:
        raise DataFormatError(f"{symbol}: no 'Time Series (Daily)' in cached response (keys: {list(resp)[:5]})")
    return {d: (float(v["4. close"]), float(v["5. volume"])) for d, v in ts.items() if d <= END}


def load_dividends(symbol: str) -> dict[str, float] | None:
    resp = _cached("DIVIDENDS", symbol)
    if resp is None:
        return None
    rows = resp.get("data")
    if rows is None:
        raise DataFormatError(f"{symbol}: DIVIDENDS response has no 'data' list (keys: {list(resp)[:5]})")
    out = {}
    for r in rows:
        if "ex_dividend_date" not in r or "amount" not in r:
            raise DataFormatError(f"{symbol}: unexpected DIVIDENDS row fields {sorted(r)}")
        if r["amount"] not in ("None", "", None):
            out[r["ex_dividend_date"]] = out.get(r["ex_dividend_date"], 0.0) + float(r["amount"])
    return out


def load_splits(symbol: str) -> dict[str, float] | None:
    resp = _cached("SPLITS", symbol)
    if resp is None:
        return None
    rows = resp.get("data")
    if rows is None:
        raise DataFormatError(f"{symbol}: SPLITS response has no 'data' list (keys: {list(resp)[:5]})")
    out = {}
    for r in rows:
        if "effective_date" not in r or "split_factor" not in r:
            raise DataFormatError(f"{symbol}: unexpected SPLITS row fields {sorted(r)}")
        out[r["effective_date"]] = float(r["split_factor"])   # new shares per old share (to confirm on real data)
    return out


def daily_moves(symbol: str) -> tuple[dict[str, dict], list[str]]:
    """{date: {pct, raw_pct, close, prev_close, volume, adjustments}} and data-quality notes."""
    bars = load_daily(symbol)
    if bars is None:
        return {}, [f"{symbol}: no cached prices"]
    divs, splits = load_dividends(symbol), load_splits(symbol)
    notes = []
    if divs is None:
        notes.append(f"{symbol}: dividends not cached; moves NOT ex-dividend adjusted")
    if splits is None:
        notes.append(f"{symbol}: splits not cached; moves NOT split adjusted")
    divs, splits = divs or {}, splits or {}
    dates = sorted(bars)
    out = {}
    for prev_d, d in zip(dates, dates[1:]):
        prev_close, (close, vol) = bars[prev_d][0], bars[d]
        adj_prev, adjustments = prev_close, []
        ratio = 1.0
        for sd, r in splits.items():                 # same window as pipeline/detect/events.py::adjusted_move
            if prev_d < sd <= d and r > 0:
                ratio *= r
        if ratio != 1.0:
            adj_prev /= ratio
            adjustments.append(f"split:{ratio:g}")
        div = sum(a for ed, a in divs.items() if prev_d < ed <= d)
        if div:
            adjustments.append(f"ex_dividend:{div:g}")   # flagged, not subtracted (Issue #8 rule)
        out[d] = {"pct": (close / adj_prev - 1) * 100, "raw_pct": (close / prev_close - 1) * 100,
                  "close": close, "prev_close": prev_close, "volume": vol, "adjustments": adjustments}
    return out, notes


# ------------------------------------------------------------------ equity calibration
def is_event(pct: float, rel: float | None, a: float | None, r: float | None) -> bool:
    if a is not None and pct > a:
        return False
    if r is not None and (rel is None or rel > r):
        return False
    return True


def stats(per_day: list[int]) -> dict:
    n = len(per_day)
    total = sum(per_day)
    return {"trading_days": n, "events": total, "per_day": round(total / n, 3) if n else None,
            "per_month": round(total / n * TRADING_DAYS_PER_MONTH, 1) if n else None,
            "share_days_zero": round(sum(1 for x in per_day if x == 0) / n, 3) if n else None,
            "max_in_one_day": max(per_day) if per_day else None,
            "days_over_5": sum(1 for x in per_day if x > 5),
            "in_target_band": (TARGET[0] <= total / n <= TARGET[1]) if n else None}


def calibrate_equities(profile_id: str, prof: dict) -> tuple[list[dict], list[dict], list[str], list[str]]:
    bench = prof["benchmarks"][0]
    bench_moves, notes = daily_moves(bench)
    days = sorted(bench_moves)
    moves = {}
    for t in prof["tickers"]:
        m, n = daily_moves(t)
        moves[t], notes = m, notes + n
    candidates = []                                   # every day/ticker at or below the loosest grid point
    for t, m in moves.items():
        for d in days:
            if d in m:
                rel = m[d]["pct"] - bench_moves[d]["pct"]          # unrounded, like the detector
                if m[d]["pct"] <= max(a for a in ABS_GRID if a is not None) or rel <= max(r for r in REL_GRID if r is not None):
                    candidates.append({"profile": profile_id, "date": d, "ticker": t, "pct": m[d]["pct"],
                                       "raw_pct": m[d]["raw_pct"], "benchmark": bench, "benchmark_pct": bench_moves[d]["pct"],
                                       "relative_pct": rel, "close": m[d]["close"], "prev_close": m[d]["prev_close"],
                                       "adjustments": " ".join(m[d]["adjustments"])})
    rows = []
    for a in ABS_GRID:
        for r in REL_GRID:
            if a is None and r is None:
                continue
            per_day, per_ticker = [], Counter()
            for d in days:
                n = 0
                for c in (c for c in candidates if c["date"] == d):
                    if is_event(c["pct"], c["relative_pct"], a, r):
                        n += 1
                        per_ticker[c["ticker"]] += 1
                per_day.append(n)
            rows.append({"profile": profile_id, "abs_pct": a if a is not None else "", "rel_pct": r if r is not None else "",
                         **stats(per_day), "window": f"{days[0]}..{days[-1]}" if days else "",
                         "tickers_with_data": sum(1 for t in moves if moves[t]),
                         "events_by_ticker": " ".join(f"{t}:{n}" for t, n in per_ticker.most_common())})
    return rows, candidates, notes, days


# ------------------------------------------------------------------ commodities (FRED)
def fetch_fred(series: list[str]) -> None:
    for s in series:
        common.fred_observations(s, observation_start=COMMODITY_LONG_START, realtime_start=END, realtime_end=END,
                                 tag=f"asof_{END}")
        common.fred_observations(s, observation_start=VINTAGE_START, realtime_start=VINTAGE_START,
                                 realtime_end="2026-12-11", tag=f"vintages_{VINTAGE_START}_2026-12-11")
        print(f"FRED {s}: cached")


def _fred(series: str, tag: str) -> list[dict] | None:
    p = common.CACHE / "fred" / f"{series}__{tag}.json"
    return json.loads(p.read_text(encoding="utf-8"))["response"]["observations"] if p.exists() else None


def commodity_moves(series: str) -> dict[str, float] | None:
    obs = _fred(series, f"asof_{END}")
    if obs is None:
        return None
    vals = [(o["date"], float(o["value"])) for o in obs if o["value"] not in (".", "")]
    return {d: round((v / pv - 1) * 100, 4) for (pd_, pv), (d, v) in zip(vals, vals[1:]) if pv > 0}


def publication_lag(series: str) -> dict | None:
    obs = _fred(series, f"vintages_{VINTAGE_START}_2026-12-11")
    if obs is None:
        return None
    first_pub: dict[str, str] = {}
    for o in obs:
        if o["value"] in (".", ""):
            continue
        if o["date"] not in first_pub or o["realtime_start"] < first_pub[o["date"]]:
            first_pub[o["date"]] = o["realtime_start"]
    # skip the first week: its first vintage may be clipped to VINTAGE_START
    lags = [(date.fromisoformat(p) - date.fromisoformat(d)).days for d, p in first_pub.items() if d >= "2026-07-08"]
    if not lags:
        return {"series": series, "observations": 0}
    lags.sort()
    next_morning_ok = sum(1 for x in lags if x <= 0)          # published on the observation day itself
    return {"series": series, "observations": len(lags), "min_lag_days": lags[0],
            "median_lag_days": lags[len(lags) // 2], "max_lag_days": lags[-1],
            "share_known_before_next_morning": round(next_morning_ok / len(lags), 3),
            "rule": "available on morning M only if first publication date < M (calendar days)",
            "dec_10_06et_latest_observation_known": max((d for d, p in first_pub.items() if p < "2026-12-10"), default=None),
            "dec_11_06et_latest_observation_known": max((d for d, p in first_pub.items() if p < "2026-12-11"), default=None)}


def calibrate_commodities(series: list[str], equity_days: list[str]) -> tuple[list[dict], dict]:
    moves = {s: commodity_moves(s) for s in series}
    rows = []
    for window, lo in (("long", COMMODITY_LONG_START), ("equity_window", equity_days[0] if equity_days else END)):
        for a in COMMODITY_GRID:
            for s in series + ["ANY"]:
                srcs = series if s == "ANY" else [s]
                if any(moves[x] is None for x in srcs):
                    continue
                days = sorted({d for x in srcs for d in moves[x] if lo <= d <= END})
                per_day = [sum(1 for x in srcs if moves[x].get(d, 0) <= a) for d in days]
                st = stats(per_day)
                st.pop("in_target_band")
                rows.append({"window": window, "series": s, "abs_pct": a, **st})
    per_day_counts = {}
    for a in COMMODITY_GRID:
        per_day_counts[a] = defaultdict(int)
        for s in series:
            for d, p in (moves[s] or {}).items():
                if p <= a:
                    per_day_counts[a][d] += 1
    return rows, per_day_counts


# ------------------------------------------------------------------ output
def write_csv(name: str, rows: list[dict]) -> None:
    if not rows:
        return
    common.RESULTS.mkdir(parents=True, exist_ok=True)
    with (common.RESULTS / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)


def provenance() -> list[dict]:
    out = []
    for p in sorted((common.CACHE).rglob("*.json")):
        if p.name.startswith("_") or "edgar" in p.parts:
            continue
        meta = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(meta, dict) and "_fetched_at" in meta:
            out.append({"file": str(p.relative_to(common.CACHE.parent.parent)), "fetched_at": meta["_fetched_at"],
                        "request": meta.get("_request")})
    return out


def main() -> None:
    universe = yaml.safe_load((common.CALIBRATION / "universe_draft.yaml").read_text(encoding="utf-8"))
    eq_rows, cands, notes, maya_days = [], [], [], []
    for pid, prof in universe["profiles"].items():
        rows, c, n, days = calibrate_equities(pid, prof)
        eq_rows += rows
        cands += c
        notes += n
        if pid == "maya_oil_gas":
            maya_days = days
        if prof.get("supplementary"):             # stress test only: reported separately, never in the main rows
            sup = dict(prof, tickers=prof["tickers"] + prof["supplementary"])
            rows, c, n, _ = calibrate_equities(pid + "+supplementary", sup)
            eq_rows += rows
            cands += [x for x in c if x["ticker"] in prof["supplementary"]]
            notes += [x for x in n if any(x.startswith(s + ":") for s in prof["supplementary"])]
    series = universe["profiles"]["maya_oil_gas"].get("commodities_fred", [])
    com_rows, com_per_day = calibrate_commodities(series, maya_days)
    lags = [x for x in (publication_lag(s) for s in series) if x]

    combined = []                                     # Maya's total alerts/day = equities + commodities
    maya_c = [c for c in cands if c["profile"] == "maya_oil_gas"]
    for a in ABS_GRID:
        for r in REL_GRID:
            if a is None and r is None:
                continue
            for ca in COMMODITY_GRID:
                per_day = [sum(1 for c in maya_c if c["date"] == d and is_event(c["pct"], c["relative_pct"], a, r))
                           + com_per_day[ca].get(d, 0) for d in maya_days]
                combined.append({"equity_abs_pct": a if a is not None else "", "equity_rel_pct": r if r is not None else "",
                                 "commodity_abs_pct": ca, **stats(per_day)})

    write_csv("equity_grid.csv", eq_rows)
    write_csv("equity_candidate_moves.csv", sorted(cands, key=lambda c: (c["profile"], c["date"], c["ticker"])))
    write_csv("commodity_grid.csv", com_rows)
    write_csv("maya_combined_grid.csv", combined)
    (common.RESULTS / "run_info.json").write_text(json.dumps({
        "end": END, "abs_grid": ABS_GRID, "rel_grid": REL_GRID, "commodity_grid": COMMODITY_GRID,
        "target_alerts_per_day": TARGET, "universe": universe["profiles"], "data_quality_notes": notes,
        "fred_publication_lag": lags, "inputs": provenance()}, indent=2), encoding="utf-8")
    print(f"equity grid rows: {len(eq_rows)}, candidate moves: {len(cands)}, commodity rows: {len(com_rows)}")
    for n in notes:
        print("NOTE", n)
    for x in lags:
        print("LAG", x)
    print(f"results in {common.RESULTS}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch-fred", action="store_true")
    a = ap.parse_args()
    if a.fetch_fred:
        u = yaml.safe_load((common.CALIBRATION / "universe_draft.yaml").read_text(encoding="utf-8"))
        fetch_fred(u["profiles"]["maya_oil_gas"]["commodities_fred"])
    else:
        main()
