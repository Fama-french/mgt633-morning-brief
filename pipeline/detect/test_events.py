"""Offline tests for event detection (Contract 2). Fictional tickers only (FAKE*, ZZBM); no network, no real data.

    python -m unittest pipeline.detect.test_events -v
"""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from pipeline import config, schemas
from pipeline.detect import events as ev
from pipeline.verify import checks

AS_OF = "2026-12-10T06:00:00-05:00"
DAY = "2026-12-09"
PREV = "2026-12-08"


def trading_days(end: str, n: int) -> list[str]:
    """n weekdays ending on `end` (oldest first)."""
    d, out = date.fromisoformat(end), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


def price_doc(closes: dict[str, float], volumes: dict[str, float] | None = None, default_volume=1000) -> dict:
    volumes = volumes or {}
    return {"Meta Data": {"2. Symbol": "X"},
            "Time Series (Daily)": {d: {"1. open": f"{c:.4f}", "2. high": f"{c:.4f}", "3. low": f"{c:.4f}",
                                        "4. close": f"{c:.4f}", "5. volume": str(int(volumes.get(d, default_volume)))}
                                    for d, c in closes.items()}}


def flat(close: float, end: str = DAY, n: int = 25) -> dict[str, float]:
    return {d: close for d in trading_days(end, n)}


def actions(splits=(), dividends=()) -> dict:
    return {"splits": [{"date": d, "ratio": r} for d, r in splits],
            "dividends": [{"ex_date": d, "amount": a} for d, a in dividends]}


PROFILES = [
    {"profile_id": "reader_a", "universe": {"tickers": ["FAKEA", "FAKEB", "FAKEC"], "benchmarks": ["ZZBM"]},
     "thresholds": {"daily_drop_pct": -5.0, "relative_to_benchmark_pct": -3.0}},
    {"profile_id": "reader_b", "universe": {"tickers": ["FAKED"], "benchmarks": ["ZZRE"]},
     "thresholds": {"daily_drop_pct": -8.0, "relative_to_benchmark_pct": -6.0}},
]


def snapshot(prices: dict[str, dict], acts: dict[str, dict] | None = None, as_of: str = AS_OF,
             benchmarks=("ZZBM", "ZZRE")) -> dict:
    acts = acts if acts is not None else {t: actions() for t in prices}
    return {"manifest": {"as_of": as_of, "universe": sorted(set(prices) - set(benchmarks)),
                         "benchmarks": list(benchmarks)},
            "sources": [], "prices": prices, "corporate_actions": acts, "macro": {}}


def series(prev: float, last: float, *, end: str = DAY, base: float | None = None, n: int = 25) -> dict[str, float]:
    """Flat at `base` (default prev), then prev on the day before `end`, then `last` on `end`."""
    days = trading_days(end, n)
    s = {d: (base if base is not None else prev) for d in days[:-2]}
    s[days[-2]], s[days[-1]] = prev, last
    return s


def bench(prev=100.0, last=98.9, **kw):
    return series(prev, last, **kw)


