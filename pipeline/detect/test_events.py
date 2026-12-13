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
    def test_ex_dividend_only_drop_is_not_an_event(self):
        """Raw -7.5 % but exactly the 1.50 dividend: adjusted move 0 %."""
        snap = snapshot({"FAKEA": price_doc(series(20, 18.5)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(DAY, 1.5)]), "ZZBM": actions()})
        self.assertEqual(ev.detect_events(snap, profiles=PROFILES), [])

    def test_ex_dividend_plus_drop_is_labeled(self):
        snap = snapshot({"FAKEA": price_doc(series(20, 17)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(DAY, 0.5)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual(e["adjustments"], ["ex_dividend"])
        self.assertEqual(e["prev_close"], 19.5)
        self.assertEqual(e["pct_change"], round((17 / 19.5 - 1) * 100, 2))
        self.assertAlmostEqual(e["close"] / e["prev_close"] - 1, e["pct_change"] / 100, places=4)

    def test_benchmark_ex_dividend_is_adjusted_too(self):
        """Benchmark raw -2 % is all dividend (adjusted 0 %): FAKEA -4.5 % is -4.5 % relative, not -2.5 %."""
        snap = snapshot({"FAKEA": price_doc(series(100, 94.5)), "ZZBM": price_doc(bench(100, 98))},
                        {"FAKEA": actions(), "ZZBM": actions(dividends=[(DAY, 2.0)])})
        e = ev.detect_events(snap, -4.0, -3.0, profiles=PROFILES)[0]
        self.assertEqual((e["benchmark_pct"], e["relative_pct"]), (0.0, -5.5))

    def test_split_and_dividend_same_day(self):
        snap = snapshot({"FAKEA": price_doc(series(100, 40)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(splits=[(DAY, 2.0)], dividends=[(DAY, 1.0)]), "ZZBM": actions()})
        e = ev.detect_events(snap, profiles=PROFILES)[0]
        self.assertEqual((e["prev_close"], e["adjustments"]), (49.0, ["split", "ex_dividend"]))

    def test_dividend_larger_than_price_is_reported_not_crashed(self):
        snap = snapshot({"FAKEA": price_doc(series(1.0, 0.5)), "ZZBM": price_doc(bench(100, 100))},
                        {"FAKEA": actions(dividends=[(DAY, 5.0)]), "ZZBM": actions()})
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


if __name__ == "__main__":
    unittest.main()
