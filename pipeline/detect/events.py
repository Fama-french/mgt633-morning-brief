"""Detect sharp price declines in code, BEFORE the AI sees anything (Contract 2). Owner: Karl.

    python -m pipeline.detect.events --date 2026-12-10                       # official profiles' thresholds
    python -m pipeline.detect.events --date 2026-12-10 --daily-drop-pct -6 --relative-pct -4
    python -m pipeline.detect.events --date 2026-12-10 --root data/cache/preliminary_snapshots \
        --universe data/calibration/universe_draft.yaml --allow-unadjusted   # preliminary snapshots only

Rules (thresholds per profile in profiles/*.yaml, decision D6):
  - The event day is the last trading day in the snapshot (the latest bar known at as_of). A ticker or
    benchmark without a bar that day is not judged on an older move; it is listed in the notes.
  - daily % change <= daily_drop_pct  AND  (change - benchmark change) <= relative_to_benchmark_pct.
    A threshold set to null in a profile is not applied (both null is an error).
  - Split on the event day (or between the two bars): prev close / ratio (ratio = new shares per old share), so a
    split-only move is NOT an event. Adds "split" to adjustments when the adjusted move is still an event.
  - Ex-dividend on the event day: prev close - dividend; adds "ex_dividend" to adjustments.
    The benchmark (XOP, XLRE) gets the same adjustments, so its ex-dividend day doesn't distort relative_pct.
  - `prev_close` in the event is the ADJUSTED previous close, so close / prev_close - 1 = pct_change.
  - explain_cutoff = market close of the event date (16:00 ET). Sources published later may be
    reported, but must not be used to explain the move (checked in pipeline/verify).
  - A ticker without corporate actions in the snapshot is skipped (an unrecorded split would look like a crash),
    unless allow_unadjusted=True (preliminary snapshots only).
Same adjustment arithmetic as data/calibration/calibrate.py::daily_moves, which calibrates the thresholds.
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
VOLUME_LOOKBACK = 20                # volume_ratio = event-day volume / average of the previous 20 bars
VOLUME_MIN_BARS = 5                 # fewer previous bars than this -> volume_ratio is null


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
    """A bar is usable only if it was complete at as_of (the snapshot should already guarantee this)."""
    if as_of is None:
        return True
    return datetime.combine(Date.fromisoformat(d), BAR_KNOWN, ET) <= as_of


def load_profiles(path: str | Path | None = None) -> list[dict]:
    """Profiles as {profile_id, universe: {tickers, benchmarks}, thresholds}.

    Default: profiles/*.yaml. A draft universe file (data/calibration/universe_draft.yaml, `profiles:` block) gives
    tickers and benchmarks; its thresholds come from the official profile with the same id."""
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
                    "universe": {"tickers": block.get("tickers") or [], "benchmarks": block.get("benchmarks") or []},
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
        for t in uni.get("tickers") or []:
            t = str(t).upper()
            if t in rules:
                notes.append(f"{t}: in profiles {rules[t]['profile_id']} and {p.get('profile_id')}; "
                             f"using {rules[t]['profile_id']}")
                continue
            rules[t] = {"profile_id": p.get("profile_id"), "benchmark": benchmarks[0],
                        "daily_drop_pct": drop, "relative_pct": rel}
    return rules, notes


# ============================================================================== arithmetic
def adjusted_move(bars: dict[str, tuple[float, float]], actions, d: str, prev_d: str) -> dict:
    """Move from prev_d to d with the previous close adjusted for splits and dividends dated (prev_d, d]."""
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
    div = sum(a for ed, a in divs.items() if prev_d < ed <= d)
    if div:
        adj -= div
        adjustments.append("ex_dividend")
    if adj <= 0:
        raise ValueError(f"adjusted previous close {adj:g} is not positive (dividend {div:g}, split ratio {ratio:g})")
    return {"close": close, "raw_prev_close": prev_close, "prev_close": adj,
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


def is_event(pct: float, rel: float, drop: float | None, rel_threshold: float | None) -> bool:
    """Same rule as data/calibration/calibrate.py::is_event (a null threshold is not applied)."""
    if drop is not None and pct > drop:
        return False
    if rel_threshold is not None and rel > rel_threshold:
        return False
    return True


# ============================================================================== detection
def scan(snapshot: dict, daily_drop_pct: float | None = None, relative_pct: float | None = None, *,
         profiles: list[dict] | None = None, allow_unadjusted: bool = False) -> tuple[list[dict], list[str]]:
    """(events, notes). Notes say what could not be checked and why; they are not part of Contract 2."""
    rules, notes = ticker_rules(profiles if profiles is not None else load_profiles(), daily_drop_pct, relative_pct)
    as_of = _as_of(snapshot)
    prices = {str(k).upper(): v for k, v in (snapshot.get("prices") or {}).items()}
    actions_docs = {str(k).upper(): v for k, v in (snapshot.get("corporate_actions") or {}).items()}
    bars = {t: {d: v for d, v in _bars(doc).items() if _known(d, as_of)} for t, doc in prices.items()}
    benchmarks = {str(b).upper() for b in (snapshot.get("manifest") or {}).get("benchmarks") or []}
    benchmarks |= {r["benchmark"] for r in rules.values()}

    last_bars = [max(v) for v in bars.values() if v]
    if not last_bars:
        return [], notes + ["no price bars in the snapshot"]
    day = max(last_bars)                    # the last trading day known at as_of

    universe = {str(t).upper() for t in (snapshot.get("manifest") or {}).get("universe") or []}
    for t in sorted(universe - set(prices) - benchmarks):
        notes.append(f"{t}: in the snapshot universe but has no prices; not checked")

    events = []
    for t in sorted(set(prices) - benchmarks):
        rule = rules.get(t)
        if rule is None:
            notes.append(f"{t}: not in any profile, so no benchmark or threshold; not checked")
            continue
        b, tb, bb = rule["benchmark"], bars.get(t) or {}, bars.get(rule["benchmark"]) or {}
        if day not in tb:
            notes.append(f"{t}: no bar on {day}; not checked")
            continue
        if day not in bb:
            notes.append(f"{t}: benchmark {b} has no bar on {day}; not checked")
            continue
        prev_t = max((d for d in tb if d < day), default=None)
        prev_b = max((d for d in bb if d < day), default=None)
        if prev_t is None or prev_b is None:
            notes.append(f"{t}: no previous bar for {t if prev_t is None else b}; not checked")
            continue
        if prev_t != prev_b:
            notes.append(f"{t}: previous bar {prev_t} differs from {b}'s {prev_b} (gap in trading); "
                         f"move measured from {prev_t}")
        acts_t, acts_b = _actions(actions_docs.get(t)), _actions(actions_docs.get(b))
        missing = [x for x, a in ((t, acts_t), (b, acts_b)) if a is None]
        if missing and not allow_unadjusted:
            notes.append(f"{t}: corporate actions missing for {', '.join(missing)}; not checked "
                         f"(an unrecorded split or dividend would distort the move)")
            continue
        if missing:
            notes.append(f"{t}: corporate actions missing for {', '.join(missing)}; move NOT adjusted (preliminary)")
        try:
            mt = adjusted_move(tb, acts_t, day, prev_t)
            mb = adjusted_move(bb, acts_b, day, prev_b)
        except ValueError as e:
            notes.append(f"{t}: {e}; not checked")
            continue
        rel = mt["pct"] - mb["pct"]
        if not is_event(mt["pct"], rel, rule["daily_drop_pct"], rule["relative_pct"]):
            continue
        events.append({
            "event_id": f"drop:{t}:{day}", "ticker": t, "type": "price_decline", "date": day,
            "close": mt["close"], "prev_close": round(mt["prev_close"], 4),
            "pct_change": round(mt["pct"], 2), "benchmark": b, "benchmark_pct": round(mb["pct"], 2),
            "relative_pct": round(rel, 2), "volume_ratio": volume_ratio(tb, acts_t, day),
            "adjustments": mt["adjustments"],
            "explain_cutoff": datetime.combine(Date.fromisoformat(day), MARKET_CLOSE, ET).isoformat(),
        })
    events.sort(key=lambda e: (e["relative_pct"], e["ticker"]))
    return events, notes


def detect_events(snapshot: dict, daily_drop_pct: float | None = None, relative_pct: float | None = None, *,
                  profiles: list[dict] | None = None, allow_unadjusted: bool = False) -> list[dict]:
    """Return a list of Event dicts (pipeline/schemas.py) for the last trading day in the snapshot.

    Thresholds: the arguments if given (they override every profile), else each ticker's profile in profiles/*.yaml."""
    return scan(snapshot, daily_drop_pct, relative_pct, profiles=profiles, allow_unadjusted=allow_unadjusted)[0]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Detect sharp price declines in a snapshot (Contract 2).")
    ap.add_argument("--date", required=True, help="snapshot date, e.g. 2026-12-10")
    ap.add_argument("--root", help="folder holding <date>/ (default data/snapshots)")
    ap.add_argument("--universe", help="profiles YAML or draft universe (default profiles/*.yaml)")
    ap.add_argument("--daily-drop-pct", type=float, help="override every profile's daily_drop_pct")
    ap.add_argument("--relative-pct", type=float, help="override every profile's relative_to_benchmark_pct")
    ap.add_argument("--allow-unadjusted", action="store_true",
                    help="preliminary only: also check tickers without corporate actions")
    ap.add_argument("--out", help="write events JSON here (run_morning writes runs/<date>/events.json itself)")
    args = ap.parse_args(argv)

    from pipeline.fetch.snapshot import load_snapshot
    if args.root:
        config.SNAPSHOTS = Path(args.root)
    events, notes = scan(load_snapshot(args.date), args.daily_drop_pct, args.relative_pct,
                         profiles=load_profiles(args.universe) if args.universe else None,
                         allow_unadjusted=args.allow_unadjusted)
    text = json.dumps(events, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    for n in notes:
        print("note:", n, file=sys.stderr)
    print(f"{len(events)} event(s); {len(notes)} note(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