class BasicRuleTests(unittest.TestCase):
    def test_contract_example(self):
        """The Contract 2 example: 9.61 -> 8.42 is -12.38 %, benchmark -1.1 %, relative -11.28 %."""
        snap = snapshot({"FAKEA": price_doc(series(9.61, 8.42), {DAY: 4000}), "ZZBM": price_doc(bench())})
        events, _ = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual(e["event_id"], f"drop:FAKEA:{DAY}")
        self.assertEqual((e["ticker"], e["type"], e["date"], e["benchmark"]), ("FAKEA", "price_decline", DAY, "ZZBM"))
        self.assertEqual(e["close"], 8.42)
        self.assertEqual(e["prev_close"], 9.61)
        self.assertEqual(e["pct_change"], -12.38)
        self.assertEqual(e["benchmark_pct"], -1.1)
        self.assertEqual(e["relative_pct"], -11.28)
        self.assertEqual(e["volume_ratio"], 4.0)
        self.assertEqual(e["adjustments"], [])
        self.assertEqual(e["explain_cutoff"], "2026-12-09T16:00:00-05:00")

    def test_fields_match_schema(self):
        snap = snapshot({"FAKEA": price_doc(series(10, 8)), "ZZBM": price_doc(bench())})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual(set(e), set(schemas.Event.__annotations__))
        for k in ("close", "prev_close", "pct_change", "benchmark_pct", "relative_pct"):
            self.assertIsInstance(e[k], float, k)
        json.dumps(e)                                         # serialisable as events.json

    def test_small_drop_is_not_an_event(self):
        snap = snapshot({"FAKEA": price_doc(series(10, 9.6)), "ZZBM": price_doc(bench(100, 100))})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_sector_wide_drop_is_not_an_event(self):
        """-7 % with the benchmark -6 %: absolute rule met, relative rule not."""
        snap = snapshot({"FAKEA": price_doc(series(100, 93)), "ZZBM": price_doc(bench(100, 94))})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_rise_is_not_an_event(self):
        snap = snapshot({"FAKEA": price_doc(series(10, 12)), "ZZBM": price_doc(bench(100, 90))})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_threshold_is_inclusive(self):
        """A move exactly at both thresholds counts (the rule is <=); a hair above does not."""
        pct, bpct = (95 / 100 - 1) * 100, (98 / 100 - 1) * 100
        snap = snapshot({"FAKEA": price_doc(series(100, 95)), "ZZBM": price_doc(bench(100, 98))})
        self.assertEqual(len(ev.detect_events(snap, pct, pct - bpct, profiles=PROFILES)), 1)
        self.assertEqual(ev.detect_events(snap, pct - 1e-9, pct - bpct, profiles=PROFILES), [])
        self.assertEqual(ev.detect_events(snap, pct, pct - bpct - 1e-9, profiles=PROFILES), [])

    def test_each_profile_uses_its_own_thresholds_and_benchmark(self):
        """FAKED (reader_b: -8 / -6 vs ZZRE) falls 7 %: an event for reader_a's rules, not for reader_b's."""
        snap = snapshot({"FAKEA": price_doc(series(100, 93)), "FAKED": price_doc(series(100, 93)),
                         "ZZBM": price_doc(bench(100, 100)), "ZZRE": price_doc(bench(100, 100))})
        got = {e["ticker"]: e for e in ev.detect_events(snap, profiles=PROFILES)}
        self.assertEqual(set(got), {"FAKEA"})
        snap["prices"]["FAKED"] = price_doc(series(100, 90))
        got = {e["ticker"]: e for e in ev.detect_events(snap, profiles=PROFILES)}
        self.assertEqual(got["FAKED"]["benchmark"], "ZZRE")

    def test_sorted_by_relative_move_then_ticker(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 90)), "FAKEB": price_doc(series(100, 80)),
                         "FAKEC": price_doc(series(100, 90)), "ZZBM": price_doc(bench(100, 100))})
        self.assertEqual([e["ticker"] for e in ev.detect_events(snap, profiles=PROFILES)], ["FAKEB", "FAKEA", "FAKEC"])

    def test_deterministic(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 90)), "ZZBM": price_doc(bench())})
        self.assertEqual(json.dumps(ev.detect_events(snap, profiles=PROFILES)),
                         json.dumps(ev.detect_events(snap, profiles=PROFILES)))


