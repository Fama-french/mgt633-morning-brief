"""Offline tests for the Issue #1 calibration tools. Made-up numbers and fictional tickers only
(FAKEA, FAKEB, FAKEBM); never cite these as results. No network: requests.get is replaced.

    python -m unittest data.calibration.test_calibration -v
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

from data.calibration import calibrate, common
from pipeline import config


def _daily(closes: dict[str, float]) -> dict:
    return {"Time Series (Daily)": {d: {"1. open": "0", "2. high": "0", "3. low": "0", "4. close": str(c),
                                        "5. volume": "1000"} for d, c in closes.items()}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(common, "CACHE", root / "cache"),
                        mock.patch.object(common, "RESULTS", root / "results"),
                        mock.patch.object(common, "AV_SPACING_S", 0.0)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def put(self, function, symbol, response):
        p = common.av_cache_path(function, symbol)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"_fetched_at": "test", "response": response}))


class MoveTests(Base):
    def test_split_and_dividend_adjustments(self):
        self.put("TIME_SERIES_DAILY", "FAKEA", _daily({"2026-12-01": 100, "2026-12-02": 50, "2026-12-03": 48,
                                                       "2026-12-04": 45, "2026-12-10": 1}))
        self.put("SPLITS", "FAKEA", {"symbol": "FAKEA", "data": [{"effective_date": "2026-12-02", "split_factor": "2.0"}]})
        self.put("DIVIDENDS", "FAKEA", {"symbol": "FAKEA", "data": [{"ex_dividend_date": "2026-12-03", "amount": "2.0"}]})
        m, notes = calibrate.daily_moves("FAKEA")
        self.assertEqual(notes, [])
        self.assertAlmostEqual(m["2026-12-02"]["pct"], 0.0)          # 2-for-1 split: not a drop
        self.assertAlmostEqual(m["2026-12-02"]["raw_pct"], -50.0)
        self.assertAlmostEqual(m["2026-12-03"]["pct"], -4.0)         # 50 -> 48 on the ex-date: measured as traded,
        self.assertEqual(m["2026-12-03"]["adjustments"], ["ex_dividend:2"])  # flagged, not subtracted (Issue #8 rule)
        self.assertAlmostEqual(m["2026-12-04"]["pct"], -6.25)
        self.assertNotIn("2026-12-10", m)                            # evaluation morning excluded

    def test_missing_adjustment_data_is_reported_not_hidden(self):
        self.put("TIME_SERIES_DAILY", "FAKEB", _daily({"2026-12-01": 10, "2026-12-02": 9}))
        _, notes = calibrate.daily_moves("FAKEB")
        self.assertEqual(len(notes), 2)

    def test_unexpected_format_fails_loudly(self):
        self.put("TIME_SERIES_DAILY", "FAKEB", _daily({"2026-12-01": 10, "2026-12-02": 9}))
        self.put("DIVIDENDS", "FAKEB", {"data": [{"date": "2026-12-02", "value": "1"}]})
        with self.assertRaises(calibrate.DataFormatError):
            calibrate.daily_moves("FAKEB")


class GridTests(Base):
    def test_absolute_and_relative_counts(self):
        days = {"2026-12-01": 100, "2026-12-02": 100, "2026-12-03": 100, "2026-12-04": 100}
        self.put("TIME_SERIES_DAILY", "FAKEBM", _daily({"2026-12-01": 100, "2026-12-02": 94, "2026-12-03": 94, "2026-12-04": 94}))
        a = dict(days, **{"2026-12-02": 93, "2026-12-03": 93, "2026-12-04": 88})   # -7% (bench -6%), 0%, -5.4%
        self.put("TIME_SERIES_DAILY", "FAKEA", _daily(a))
        for s in ("FAKEBM", "FAKEA"):
            self.put("SPLITS", s, {"data": []})
            self.put("DIVIDENDS", s, {"data": []})
        rows, cands, notes, d = calibrate.calibrate_equities("p", {"benchmarks": ["FAKEBM"], "tickers": ["FAKEA"]})
        grid = {(r["abs_pct"], r["rel_pct"]): r for r in rows}
        self.assertEqual(grid[(-5.0, "")]["events"], 2)               # -7% and -5.4%
        self.assertEqual(grid[(-5.0, -3.0)]["events"], 1)             # only -5.4% is also >3 pts below benchmark
        self.assertEqual(grid[("", -3.0)]["events"], 1)
        self.assertEqual(grid[(-5.0, "")]["trading_days"], 3)
        self.assertEqual(grid[(-5.0, "")]["max_in_one_day"], 1)


class LagTests(Base):
    def test_same_day_release_is_not_counted_as_available_that_morning(self):
        obs = [{"date": "2026-07-10", "realtime_start": "2026-07-13", "value": "70"},
               {"date": "2026-07-13", "realtime_start": "2026-07-13", "value": "71"},
               {"date": "2026-12-08", "realtime_start": "2026-12-09", "value": "60"},
               {"date": "2026-12-09", "realtime_start": "2026-12-10", "value": "59"}]
        p = common.CACHE / "fred" / f"FAKEOIL__vintages_{calibrate.VINTAGE_START}_2026-12-11.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"response": {"observations": obs}}))
        lag = calibrate.publication_lag("FAKEOIL")
        self.assertEqual(lag["dec_10_06et_latest_observation_known"], "2026-12-08")   # Dec 9 value released ON Dec 10
        self.assertEqual(lag["share_known_before_next_morning"], 0.25)


class FetchSafetyTests(Base):
    def _resp(self, payload, status=200):
        r = mock.Mock(status_code=status)
        r.json.return_value = payload
        return r

    def test_rate_limit_message_is_not_cached_and_key_never_leaks(self):
        secret = "SECRETKEY123"
        msg = {"Information": f"premium endpoint; your key {secret}"}
        with mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", secret), \
             mock.patch.object(requests, "get", return_value=self._resp(msg)):
            status, data = common.av_get("NEWS_SENTIMENT", "", extra_params={"tickers": "FAKEA"}, cache_extra="t")
        self.assertEqual(status, "av_message")
        self.assertNotIn(secret, data["message"])
        self.assertFalse(common.av_cache_path("NEWS_SENTIMENT", "NEWS_SENTIMENT", "t").exists())

    def test_data_is_cached_without_key_and_not_refetched(self):
        secret = "SECRETKEY123"
        with mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", secret), \
             mock.patch.object(requests, "get", return_value=self._resp(_daily({"2026-12-01": 1}))) as g:
            self.assertEqual(common.av_get("TIME_SERIES_DAILY", "FAKEA")[0], "fetched")
            self.assertEqual(common.av_get("TIME_SERIES_DAILY", "FAKEA")[0], "cached")
            self.assertEqual(g.call_count, 1)
        self.assertNotIn(secret, common.av_cache_path("TIME_SERIES_DAILY", "FAKEA").read_text())

    def test_daily_budget_is_enforced(self):
        with mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", "k"), \
             mock.patch.object(requests, "get", return_value=self._resp(_daily({"2026-12-01": 1}))) as g:
            self.assertEqual(common.av_get("TIME_SERIES_DAILY", "FAKEA", budget=1)[0], "fetched")
            self.assertEqual(common.av_get("TIME_SERIES_DAILY", "FAKEB", budget=1)[0], "over_budget")
            self.assertEqual(g.call_count, 1)

    def test_network_error_message_has_no_url(self):
        err = requests.ConnectionError("failed: https://www.alphavantage.co/query?apikey=SECRETKEY123")
        with mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", "SECRETKEY123"), \
             mock.patch.object(requests, "get", side_effect=err):
            with self.assertRaises(common.FetchError) as cm:
                common.av_get("TIME_SERIES_DAILY", "FAKEA")
        self.assertNotIn("SECRETKEY123", str(cm.exception))
        self.assertIsNone(cm.exception.__cause__)


if __name__ == "__main__":
    unittest.main()
