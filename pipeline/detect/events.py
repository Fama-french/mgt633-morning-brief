"""Detect sharp price declines in code, BEFORE the AI sees anything (Contract 2). Owner: Karl.

    python -m pipeline.detect.events --date 2026-12-10                       # official profiles' thresholds
    python -m pipeline.detect.events --date 2026-12-10 --daily-drop-pct -6 --relative-pct -4
    python -m pipeline.detect.events --date 2026-12-10 --backtest            # events per threshold, recent history
    python -m pipeline.detect.events --date 2026-12-10 --no-commodities      # stocks only (commodities are on by default)
    python -m pipeline.detect.events --date 2026-12-10 --root data/cache/preliminary_snapshots \
        --universe data/calibration/universe_draft.yaml --allow-unadjusted   # preliminary snapshots only

Stocks (thresholds per profile in profiles/*.yaml, decision D6):
  - The event day is the last trading day in the snapshot (the latest bar known at as_of). A ticker or
    benchmark without a bar that day is not judged on an older move; it is listed in the notes.
  - daily % change <= daily_drop_pct  AND  (change - benchmark change) <= relative_to_benchmark_pct.
    A threshold set to null in a profile is not applied (both null is an error).
  - Split between the two bars: prev close / ratio (ratio = new shares per old share), so a split-only move is
    SUPPRESSED (never an event). A real drop on a split day gets "split" in adjustments.
  - Ex-dividend between the two bars: the drop is measured as traded and FLAGGED with "ex_dividend" in adjustments,
    so the brief can say the dividend explains (part of) it. It is not suppressed: that is the ex-dividend trap.
  - The benchmark (XOP, XLRE) is split-adjusted the same way.
  - `prev_close` in the event is the split-adjusted previous close, so close / prev_close - 1 = pct_change.
  - explain_cutoff = market close of the event date (16:00 ET). Sources published later may be
    reported, but must not be used to explain the move (checked in pipeline/verify).
  - A ticker without corporate actions in the snapshot is skipped (an unrecorded split would look like a crash),
    unless allow_unadjusted=True (preliminary snapshots only).

Commodities (WTI, Brent, Henry Hub = FRED series in macro/), ON by default (commodities=False / --no-commodities):
  - Same rule on the latest observation known at as_of vs the previous one: % change <= commodity_drop_pct
    (profile `thresholds:`, default -5.0). There is no benchmark, so benchmark, benchmark_pct and relative_pct are
    null (Contract 2 allows this for commodity events). prev_close is the previous observation (no splits).
  - ticker = the FRED series id (DCOILWTICO...), never "WTI" (W&T Offshore is a stock ticker in the draft universe).
    A series is checked for each profile whose `indicators` list it.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date as Date, datetime, time
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import yaml

from pipeline import config

ET = ZoneInfo("America/New_York")
MARKET_CLOSE = time(16, 0)          # explain_cutoff
BAR_KNOWN = time(16, 30)            # a daily bar counts as known 30 min after the close (same as the snapshot builder)
DEFAULT_DAILY_DROP_PCT = -5.0       # used only when neither the caller nor the profile sets a threshold
DEFAULT_RELATIVE_PCT = -3.0
DEFAULT_COMMODITY_DROP_PCT = -5.0
COMMODITY_SERIES = {"DCOILWTICO": "WTI crude oil", "DCOILBRENTEU": "Brent crude oil",
                    "DHHNGSP": "Henry Hub natural gas"}
VOLUME_LOOKBACK = 20                # volume_ratio = event-day volume / average of the previous 20 bars
VOLUME_MIN_BARS = 5                 # fewer previous bars than this -> volume_ratio is null
BACKTEST_DAYS = 60                  # trading days counted by --backtest (about 3 months)
BACKTEST_GRID = [(-4.0, -2.0), (-5.0, -3.0), (-6.0, -3.0), (-6.0, -4.0), (-7.0, -4.0), (-8.0, -5.0)]
BACKTEST_COMMODITY_GRID = [-3.0, -4.0, -5.0, -6.0, -8.0]


# ============================================================================== inputs
def _bars(price_doc: dict) -> dict[str, tuple[float, float]]:
    """{date: (close, volume)} from an Alpha Vantage TIME_SERIES_DAILY document (raw, unadjusted)."""
    series = (price_doc or {}).get("Time Series (Daily)") or {}
    out = {}
    for d, bar in series.items():
        try:
            out[d] = (float(bar["4. close"]), float(bar["5. volume"]))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _observations(macro_doc: dict) -> dict[str, float]:
    """{date: value} from a FRED observations document; missing values (".") are skipped."""
    out = {}
    for o in (macro_doc or {}).get("observations") or []:
        try:
            out[o["date"]] = float(o["value"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _actions(doc: dict | None) -> tuple[dict[str, float], dict[str, float]] | None:
    """({split_date: ratio}, {ex_date: amount}) from a Contract 1 corporate_actions file; None if there is none."""
    if doc is None:
        return None
    splits, divs = {}, {}
    for s in doc.get("splits") or []:
        ratio = float(s["ratio"])
        if ratio > 0:
            splits[s["date"]] = splits.get(s["date"], 1.0) * ratio
    for dv in doc.get("dividends") or []:
        divs[dv["ex_date"]] = divs.get(dv["ex_date"], 0.0) + float(dv["amount"])
    return splits, divs


def _as_of(snapshot: dict) -> datetime | None:
    raw = (snapshot.get("manifest") or {}).get("as_of")
    if not raw:
        return None
    t = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    return t if t.tzinfo else None


def _known(d: str, as_of: datetime | None) -> bool:
    """A bar or observation is usable only if complete at as_of (the snapshot should already guarantee this)."""
    if as_of is None:
        return True
    return datetime.combine(Date.fromisoformat(d), BAR_KNOWN, ET) <= as_of


def _cutoff(d: str) -> str:
    return datetime.combine(Date.fromisoformat(d), MARKET_CLOSE, ET).isoformat()


def load_profiles(path: str | Path | None = None) -> list[dict]:
    """Profiles as {profile_id, universe: {tickers, benchmarks}, indicators, thresholds}.

    Default: profiles/*.yaml. A draft universe file (data/calibration/universe_draft.yaml, `profiles:` block) gives
    tickers and benchmarks; indicators and thresholds come from the official profile with the same id."""
    official = {}
    for f in sorted(config.PROFILES.glob("*.yaml")):
        p = yaml.safe_load(f.read_text(encoding="utf-8"))
        official[p["profile_id"]] = p
    if path is None:
        return list(official.values())
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if "profiles" not in doc:
        return [doc]
    out = []
    for pid, block in doc["profiles"].items():
        base = official.get(pid, {})
        out.append({"profile_id": pid,
                    "universe": {"tickers": block.get("tickers") or [], "benchmarks": block.get("benchmarks") or [],
                                 "test_tickers": (base.get("universe") or {}).get("test_tickers") or []},
                    "indicators": base.get("indicators") or [],
                    "thresholds": block.get("thresholds") or base.get("thresholds") or {}})
    return out


def ticker_rules(profiles: list[dict], daily_drop_pct: float | None = None,
                 relative_pct: float | None = None) -> tuple[dict[str, dict], list[str]]:
    """{ticker: {profile_id, benchmark, daily_drop_pct, relative_pct}} and notes.
    Explicit arguments override every profile; otherwise each profile's thresholds; otherwise the defaults."""
    rules, notes = {}, []
    for p in profiles:
        uni = p.get("universe") or {}
        benchmarks = [str(b).upper() for b in uni.get("benchmarks") or []]
        th = p.get("thresholds") or {}
        drop = daily_drop_pct if daily_drop_pct is not None else th.get("daily_drop_pct", DEFAULT_DAILY_DROP_PCT)
        rel = relative_pct if relative_pct is not None else th.get("relative_to_benchmark_pct", DEFAULT_RELATIVE_PCT)
        if drop is None and rel is None:
            raise ValueError(f"profile {p.get('profile_id')}: both thresholds are null, so every day would be an event")
        if not benchmarks:
            notes.append(f"profile {p.get('profile_id')}: no benchmark, its tickers are not checked")
            continue
        # test_tickers: Anna's planted fictional names (prices in snapshot planted/). Checked like real tickers;
        # the snapshot builder ignores them, so it never requests data for them.
        for t in list(uni.get("tickers") or []) + list(uni.get("test_tickers") or []):
            t = str(t).upper()
            if t in rules:
                notes.append(f"{t}: in profiles {rules[t]['profile_id']} and {p.get('profile_id')}; "
                             f"using {rules[t]['profile_id']}")
                continue
            rules[t] = {"profile_id": p.get("profile_id"), "benchmark": benchmarks[0],
                        "daily_drop_pct": drop, "relative_pct": rel}
    return rules, notes


def commodity_rules(profiles: list[dict], commodity_drop_pct: float | None = None) -> dict[str, float]:
    """{FRED series: threshold}. A series is checked if a profile lists it in `indicators`; if several do, the
    least strict threshold is used, so no reader misses a move their own threshold would catch."""
    rules: dict[str, float] = {}
    for p in profiles:
        th = p.get("thresholds") or {}
        a = commodity_drop_pct if commodity_drop_pct is not None else th.get("commodity_drop_pct",
                                                                                DEFAULT_COMMODITY_DROP_PCT)
        if a is None:
            continue
        for s in p.get("indicators") or []:
            if s in COMMODITY_SERIES:
                rules[s] = max(rules.get(s, a), a)
    return rules


# ============================================================================== arithmetic
def adjusted_move(bars: dict[str, tuple[float, float]], actions, d: str, prev_d: str) -> dict:
    """Move from prev_d to d with the previous close split-adjusted for splits dated (prev_d, d].
    A dividend in that window is flagged, not subtracted (the move is what the stock did)."""
    close, prev_close = bars[d][0], bars[prev_d][0]
    splits, divs = actions or ({}, {})
    adj, adjustments = prev_close, []
    ratio = 1.0
    for sd, r in splits.items():
        if prev_d < sd <= d:
            ratio *= r
    if ratio != 1.0:
        adj /= ratio
        adjustments.append("split")
    dividend = sum(a for ed, a in divs.items() if prev_d < ed <= d)
    if dividend:
        adjustments.append("ex_dividend")
    if adj <= 0:
        raise ValueError(f"previous close {adj:g} is not positive")
    return {"close": close, "raw_prev_close": prev_close, "prev_close": adj, "dividend": dividend,
            "pct": (close / adj - 1) * 100, "adjustments": adjustments}


def volume_ratio(bars: dict[str, tuple[float, float]], actions, d: str) -> float | None:
    """Event-day volume / average volume of the previous VOLUME_LOOKBACK bars, split-adjusted."""
    splits = (actions or ({}, {}))[0]
    prior = sorted(x for x in bars if x < d)[-VOLUME_LOOKBACK:]
    if len(prior) < VOLUME_MIN_BARS:
        return None
    vols = []
    for x in prior:
        factor = 1.0
        for sd, r in splits.items():
            if x < sd <= d:
                factor *= r            # old shares -> new shares
        vols.append(bars[x][1] * factor)
    avg = mean(vols)
    return round(bars[d][1] / avg, 2) if avg > 0 else None


def is_event(pct: float, rel: float | None, drop: float | None, rel_threshold: float | None) -> bool:
    """Same rule as data/calibration/calibrate.py::is_event (a null threshold is not applied)."""
    if drop is not None and pct > drop:
        return False
    if rel_threshold is not None and (rel is None or rel > rel_threshold):
        return False
    return True


# ============================================================================== detection
class _Prepared:
    """Snapshot data parsed once: bars known at as_of, corporate actions, macro observations."""

    def __init__(self, snapshot: dict):
        as_of = _as_of(snapshot)
        manifest = snapshot.get("manifest") or {}
        self.prices = {str(k).upper(): v for k, v in (snapshot.get("prices") or {}).items()}
        self.actions = {str(k).upper(): _actions(v) for k, v in (snapshot.get("corporate_actions") or {}).items()}
        self.bars = {t: {d: v for d, v in _bars(doc).items() if _known(d, as_of)} for t, doc in self.prices.items()}
        self.macro = {str(k).upper(): {d: v for d, v in _observations(doc).items() if _known(d, as_of)}
                      for k, doc in (snapshot.get("macro") or {}).items()}
        self.universe = {str(t).upper() for t in manifest.get("universe") or []}
        self.benchmarks = {str(b).upper() for b in manifest.get("benchmarks") or []}
        last = [max(v) for v in self.bars.values() if v]
        self.last_day = max(last) if last else None
        self.days = sorted({d for v in self.bars.values() for d in v})


def _stock_move(p: _Prepared, t: str, rule: dict, day: str, allow_unadjusted: bool,
                notes: list[str] | None) -> dict | None:
    """The ticker's and its benchmark's move on `day`, or None (with a note) if it can't be measured."""
    def note(msg):
        if notes is not None:
            notes.append(msg)
    b, tb, bb = rule["benchmark"], p.bars.get(t) or {}, p.bars.get(rule["benchmark"]) or {}
    if day not in tb:
        return note(f"{t}: no bar on {day}; not checked")
    if day not in bb:
        return note(f"{t}: benchmark {b} has no bar on {day}; not checked")
    prev_t = max((d for d in tb if d < day), default=None)
    prev_b = max((d for d in bb if d < day), default=None)
    if prev_t is None or prev_b is None:
        return note(f"{t}: no previous bar for {t if prev_t is None else b}; not checked")
    if prev_t != prev_b:
        note(f"{t}: previous bar {prev_t} differs from {b}'s {prev_b} (gap in trading); move measured from {prev_t}")
    acts_t, acts_b = p.actions.get(t), p.actions.get(b)
    missing = [x for x, a in ((t, acts_t), (b, acts_b)) if a is None]
    if missing and not allow_unadjusted:
        return note(f"{t}: corporate actions missing for {', '.join(missing)}; not checked "
                    f"(an unrecorded split would look like a crash)")
    if missing:
        note(f"{t}: corporate actions missing for {', '.join(missing)}; move NOT adjusted (preliminary)")
    try:
        mt, mb = adjusted_move(tb, acts_t, day, prev_t), adjusted_move(bb, acts_b, day, prev_b)
    except ValueError as e:
        return note(f"{t}: {e}; not checked")
    return {"t": mt, "b": mb, "rel": mt["pct"] - mb["pct"], "acts": acts_t}


def _commodity_move(p: _Prepared, s: str, day: str | None = None) -> dict | None:
    obs = p.macro.get(s) or {}
    dates = sorted(obs)
    if day is None:
        day = dates[-1] if dates else None
    if day not in obs:
        return None
    prev = max((d for d in dates if d < day), default=None)
    if prev is None or obs[prev] <= 0:
        return None
    return {"date": day, "close": obs[day], "prev_close": obs[prev], "pct": (obs[day] / obs[prev] - 1) * 100}


def scan(snapshot: dict, daily_drop_pct: float | None = None, relative_pct: float | None = None, *,
         profiles: list[dict] | None = None, allow_unadjusted: bool = False, commodities: bool = True,
         commodity_drop_pct: float | None = None) -> tuple[list[dict], list[str]]:
    """(events, notes). Notes say what could not be checked and why; they are not part of Contract 2."""
    profiles = profiles if profiles is not None else load_profiles()
    rules, notes = ticker_rules(profiles, daily_drop_pct, relative_pct)
    p = _Prepared(snapshot)
    benchmarks = p.benchmarks | {r["benchmark"] for r in rules.values()}
    for t in sorted(p.universe - set(p.prices) - benchmarks):
        notes.append(f"{t}: in the snapshot universe but has no prices; not checked")
    events = []
    day = p.last_day
    if day is None:
        notes.append("no price bars in the snapshot")
    for t in sorted(set(p.prices) - benchmarks) if day else []:
        rule = rules.get(t)
        if rule is None:
            notes.append(f"{t}: not in any profile, so no benchmark or threshold; not checked")
            continue
        m = _stock_move(p, t, rule, day, allow_unadjusted, notes)
        if m is None or not is_event(m["t"]["pct"], m["rel"], rule["daily_drop_pct"], rule["relative_pct"]):
            continue
        events.append({
            "event_id": f"drop:{t}:{day}", "ticker": t, "type": "price_decline", "date": day,
            "close": m["t"]["close"], "prev_close": round(m["t"]["prev_close"], 4),
            "pct_change": round(m["t"]["pct"], 2), "benchmark": rule["benchmark"],
            "benchmark_pct": round(m["b"]["pct"], 2), "relative_pct": round(m["rel"], 2),
            "volume_ratio": volume_ratio(p.bars[t], m["acts"], day),
            "adjustments": m["t"]["adjustments"], "explain_cutoff": _cutoff(day),
        })
    if commodities:
        for s, a in sorted(commodity_rules(profiles, commodity_drop_pct).items()):
            m = _commodity_move(p, s)
            if m is None:
                notes.append(f"{s}: fewer than two observations known at as_of; not checked")
                continue
            if m["pct"] <= a:
                events.append({
                    "event_id": f"drop:{s}:{m['date']}", "ticker": s, "type": "price_decline", "date": m["date"],
                    "close": m["close"], "prev_close": m["prev_close"], "pct_change": round(m["pct"], 2),
                    "benchmark": None, "benchmark_pct": None, "relative_pct": None, "volume_ratio": None,
                    "adjustments": [], "explain_cutoff": _cutoff(m["date"]),
                })
    events.sort(key=lambda e: (e["relative_pct"] if e["relative_pct"] is not None else e["pct_change"], e["ticker"]))
    return events, notes


def detect_events(snapshot: dict, daily_drop_pct: float | None = None, relative_pct: float | None = None, *,
                  profiles: list[dict] | None = None, allow_unadjusted: bool = False,
                  commodities: bool = True) -> list[dict]:
    """Return a list of Event dicts (pipeline/schemas.py) for the last trading day in the snapshot.

    Thresholds: the arguments if given (they override every profile), else each ticker's profile in profiles/*.yaml.
    commodities=True (default) adds WTI/Brent/Henry Hub events, with null benchmark fields (Contract 2)."""
    return scan(snapshot, daily_drop_pct, relative_pct, profiles=profiles, allow_unadjusted=allow_unadjusted,
                commodities=commodities)[0]


# ============================================================================== backtest (threshold proposal, D6)
def backtest(snapshot: dict, *, profiles: list[dict] | None = None, days: int = BACKTEST_DAYS,
             grid=BACKTEST_GRID, commodity_grid=BACKTEST_COMMODITY_GRID, allow_unadjusted: bool = False) -> dict:
    """How many events each threshold pair would have flagged per profile over the last `days` trading days,
    using exactly the detection rule above (one event day at a time, only data before as_of)."""
    profiles = profiles if profiles is not None else load_profiles()
    p = _Prepared(snapshot)
    window = p.days[-days:]
    rows, checked = [], {}
    for prof in profiles:
        pid = prof.get("profile_id")
        base_rules, _ = ticker_rules([prof])
        names = sorted(t for t in base_rules if t in p.prices)
        moves = {(t, d): _stock_move(p, t, base_rules[t], d, allow_unadjusted, None) for t in names for d in window}
        checked[pid] = {"tickers": names, "ticker_days_measured": sum(1 for v in moves.values() if v)}
        for drop, rel in grid:
            per_day = [sum(1 for t in names if moves[(t, d)] and is_event(moves[(t, d)]["t"]["pct"],
                                                                          moves[(t, d)]["rel"], drop, rel))
                       for d in window]
            n = len(window)
            rows.append({"profile_id": pid, "kind": "stocks", "daily_drop_pct": drop, "relative_pct": rel,
                         "trading_days": n, "events": sum(per_day),
                         "events_per_day": round(sum(per_day) / n, 2) if n else None,
                         "days_with_any": sum(1 for x in per_day if x), "max_in_one_day": max(per_day, default=0)})
        series = sorted(s for s in prof.get("indicators") or [] if s in COMMODITY_SERIES and p.macro.get(s))
        if series:
            obs_days = sorted({d for s in series for d in p.macro[s]})[-days:]
            cm = {(s, d): _commodity_move(p, s, d) for s in series for d in obs_days}
            for a in commodity_grid:
                per_day = [sum(1 for s in series if cm[(s, d)] and cm[(s, d)]["pct"] <= a) for d in obs_days]
                rows.append({"profile_id": pid, "kind": "commodities", "daily_drop_pct": a, "relative_pct": None,
                             "trading_days": len(obs_days), "events": sum(per_day),
                             "events_per_day": round(sum(per_day) / len(obs_days), 2) if obs_days else None,
                             "days_with_any": sum(1 for x in per_day if x),
                             "max_in_one_day": max(per_day, default=0)})
    return {"window": [window[0], window[-1]] if window else None, "checked": checked, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Detect sharp price declines in a snapshot (Contract 2).")
    ap.add_argument("--date", required=True, help="snapshot date, e.g. 2026-12-10")
    ap.add_argument("--root", help="folder holding <date>/ (default data/snapshots)")
    ap.add_argument("--universe", help="profiles YAML or draft universe (default profiles/*.yaml)")
    ap.add_argument("--daily-drop-pct", type=float, help="override every profile's daily_drop_pct")
    ap.add_argument("--relative-pct", type=float, help="override every profile's relative_to_benchmark_pct")
    ap.add_argument("--no-commodities", dest="commodities", action="store_false",
                    help="skip WTI/Brent/Henry Hub (checked by default; their benchmark fields are null)")
    ap.add_argument("--commodities", dest="commodities", action="store_true", help=argparse.SUPPRESS)  # old flag
    ap.set_defaults(commodities=True)
    ap.add_argument("--backtest", action="store_true", help="count events per threshold over recent history")
    ap.add_argument("--days", type=int, default=BACKTEST_DAYS, help="backtest window in trading days")
    ap.add_argument("--allow-unadjusted", action="store_true",
                    help="preliminary only: also check tickers without corporate actions")
    ap.add_argument("--out", help="write the JSON here as well (run_morning writes runs/<date>/events.json itself)")
    args = ap.parse_args(argv)

    from pipeline.fetch.snapshot import load_snapshot
    if args.root:
        config.SNAPSHOTS = Path(args.root)
    snapshot = load_snapshot(args.date)
    profiles = load_profiles(args.universe) if args.universe else None
    if args.backtest:
        result, notes = backtest(snapshot, profiles=profiles, days=args.days,
                                 allow_unadjusted=args.allow_unadjusted), []
    else:
        result, notes = scan(snapshot, args.daily_drop_pct, args.relative_pct, profiles=profiles,
                             allow_unadjusted=args.allow_unadjusted, commodities=args.commodities)
    text = json.dumps(result, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    for n in notes:
        print("note:", n, file=sys.stderr)
    if not args.backtest:
        print(f"{len(result)} event(s); {len(notes)} note(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