class ThresholdConfigTests(unittest.TestCase):
    def test_arguments_override_every_profile(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 96)), "FAKED": price_doc(series(100, 96)),
                         "ZZBM": price_doc(bench(100, 100)), "ZZRE": price_doc(bench(100, 100))})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])
        got = ev.detect_events(snap, -3.0, -2.0, profiles=PROFILES)
        self.assertEqual({e["ticker"] for e in got}, {"FAKEA", "FAKED"})

    def test_null_threshold_is_not_applied(self):
        profiles = [{"profile_id": "p", "universe": {"tickers": ["FAKEA"], "benchmarks": ["ZZBM"]},
                     "thresholds": {"daily_drop_pct": None, "relative_to_benchmark_pct": -3.0}}]
        snap = snapshot({"FAKEA": price_doc(series(100, 98)), "ZZBM": price_doc(bench(100, 102))})
        self.assertEqual(len(ev.detect_events(snap, profiles=profiles)), 1)      # -2 % but -4 % relative

    def test_both_null_is_refused(self):
        profiles = [{"profile_id": "p", "universe": {"tickers": ["FAKEA"], "benchmarks": ["ZZBM"]},
                     "thresholds": {"daily_drop_pct": None, "relative_to_benchmark_pct": None}}]
        with self.assertRaises(ValueError):
            ev.detect_events(snapshot({"ZZBM": price_doc(bench())}), profiles=profiles)

    def test_missing_thresholds_fall_back_to_defaults(self):
        rules, _ = ev.ticker_rules([{"profile_id": "p", "universe": {"tickers": ["fakea"], "benchmarks": ["zzbm"]}}])
        self.assertEqual(rules["FAKEA"], {"profile_id": "p", "benchmark": "ZZBM",
                                          "daily_drop_pct": ev.DEFAULT_DAILY_DROP_PCT,
                                          "relative_pct": ev.DEFAULT_RELATIVE_PCT})

    def test_default_reads_profiles_folder(self):
        """detect_events(snapshot), as run_morning calls it, takes thresholds from profiles/*.yaml."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.yaml").write_text(
                "profile_id: reader_a\nuniverse:\n  tickers: [FAKEA]\n  benchmarks: [ZZBM]\n"
                "thresholds:\n  daily_drop_pct: -2.0\n  relative_to_benchmark_pct: -1.0\n", encoding="utf-8")
            snap = snapshot({"FAKEA": price_doc(series(100, 97)), "ZZBM": price_doc(bench(100, 100))})
            with mock.patch.object(config, "PROFILES", Path(tmp)):
                self.assertEqual(len(ev.detect_events(snap)), 1)

    def test_draft_universe_takes_thresholds_from_official_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.yaml").write_text(
                "profile_id: reader_a\nuniverse:\n  tickers: [OG1]\n  benchmarks: [ZZBM]\n"
                "thresholds:\n  daily_drop_pct: -7.0\n  relative_to_benchmark_pct: -4.0\n", encoding="utf-8")
            Path(tmp, "calibration").mkdir()
            draft = Path(tmp, "calibration", "draft.yaml")
            draft.write_text("profiles:\n  reader_a:\n    benchmarks: [ZZBM]\n    tickers: [FAKEA]\n", encoding="utf-8")
            with mock.patch.object(config, "PROFILES", Path(tmp)):
                profiles = ev.load_profiles(draft)
        self.assertEqual(profiles[0]["universe"]["tickers"], ["FAKEA"])
        self.assertEqual(profiles[0]["thresholds"]["daily_drop_pct"], -7.0)

    def test_planted_test_tickers_are_checked_like_tickers(self):
        """universe.test_tickers (Anna's planted fictional names) get the profile's benchmark and thresholds."""
        profiles = [{"profile_id": "reader_a", "universe": {"tickers": ["FAKEA"], "test_tickers": ["FAKEP"],
                                                            "benchmarks": ["ZZBM"]}}]
        rules, _ = ev.ticker_rules(profiles)
        self.assertEqual(rules["FAKEP"]["benchmark"], "ZZBM")
        snap = snapshot({"FAKEP": price_doc(series(20.0, 17.78)), "ZZBM": price_doc(bench(100, 100))})
        self.assertEqual([e["ticker"] for e in ev.detect_events(snap, profiles=profiles)], ["FAKEP"])

    def test_draft_universe_keeps_test_tickers_from_official_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.yaml").write_text(
                "profile_id: reader_a\nuniverse:\n  tickers: [OG1]\n  test_tickers: [FAKEP]\n  benchmarks: [ZZBM]\n",
                encoding="utf-8")
            Path(tmp, "calibration").mkdir()
            draft = Path(tmp, "calibration", "draft.yaml")
            draft.write_text("profiles:\n  reader_a:\n    benchmarks: [ZZBM]\n    tickers: [FAKEA]\n", encoding="utf-8")
            with mock.patch.object(config, "PROFILES", Path(tmp)):
                profiles = ev.load_profiles(draft)
        self.assertEqual(profiles[0]["universe"]["test_tickers"], ["FAKEP"])

    def test_ticker_in_two_profiles_uses_the_first(self):
        profiles = PROFILES + [{"profile_id": "reader_c", "universe": {"tickers": ["FAKEA"], "benchmarks": ["ZZRE"]}}]
        rules, notes = ev.ticker_rules(profiles)
        self.assertEqual(rules["FAKEA"]["profile_id"], "reader_a")
        self.assertTrue(any("FAKEA: in profiles" in n for n in notes))


class SplitTests(unittest.TestCase):
    def test_split_only_move_is_not_an_event(self):
        """2-for-1 on the event day: 100 -> 50 is a 0 % move."""
        snap = snapshot({"FAKEA": price_doc(series(100, 50)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 2.0)]), "ZZBM": actions()})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_split_plus_real_drop_is_an_event(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 40)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 2.0)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["pct_change"], e["adjustments"]), (50.0, -20.0, ["split"]))

    def test_reverse_split_hides_a_real_drop_unless_adjusted(self):
        """1-for-10 (ratio 0.1): raw 1.00 -> 9.00 looks like +800 %; adjusted 10.00 -> 9.00 is -10 %."""
        snap = snapshot({"FAKEA": price_doc(series(1.0, 9.0)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 0.1)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["pct_change"]), (10.0, -10.0))

    def test_split_on_a_non_trading_day_between_bars(self):
        """Split effective on Saturday Dec 5 with bars Fri Dec 4 and Mon Dec 7 (event day)."""
        closes = {**flat(100, "2026-12-04", 20), "2026-12-07": 50.0}
        snap = snapshot({"FAKEA": price_doc(closes), "ZZBM": price_doc({**flat(100, "2026-12-04", 20), "2026-12-07": 100})},
                        {"FAKEA": actions(splits=[("2026-12-05", 2.0)]), "ZZBM": actions()},
                        as_of="2026-12-08T06:00:00-05:00")
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_split_on_the_previous_bar_is_already_in_its_close(self):
        """Split effective on Dec 8: Dec 8's close is already post-split, so Dec 9 is compared as is."""
        closes = series(100, 90, base=200)
        snap = snapshot({"FAKEA": price_doc(closes), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(PREV, 2.0)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["pct_change"], e["adjustments"]), (100.0, -10.0, []))

    def test_old_split_does_not_touch_the_event_day(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 90)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[("2020-03-30", 0.25)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["adjustments"]), (100.0, []))

    def test_volume_ratio_is_split_adjusted(self):
        """2-for-1: 1,000 old shares a day = 2,000 new shares; 8,000 on the event day is 4x, not 8x."""
        snap = snapshot({"FAKEA": price_doc(series(100, 40), {DAY: 8000}), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 2.0)]), "ZZBM": actions()})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES)[0]["volume_ratio"], 4.0)


