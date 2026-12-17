"""Issue #1 calibration vs Issue #8 detector (pipeline/detect/events.py): same daily moves and same event counts
per threshold pair over the calibration window. Run from the repo root: python -m data.calibration.check_parity"""
import importlib.util, glob, json, os, yaml
spec = importlib.util.spec_from_file_location("ev8", "pipeline/detect/events.py")
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
from data.calibration import calibrate as cal, common
# 1) daily moves, every cached ticker-day (dividend days included)
n = diff = 0
for f in sorted(glob.glob("data/cache/alpha_vantage/TIME_SERIES_DAILY/*.json")):
    t = os.path.basename(f)[:-5]; moves, _ = cal.daily_moves(t)
    bars = cal.load_daily(t); acts = (cal.load_splits(t) or {}, cal.load_dividends(t) or {})
    for prev_d, d in zip(sorted(bars), sorted(bars)[1:]):
        if d in moves:
            n += 1; m = ev.adjusted_move(bars, acts, d, prev_d)
            diff += abs(m["pct"] - moves[d]["pct"]) > 1e-9 or [a.split(":")[0] for a in moves[d]["adjustments"]] != m["adjustments"]
print(f"daily moves: {n} ticker-days, {diff} differences (pct and adjustment labels)")
# 2) event counts per grid point over the calibration window
draft = yaml.safe_load(open("data/calibration/universe_draft.yaml"))["profiles"]
for pid, prof in draft.items():
    rows, _, _, days = cal.calibrate_equities(pid, prof)
    prices, acts = {}, {}
    for t in prof["tickers"] + prof["benchmarks"]:
        p = common.av_cache_path("TIME_SERIES_DAILY", t)
        if not p.exists(): continue
        doc = json.load(open(p))["response"]
        doc["Time Series (Daily)"] = {d: v for d, v in doc["Time Series (Daily)"].items() if d <= cal.END}
        prices[t] = doc
        s, dv = cal.load_splits(t), cal.load_dividends(t)
        if s is not None and dv is not None:
            acts[t] = {"splits": [{"date": d, "ratio": r} for d, r in s.items()],
                       "dividends": [{"ex_date": d, "amount": a} for d, a in dv.items()]}
    snap = {"manifest": {"as_of": "2026-12-10T06:00:00-05:00", "universe": prof["tickers"], "benchmarks": prof["benchmarks"]},
            "prices": prices, "corporate_actions": acts, "macro": {}, "sources": []}
    grid = [(r["abs_pct"] if r["abs_pct"] != "" else None, r["rel_pct"] if r["rel_pct"] != "" else None) for r in rows]
    profile = {"profile_id": pid, "universe": {"tickers": prof["tickers"], "benchmarks": prof["benchmarks"]}}
    bt = ev.backtest(snap, profiles=[profile], days=len(days), grid=grid, commodity_grid=[], allow_unadjusted=True)
    got = {(r["daily_drop_pct"], r["relative_pct"]): r["events"] for r in bt["rows"]}
    mism = [(k, r["events"], got[k]) for k, r in zip(grid, rows) if got[k] != r["events"]]
    print(f"{pid}: {len(grid)} threshold pairs over {len(days)} days ({days[0]}..{days[-1]}): "
          f"{len(mism)} count differences {mism[:3]}")