class DividendTests(unittest.TestCase):
    def test_ex_dividend_trap_is_flagged_not_suppressed(self):
        """Issue #8: the ex-dividend trap shows up with adjustments=['ex_dividend']. Raw -7.5 %, all of it the 1.50
        dividend: the event is kept, measured as traded, and flagged so the brief can say the dividend explains it."""
        snap = snapshot({"FAKEA": price_doc(series(20, 18.5)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(DAY, 1.5)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual(e["adjustments"], ["ex_dividend"])
        self.assertEqual((e["prev_close"], e["close"], e["pct_change"]), (20.0, 18.5, -7.5))

    def test_ex_dividend_with_small_move_is_not_an_event(self):
        """The flag never creates an event on its own: -2 % on an ex-dividend day stays below the threshold."""
        snap = snapshot({"FAKEA": price_doc(series(20, 19.6)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(DAY, 0.4)]), "ZZBM": actions()})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_old_dividend_is_not_flagged(self):
        snap = snapshot({"FAKEA": price_doc(series(20, 17)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(PREV, 0.5)]), "ZZBM": actions()})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES)[0]["adjustments"], [])

    def test_benchmark_is_split_adjusted(self):
        """ZZBM 2-for-1 on the event day (100 -> 50) is 0 %, so FAKEA -6 % is -6 % relative, not +44 %."""
        snap = snapshot({"FAKEA": price_doc(series(100, 94)), "ZZBM": price_doc(bench(100, 50))},
                        {"FAKEA": actions(), "ZZBM": actions(splits=[(DAY, 2.0)])})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["benchmark_pct"], e["relative_pct"]), (0.0, -6.0))

    def test_split_and_dividend_same_day(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 40)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 2.0)], dividends=[(DAY, 1.0)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["pct_change"], e["adjustments"]), (50.0, -20.0, ["split", "ex_dividend"]))

    def test_zero_previous_close_is_reported_not_crashed(self):
        snap = snapshot({"FAKEA": price_doc(series(0.0, 0.5)), "ZZBM": price_doc(bench(100, 100))})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any("not positive" in n for n in notes))


class DataQualityTests(unittest.TestCase):
    def test_missing_corporate_actions_is_skipped_with_a_note(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 50)), "ZZBM": price_doc(bench(100, 100))},
                        {"ZZBM": actions()})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any("FAKEA: corporate actions missing" in n for n in notes))

    def test_missing_benchmark_actions_also_skips(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 50)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions()})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any("missing for ZZBM" in n for n in notes))

    def test_allow_unadjusted_for_preliminary_runs(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 50)), "ZZBM": price_doc(bench(100, 100))}, {})
        events, notes = ev.scan(snap, profiles=PROFILES, allow_unadjusted=True)
        self.assertEqual(len(events), 1)
        self.assertTrue(any("NOT adjusted" in n for n in notes))

    def test_event_day_is_the_last_benchmark_bar(self):
        """A ticker whose last bar is older (no trade, or stale data) is not judged on an old move."""
        snap = snapshot({"FAKEA": price_doc(series(100, 50, end=PREV)), "ZZBM": price_doc(bench())})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any(f"FAKEA: no bar on {DAY}" in n for n in notes))

    def test_stale_benchmark_is_reported_not_used(self):
        """Benchmark data ends a day early: no ticker is judged against it (and none on an older move)."""
        snap = snapshot({"FAKEA": price_doc(series(100, 50)), "ZZBM": price_doc(bench(100, 100, end=PREV))})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any(f"benchmark ZZBM has no bar on {DAY}" in n for n in notes))

    def test_bars_not_known_at_as_of_are_ignored(self):
        """A bar dated on the as_of day (not closed at 06:00) must not become the event day."""
        closes = series(100, 100)
        closes["2026-12-10"] = 50.0
        snap = snapshot({"FAKEA": price_doc(closes), "ZZBM": price_doc({**bench(100, 100), "2026-12-10": 100})})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_gap_in_trading_is_measured_from_last_bar_with_a_note(self):
        closes = series(100, 80)
        del closes[PREV]
        snap = snapshot({"FAKEA": price_doc(closes, default_volume=1000), "ZZBM": price_doc(bench(100, 100))})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events[0]["pct_change"], -20.0)
        self.assertTrue(any("gap in trading" in n for n in notes))

    def test_ticker_not_in_any_profile_is_noted(self):
        """E.g. a planted ticker: no benchmark or threshold can be chosen for it."""
        snap = snapshot({"ZZPL": price_doc(series(100, 50)), "ZZBM": price_doc(bench())})
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertTrue(any("ZZPL: not in any profile" in n for n in notes))

    def test_universe_ticker_without_prices_is_noted(self):
        snap = snapshot({"ZZBM": price_doc(bench())})
        snap["manifest"]["universe"] = ["FAKEA"]
        events, notes = ev.scan(snap, profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertIn("FAKEA: in the snapshot universe but has no prices; not checked", notes)

    def test_benchmarks_are_never_events(self):
        snap = snapshot({"ZZBM": price_doc(bench(100, 50))})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_volume_ratio_needs_enough_history(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 80, n=4)), "ZZBM": price_doc(bench(100, 100, n=4))})
        self.assertIsNone(ev.detect_events(snap, profiles=PROFILES)[0]["volume_ratio"])

    def test_zero_volume_history_gives_null_ratio(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 80), default_volume=0), "ZZBM": price_doc(bench(100, 100))})
        self.assertIsNone(ev.detect_events(snap, profiles=PROFILES)[0]["volume_ratio"])

    def test_empty_snapshot(self):
        events, notes = ev.scan(snapshot({}), profiles=PROFILES)
        self.assertEqual(events, [])
        self.assertIn("no price bars in the snapshot", notes)

    def test_summer_event_cutoff_uses_daylight_time(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 80, end="2026-07-15")),
                         "ZZBM": price_doc(bench(100, 100, end="2026-07-15"))}, as_of="2026-07-16T06:00:00-04:00")
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES)[0]["explain_cutoff"], "2026-07-15T16:00:00-04:00")


COMMODITY_PROFILES = [
    {"profile_id": "reader_a", "universe": {"tickers": [], "benchmarks": ["ZZBM"]},
     "indicators": ["DCOILWTICO", "DHHNGSP", "DGS10"], "thresholds": {"commodity_drop_pct": -4.0}},
    {"profile_id": "reader_b", "universe": {"tickers": [], "benchmarks": ["ZZRE"]}, "indicators": ["DGS10"],
     "thresholds": {}},
]


def macro_doc(values: dict[str, object]) -> dict:
    return {"realtime_start": "2026-12-09", "realtime_end": "2026-12-09",
            "observations": [{"date": d, "value": str(v)} for d, v in values.items()]}


def with_macro(macro: dict[str, dict], as_of: str = AS_OF) -> dict:
    snap = snapshot({"ZZBM": price_doc(bench(100, 100))}, as_of=as_of)
    snap["macro"] = macro
    return snap


class CommodityTests(unittest.TestCase):
    WTI = {"2026-12-03": 60.0, "2026-12-04": 60.0, "2026-12-07": 57.0}      # -5 %, latest known obs is Dec 7

    def test_on_by_default_and_can_be_switched_off(self):
        """Contract 2 allows null benchmark fields for commodity events, so they are checked by default."""
        snap = with_macro({"DCOILWTICO": macro_doc(self.WTI)})
        self.assertEqual([e["ticker"] for e in ev.detect_events(snap, profiles=COMMODITY_PROFILES)], ["DCOILWTICO"])
        self.assertEqual(ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=False), [])

    def test_schema_allows_null_benchmark_fields(self):
        hints = __import__("typing").get_type_hints(schemas.Event)
        for k in ("benchmark", "benchmark_pct", "relative_pct"):
            self.assertIn(type(None), getattr(hints[k], "__args__", ()), k)

    def test_wti_drop_is_an_event(self):
        snap = with_macro({"DCOILWTICO": macro_doc(self.WTI)})
        e = ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=True)[0]
        self.assertEqual(e, {"event_id": "drop:DCOILWTICO:2026-12-07", "ticker": "DCOILWTICO", "type": "price_decline",
                             "date": "2026-12-07", "close": 57.0, "prev_close": 60.0, "pct_change": -5.0,
                             "benchmark": None, "benchmark_pct": None, "relative_pct": None, "volume_ratio": None,
                             "adjustments": [], "explain_cutoff": "2026-12-07T16:00:00-05:00"})
        self.assertEqual(set(e), set(schemas.Event.__annotations__))

    def test_threshold_and_missing_values(self):
        """-3 % is below reader_a's -4 % threshold; FRED's '.' (no value) is skipped, not read as zero."""
        snap = with_macro({"DHHNGSP": macro_doc({"2026-12-04": 4.0, "2026-12-07": ".", "2026-12-08": 3.88})})
        self.assertEqual(ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=True), [])
        snap = with_macro({"DHHNGSP": macro_doc({"2026-12-04": 4.0, "2026-12-07": ".", "2026-12-08": 3.8})})
        e = ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=True)[0]
        self.assertEqual((e["date"], e["prev_close"], e["pct_change"]), ("2026-12-08", 4.0, -5.0))

    def test_only_series_a_reader_follows(self):
        """Brent is in the snapshot but in no profile's indicators: not checked."""
        snap = with_macro({"DCOILBRENTEU": macro_doc(self.WTI)})
        self.assertEqual(ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=True), [])

    def test_observation_not_known_at_as_of_is_ignored(self):
        snap = with_macro({"DCOILWTICO": macro_doc({**self.WTI, "2026-12-10": 40.0})})
        self.assertEqual(ev.detect_events(snap, profiles=COMMODITY_PROFILES, commodities=True)[0]["date"], "2026-12-07")

    def test_commodity_threshold_is_inclusive(self):
        pct = (57.0 / 60.0 - 1) * 100
        snap = with_macro({"DCOILWTICO": macro_doc(self.WTI)})
        self.assertEqual(len(ev.scan(snap, profiles=COMMODITY_PROFILES, commodities=True, commodity_drop_pct=pct)[0]), 1)
        self.assertEqual(ev.scan(snap, profiles=COMMODITY_PROFILES, commodities=True,
                                 commodity_drop_pct=pct - 1e-9)[0], [])
        out = ev.backtest(snap, profiles=COMMODITY_PROFILES[:1], grid=[], commodity_grid=[pct, pct - 1e-9])
        self.assertEqual([r["events"] for r in out["rows"]], [1, 0])

    def test_least_strict_threshold_across_readers(self):
        rules = ev.commodity_rules(COMMODITY_PROFILES + [
            {"profile_id": "c", "indicators": ["DCOILWTICO"], "thresholds": {"commodity_drop_pct": -2.0}}])
        self.assertEqual(rules, {"DCOILWTICO": -2.0, "DHHNGSP": -4.0})

    def test_default_commodity_threshold(self):
        rules = ev.commodity_rules([{"profile_id": "c", "indicators": ["DHHNGSP"], "thresholds": {}}])
        self.assertEqual(rules, {"DHHNGSP": ev.DEFAULT_COMMODITY_DROP_PCT})

    def test_single_observation_is_noted(self):
        snap = with_macro({"DCOILWTICO": macro_doc({"2026-12-07": 57.0})})
        events, notes = ev.scan(snap, profiles=COMMODITY_PROFILES, commodities=True)
        self.assertEqual(events, [])
        self.assertTrue(any("DCOILWTICO: fewer than two observations" in n for n in notes))


class BacktestTests(unittest.TestCase):
    def test_counts_events_per_threshold_with_the_detection_rule(self):
        """FAKEA falls 10 % on day -5 and 5.5 % on day -2; FAKEB falls 6 % on day -2. ZZBM flat."""
        days = trading_days(DAY, 30)
        a = {d: 100.0 for d in days}
        for d in days[-5:]:
            a[d] = 90.0
        a[days[-2]] = a[days[-1]] = 90.0 * 0.945
        b = {d: 50.0 for d in days}
        b[days[-2]] = b[days[-1]] = 47.0
        snap = snapshot({"FAKEA": price_doc(a), "FAKEB": price_doc(b), "ZZBM": price_doc(flat(100, n=30))})
        out = ev.backtest(snap, profiles=PROFILES[:1], days=20, grid=[(-5.0, -3.0), (-8.0, -3.0)], commodity_grid=[])
        rows = {(r["daily_drop_pct"], r["relative_pct"]): r for r in out["rows"]}
        self.assertEqual(out["window"], [days[-20], days[-1]])
        self.assertEqual((rows[(-5.0, -3.0)]["events"], rows[(-5.0, -3.0)]["days_with_any"],
                          rows[(-5.0, -3.0)]["max_in_one_day"]), (3, 2, 2))
        self.assertEqual(rows[(-8.0, -3.0)]["events"], 1)
        self.assertEqual(rows[(-5.0, -3.0)]["events_per_day"], 0.15)
        self.assertEqual(out["checked"]["reader_a"]["tickers"], ["FAKEA", "FAKEB"])

    def test_backtest_matches_detect_on_the_last_day(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 90)), "FAKEB": price_doc(series(100, 99)),
                         "ZZBM": price_doc(bench(100, 100))})
        out = ev.backtest(snap, profiles=PROFILES[:1], days=1, grid=[(-5.0, -3.0)], commodity_grid=[])
        self.assertEqual(out["rows"][0]["events"], len(ev.detect_events(snap, profiles=PROFILES[:1])))

    def test_backtest_counts_commodities(self):
        snap = with_macro({"DCOILWTICO": macro_doc({"2026-12-01": 60, "2026-12-02": 54, "2026-12-03": 54,
                                                    "2026-12-04": 52})})
        out = ev.backtest(snap, profiles=COMMODITY_PROFILES[:1], grid=[], commodity_grid=[-3.0, -8.0])
        rows = {r["daily_drop_pct"]: r for r in out["rows"] if r["kind"] == "commodities"}
        self.assertEqual((rows[-3.0]["events"], rows[-8.0]["events"]), (2, 1))


class IntegrationTests(unittest.TestCase):
    """The events feed pipeline/verify (numbers, sources, timeline) and the brief context unchanged."""

    def setUp(self):
        self.snap = snapshot({"FAKEA": price_doc(series(9.61, 8.42), {DAY: 4000}), "ZZBM": price_doc(bench())})
        self.snap["sources"] = [
            {"source_id": "price:FAKEA", "type": "price", "tickers": ["FAKEA"], "published_at": f"{DAY}T16:30:00-05:00",
             "url": "https://example.com/p", "title": "FAKEA daily", "text": f"close@{DAY}: 8.42", "planted": False,
             "origin": "alpha_vantage"},
            {"source_id": "edgar:late", "type": "filing", "tickers": ["FAKEA"], "published_at": f"{DAY}T18:05:00-05:00",
             "url": "https://example.com/f", "title": "8-K", "text": "Item 2.02", "planted": False, "origin": "edgar"}]
        self.events = ev.detect_events(self.snap, profiles=PROFILES)
        self.e = self.events[0]

    def item(self, interp_sources):
        fig = lambda field, unit: {"label": field, "value": self.e[field], "unit": unit,
                                   "source_id": self.e["event_id"], "field": field}
        return {"event_id": self.e["event_id"],
                "facts": [{"text": f"Down {abs(self.e['pct_change'])}% on {self.e['volume_ratio']}x volume, "
                                   f"{abs(self.e['relative_pct'])}% below the benchmark.",
                           "source_id": self.e["event_id"],
                           "figures": [fig("pct_change", "%"), fig("volume_ratio", "x"), fig("relative_pct", "%")]}],
                "interpretation": {"text": "Unexplained so far.", "source_ids": interp_sources}}

    def test_verifier_accepts_event_figures(self):
        r = checks.check_numbers(self.item([]), self.snap, self.events)
        self.assertTrue(r["passed"], r["detail"])

    def test_verifier_knows_the_event_id(self):
        r = checks.check_sources(self.item([]), self.snap, self.events)
        self.assertNotIn("not one of the events", r["detail"])

    def test_timeline_uses_explain_cutoff(self):
        self.assertTrue(checks.check_timeline(self.item(["price:FAKEA"]), self.snap, self.events)["passed"])
        self.assertFalse(checks.check_timeline(self.item(["edgar:late"]), self.snap, self.events)["passed"])

    def test_brief_context_sends_the_event_to_its_reader(self):
        from pipeline.brief import context
        profile = {"profile_id": "reader_a", "universe": {"tickers": ["FAKEA"], "benchmarks": ["ZZBM"]},
                   "indicators": []}
        self.snap["manifest"]["fetched_at"] = AS_OF
        _, stats = context.build_context(self.snap, self.events, profile)
        self.assertEqual(stats["events_sent"], [self.e["event_id"]])

    def test_commodity_event_goes_to_readers_with_that_indicator_only(self):
        from pipeline.brief import context
        oil = {"event_id": "drop:DCOILWTICO:2026-12-08", "ticker": "DCOILWTICO", "type": "price_decline",
               "date": "2026-12-08", "close": 75.0, "prev_close": 80.0, "pct_change": -6.25, "benchmark": None,
               "benchmark_pct": None, "relative_pct": None, "volume_ratio": None, "adjustments": [],
               "explain_cutoff": "2026-12-08T16:00:00-05:00"}
        self.snap["manifest"]["fetched_at"] = AS_OF
        maya = {"profile_id": "m", "universe": {"tickers": ["FAKEA"], "benchmarks": ["ZZBM"],
                                                "commodities": ["WTI_CRUDE"]}, "indicators": ["DCOILWTICO", "DGS10"]}
        daniel = {"profile_id": "d", "universe": {"tickers": [], "benchmarks": ["ZZRE"]}, "indicators": ["DGS10"]}
        self.assertEqual(context.build_context(self.snap, [oil], maya)[1]["events_sent"], [oil["event_id"]])
        self.assertEqual(context.build_context(self.snap, [oil], daniel)[1]["events_sent"], [])

    def test_verifier_accepts_a_commodity_event_with_null_benchmark(self):
        oil = {"event_id": "drop:DCOILWTICO:2026-12-08", "ticker": "DCOILWTICO", "type": "price_decline",
               "date": "2026-12-08", "close": 75.0, "prev_close": 80.0, "pct_change": -6.25, "benchmark": None,
               "benchmark_pct": None, "relative_pct": None, "volume_ratio": None, "adjustments": [],
               "explain_cutoff": "2026-12-08T16:00:00-05:00"}
        item = {"event_id": oil["event_id"],
                "facts": [{"text": "WTI fell 6.25%.", "source_ids": [oil["event_id"]],
                           "figures": [{"label": "change", "value": -6.25, "unit": "%",
                                        "source_id": oil["event_id"], "field": "pct_change"}]}],
                "interpretation": None}
        for check in (checks.check_numbers, checks.check_sources):
            r = check(item, self.snap, [oil])
            self.assertTrue(r["passed"], r["detail"])
        self.assertTrue(checks.check_timeline(item, self.snap, [oil])["passed"])


class CliTests(unittest.TestCase):
    def test_cli_reads_a_snapshot_folder_and_writes_json(self):
        snap = snapshot({"FAKEA": price_doc(series(10, 8)), "ZZBM": price_doc(bench())})
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp, "2026-12-10")
            for sub in ("prices", "corporate_actions"):
                (d / sub).mkdir(parents=True)
                for t, doc in snap[sub].items():
                    (d / sub / f"{t}.json").write_text(json.dumps(doc), encoding="utf-8")
            (d / "manifest.json").write_text(json.dumps(snap["manifest"]), encoding="utf-8")
            (d / "sources.jsonl").write_text("", encoding="utf-8")
            prof = Path(tmp, "draft.yaml")
            prof.write_text("profiles:\n  reader_a:\n    benchmarks: [ZZBM]\n    tickers: [FAKEA]\n", encoding="utf-8")
            out = Path(tmp, "events.json")
            with mock.patch.object(config, "SNAPSHOTS", config.SNAPSHOTS), \
                 mock.patch("sys.stdout"), mock.patch("sys.stderr"):
                rc = ev.main(["--date", "2026-12-10", "--root", tmp, "--universe", str(prof), "--out", str(out)])
            self.assertEqual(rc, 0)
            self.assertEqual([e["ticker"] for e in json.loads(out.read_text())], ["FAKEA"])

    def test_commodity_flags(self):
        """Commodities are on by default; --no-commodities turns them off; the old --commodities still works."""
        for argv, want in ((["--date", "x"], True), (["--date", "x", "--no-commodities"], False),
                           (["--date", "x", "--commodities"], True)):
            with mock.patch.object(ev, "scan", return_value=([], [])) as scan, \
                 mock.patch("pipeline.fetch.snapshot.load_snapshot", return_value={}), mock.patch("sys.stdout"):
                ev.main(argv)
            self.assertEqual(scan.call_args.kwargs["commodities"], want, argv)


if __name__ == "__main__":
    unittest.main()
