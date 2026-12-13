"""Offline tests for the Issue #3 fetchers. No network: requests.get is replaced. Made-up data and fictional
tickers / CIKs only (FAKEA, FAKEB, FAKEBM, CIK 9999901...); never cite these numbers as results.

    python -m unittest pipeline.fetch.test_fetch -v
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import requests

from pipeline import config
from pipeline.fetch import alpha_vantage, cache, edgar, fred

SECRET = "SECRETKEY123"
UA = "Test Person test@example.invalid"


def _resp(payload=None, status=200, text=None):
    r = mock.Mock(status_code=status)
    if payload is not None:
        r.json.return_value = payload
        r.text = json.dumps(payload)
    else:
        r.json.side_effect = ValueError("not json")
        r.text = text or ""
    return r


def _daily(closes: dict[str, float]) -> dict:
    return {"Meta Data": {"2. Symbol": "FAKE"}, "Time Series (Daily)": {
        d: {"1. open": "1", "2. high": "1", "3. low": "1", "4. close": str(c), "5. volume": "100"} for d, c in closes.items()}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(cache, "CACHE", Path(self.tmp.name) / "cache"),
                        mock.patch.object(cache, "AV_SPACING_S", 0.0),
                        mock.patch.object(cache, "EDGAR_SPACING_S", 0.0),
                        mock.patch.object(cache, "FRED_SPACING_S", 0.0),
                        mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", SECRET),
                        mock.patch.object(config, "FRED_API_KEY", SECRET + "F"),
                        mock.patch.object(config, "EDGAR_USER_AGENT", UA)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def put_edgar(self, url, payload=None, text=None):
        p = cache.edgar_cache_path(url, as_text=text is not None)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if text is not None else json.dumps(payload), encoding="utf-8")


# ------------------------------------------------------------------ criterion: re-running uses the cache
class RerunUsesCacheTests(Base):
    def test_second_run_of_a_universe_sends_zero_requests(self):
        payloads = {"TIME_SERIES_DAILY": _daily({"2026-12-01": 10}), "DIVIDENDS": {"symbol": "X", "data": []},
                    "SPLITS": {"symbol": "X", "data": []}}
        with mock.patch.object(requests, "get", side_effect=lambda url, params, **k: _resp(payloads[params["function"]])) as g:
            first = alpha_vantage.run(["FAKEBM", "FAKEA", "FAKEB"])
            self.assertEqual((first["sent"], first["fetched"]), (9, 9))
            before = cache.network_calls
            second = alpha_vantage.run(["FAKEBM", "FAKEA", "FAKEB"])
            self.assertEqual((second["missing"], second["sent"]), (0, 0))
            self.assertEqual(cache.network_calls, before)
            self.assertEqual(g.call_count, 9)

    def test_edgar_and_fred_rerun_send_nothing(self):
        with mock.patch.object(requests, "get", return_value=_resp({"observations": [{"date": "2026-12-08", "value": "1"}]})) as g:
            fred.observations("FAKESERIES", "2026-12-09")
            fred.observations("FAKESERIES", "2026-12-09")
            cache.edgar_get("https://www.sec.gov/fake.json")
            cache.edgar_get("https://www.sec.gov/fake.json")
            self.assertEqual(g.call_count, 2)


# ------------------------------------------------------------------ criterion: request budget fits the free tier
class BudgetTests(Base):
    def test_budget_stops_a_run_and_keeps_order(self):
        with mock.patch.object(requests, "get", return_value=_resp(_daily({"2026-12-01": 1}))) as g:
            s = alpha_vantage.run(["FAKEA", "FAKEB", "FAKEC"], budget=2)
        self.assertTrue(s["stopped_over_budget"])
        self.assertEqual(g.call_count, 2)
        sent = [c.kwargs["params"]["function"] + ":" + c.kwargs["params"]["symbol"] for c in g.call_args_list]
        self.assertEqual(sent, ["TIME_SERIES_DAILY:FAKEA", "TIME_SERIES_DAILY:FAKEB"])   # prices first

    def test_budget_can_never_exceed_25(self):
        with mock.patch.object(cache, "av_requests_today", return_value=25), \
             mock.patch.object(requests, "get") as g:
            self.assertEqual(cache.av_get("TIME_SERIES_DAILY", "FAKEA", budget=100)[0], "over_budget")
            g.assert_not_called()

    def test_failed_request_still_counts(self):
        with mock.patch.object(requests, "get", side_effect=requests.ConnectionError("x")):
            with self.assertRaises(cache.FetchError):
                cache.av_get("TIME_SERIES_DAILY", "FAKEA")
        self.assertEqual(cache.av_requests_today(), 1)

    def test_plan_sends_nothing_and_refuses_placeholders(self):
        with mock.patch.object(requests, "get") as g:
            s = alpha_vantage.run(["XOP", "OG1", "CRE4", "FAKEA"], dry=True)
            g.assert_not_called()
        self.assertEqual(s["refused_placeholders"], ["OG1", "CRE4"])
        self.assertEqual(s["missing"], 6)


# ------------------------------------------------------------------ provider messages, news
class MessageTests(Base):
    def test_premium_news_is_unavailable_not_cached_and_counted(self):
        msg = {"Information": "Thank you for using Alpha Vantage! This is a premium endpoint."}
        with mock.patch.object(requests, "get", return_value=_resp(msg)):
            r = alpha_vantage.news("FAKEA", "20261201T0000", "20261210T0600")
        self.assertEqual(r["status"], "unavailable")
        self.assertIn("premium", r["data"]["message"])
        self.assertEqual(list((cache.CACHE / "alpha_vantage").glob("NEWS_SENTIMENT/*")), [])
        self.assertEqual(cache.av_requests_today(), 1)

    def test_rate_limit_note_is_not_cached(self):
        with mock.patch.object(requests, "get", return_value=_resp({"Note": "limit reached"})):
            self.assertEqual(alpha_vantage.daily("FAKEA")["status"], "av_message")
        self.assertFalse(cache.av_cache_path("TIME_SERIES_DAILY", "FAKEA").exists())

    def test_http_error_raises_without_url(self):
        with mock.patch.object(requests, "get", return_value=_resp({}, status=503)):
            with self.assertRaises(cache.FetchError) as cm:
                alpha_vantage.daily("FAKEA")
        self.assertNotIn("apikey", str(cm.exception))


# ------------------------------------------------------------------ criterion: keys / User-Agent from .env only
class SecretTests(Base):
    def test_key_not_in_cache_file_or_messages(self):
        with mock.patch.object(requests, "get", return_value=_resp(_daily({"2026-12-01": 1}))):
            alpha_vantage.daily("FAKEA")
        self.assertNotIn(SECRET, cache.av_cache_path("TIME_SERIES_DAILY", "FAKEA").read_text())
        with mock.patch.object(requests, "get", return_value=_resp({"Information": f"bad key {SECRET}"})):
            r = alpha_vantage.dividends("FAKEB")
        self.assertNotIn(SECRET, r["data"]["message"])

    def test_network_error_drops_url_with_key(self):
        err = requests.ConnectionError(f"failed: https://www.alphavantage.co/query?apikey={SECRET}")
        with mock.patch.object(requests, "get", side_effect=err):
            with self.assertRaises(cache.FetchError) as cm:
                alpha_vantage.daily("FAKEA")
        self.assertNotIn(SECRET, str(cm.exception))
        self.assertIsNone(cm.exception.__cause__)

    def test_user_agent_sent_but_not_stored(self):
        with mock.patch.object(requests, "get", return_value=_resp({"ok": 1})) as g:
            cache.edgar_get("https://www.sec.gov/fake2.json")
        self.assertEqual(g.call_args.kwargs["headers"]["User-Agent"], UA)
        stored = "".join(p.read_text() for p in (cache.CACHE / "edgar").iterdir())
        self.assertNotIn(UA, stored)

    def test_missing_credentials_fail_clearly(self):
        with mock.patch.object(config, "ALPHA_VANTAGE_API_KEY", ""), mock.patch.object(requests, "get") as g:
            with self.assertRaisesRegex(cache.FetchError, "not set in .env"):
                alpha_vantage.daily("FAKEA")
            g.assert_not_called()
        with mock.patch.object(config, "EDGAR_USER_AGENT", ""):
            with self.assertRaisesRegex(cache.FetchError, "EDGAR_USER_AGENT"):
                cache.edgar_get("https://www.sec.gov/other.json")

    def test_fetch_code_reads_secrets_only_through_config(self):
        src = "".join(p.read_text() for p in Path(cache.__file__).parent.glob("*.py") if p.name != "test_fetch.py")
        self.assertNotRegex(src, r"getenv\([\"'](ALPHA_VANTAGE_API_KEY|FRED_API_KEY|EDGAR_USER_AGENT)")
        self.assertNotRegex(src, r"apikey=[A-Za-z0-9]{8,}")
        self.assertNotRegex(src, r"User-Agent\"?:\s*\"[^\"]*@")

    def test_real_credentials_appear_in_no_repo_source_file(self):
        real = [v for v in (os.environ.get("ALPHA_VANTAGE_API_KEY"), os.environ.get("FRED_API_KEY"),
                            os.environ.get("EDGAR_USER_AGENT")) if v]
        if not real:
            self.skipTest("no real credentials loaded")
        root = config.ROOT
        files = [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts and "cache" not in p.parts
                 and ".venv" not in p.parts and p.name != ".env" and p.suffix in {".py", ".md", ".json", ".yaml", ".txt", ".csv", ".jsonl", ".html"}]
        leaks = [str(p) for p in files if any(v in p.read_text(errors="ignore") for v in real)]
        self.assertEqual(leaks, [])


# ------------------------------------------------------------------ EDGAR
TICKERS = {"fields": ["cik", "name", "ticker", "exchange"],
           "data": [[9999901, "Fake Energy Corp", "FAKEA", "NYSE"], [9999902, "Fake Bank Inc", "FAKEB", "TXSE"],
                    [9999902, "Fake Bank Inc", "FAKEB-PB", "TXSE"]]}
SUBS = {"filings": {"recent": {
    "form": ["4", "8-K", "10-Q", "8-K", "8-K/A"],
    "filingDate": ["2026-12-09", "2026-12-10", "2026-11-05", "2026-12-09", "2026-10-01"],
    "acceptanceDateTime": ["2026-12-09T21:00:00.000Z", "2026-12-10T12:30:00.000Z", "2026-11-05T21:06:20.000Z",
                           "2026-12-09T21:45:00.000Z", "2026-10-01T20:00:00.000Z"],
    "accessionNumber": ["0009999901-26-000005", "0009999901-26-000004", "0009999901-26-000003",
                        "0009999901-26-000002", "0009999901-26-000001"],
    "items": ["", "2.02,9.01", "", "7.01,9.01", "5.02"], "reportDate": ["", "", "2026-09-30", "", ""],
    "primaryDocument": ["f4.xml", "a.htm", "q.htm", "b.htm", "c.htm"]}}}
INDEX_HTML = """<table class="tableFile" summary="Document Format Files">
<tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
<tr><td scope="row">1</td><td scope="row">FORM 8-K</td><td scope="row"><a href="/ix?doc=/Archives/edgar/data/9999901/000999990126000002/b.htm">b.htm</a></td><td scope="row">8-K</td><td scope="row">100</td></tr>
<tr><td scope="row">2</td><td scope="row">PRESS RELEASE</td><td scope="row"><a href="/Archives/edgar/data/9999901/000999990126000002/ex991.htm">ex991.htm</a></td><td scope="row">EX-99.1</td><td scope="row">200</td></tr>
<tr><td scope="row">3</td><td scope="row">GRAPHIC</td><td scope="row"><a href="/Archives/edgar/data/9999901/000999990126000002/g.jpg">g.jpg</a></td><td scope="row">GRAPHIC</td><td scope="row">300</td></tr>
</table>"""


class EdgarTests(Base):
    def setUp(self):
        super().setUp()
        self.put_edgar(edgar.TICKERS_URL, TICKERS)
        self.put_edgar("https://data.sec.gov/submissions/CIK0009999901.json", SUBS)

    def test_ticker_lookup_including_suffixes(self):
        self.assertEqual(edgar.ticker_to_cik("FAKEA")["cik"], 9999901)
        self.assertEqual(edgar.ticker_to_cik("fakeb-pb")["cik"], 9999902)
        self.assertEqual(edgar.ticker_to_cik("FAKEA.W")["cik"], 9999901)
        self.assertIsNone(edgar.ticker_to_cik("NOPE"))

    def test_acceptance_time_converted_to_eastern_with_offset(self):
        self.assertEqual(edgar.accepted_at_et("2026-11-23T11:45:42.000Z"), "2026-11-23T06:45:42-05:00")
        self.assertEqual(edgar.accepted_at_et("2026-10-27T20:21:24.000Z"), "2026-10-27T16:21:24-04:00")

    def test_acceptance_time_tolerates_other_formats_and_missing_values(self):
        self.assertEqual(edgar.accepted_at_et("2026-11-23T11:45:42.123Z"), "2026-11-23T06:45:42-05:00")
        self.assertEqual(edgar.accepted_at_et("2026-11-23T11:45:42Z"), "2026-11-23T06:45:42-05:00")
        self.assertEqual(edgar.accepted_at_et("2026-11-23T11:45:42"), "2026-11-23T06:45:42-05:00")   # no zone = UTC
        for bad in ("", None, "not a date"):
            self.assertEqual(edgar.accepted_at_et(bad), "")

    def test_filing_with_unknown_acceptance_time_is_excluded_under_a_cutoff(self):
        subs = json.loads(json.dumps(SUBS))
        subs["filings"]["recent"]["acceptanceDateTime"][3] = ""      # the 8-K accepted 2026-12-09 16:45 ET
        self.put_edgar("https://data.sec.gov/submissions/CIK0009999901.json", subs)
        fs = edgar.recent_filings("FAKEA", since="2026-11-01", until="2026-12-10T06:00:00-05:00")
        self.assertNotIn("2", [f["accession"][-1] for f in fs])

    def test_invalid_json_reply_is_not_cached(self):
        url = "https://data.sec.gov/submissions/CIK0009999903.json"
        with mock.patch.object(requests, "get", return_value=_resp(text="<html>Request Rate Threshold Exceeded</html>")):
            with self.assertRaisesRegex(cache.FetchError, "not valid JSON"):
                cache.edgar_get(url)
        self.assertFalse(cache.edgar_cache_path(url, as_text=False).exists())

    def test_filters_forms_and_cuts_on_exact_acceptance_time(self):
        with mock.patch.object(requests, "get") as g:
            fs = edgar.recent_filings("FAKEA", since="2026-11-01", until="2026-12-10T06:00:00-05:00")
            g.assert_not_called()
        self.assertEqual([f["accession"][-1] for f in fs], ["2", "3"])     # 8-K at 07:30 ET Dec 10 excluded; Form 4 excluded
        self.assertEqual(fs[0]["accepted_at"], "2026-12-09T16:45:00-05:00")
        self.assertEqual(fs[0]["items"], ["7.01", "9.01"])
        self.assertTrue(fs[0]["index_url"].endswith("0009999901-26-000002-index.htm"))
        later = edgar.recent_filings("FAKEA", until="2026-12-10T08:00:00-05:00")
        self.assertIn("4", [f["accession"][-1] for f in later])
        with self.assertRaises(ValueError):
            edgar.recent_filings("FAKEA", until="2026-12-10T06:00:00")    # no timezone
        with self.assertRaises(LookupError):
            edgar.recent_filings("NOPE")

    def test_press_release_exhibits_parsed(self):
        f = edgar.recent_filings("FAKEA", since="2026-12-01", until="2026-12-10T06:00:00-05:00")[0]
        self.put_edgar(f["index_url"], text=INDEX_HTML)
        docs = edgar.filing_documents(f)
        self.assertEqual([d["type"] for d in docs], ["8-K", "EX-99.1", "GRAPHIC"])
        self.assertEqual(docs[0]["url"], "https://www.sec.gov/Archives/edgar/data/9999901/000999990126000002/b.htm")
        self.assertEqual([d["description"] for d in edgar.press_releases(f)], ["PRESS RELEASE"])

    def test_404_returns_none_and_is_not_cached(self):
        with mock.patch.object(requests, "get", return_value=_resp(text="", status=404)) as g:
            self.assertIsNone(cache.edgar_get("https://www.sec.gov/missing.json"))
            self.assertIsNone(cache.edgar_get("https://www.sec.gov/missing.json"))
            self.assertEqual(g.call_count, 2)

    def test_html_to_text(self):
        self.assertEqual(edgar.html_to_text("<p>A&amp;B</p><script>x()</script> <b>c</b>"), "A&B c")


# ------------------------------------------------------------------ FRED
class FredTests(Base):
    def test_date_rule_is_configurable(self):
        self.assertEqual(fred.as_known_on("2026-12-10", "as_of_date"), "2026-12-10")
        self.assertEqual(fred.as_known_on("2026-12-10", "day_before"), "2026-12-09")
        self.assertEqual(fred.as_known_on("2026-03-01", "day_before"), "2026-02-28")
        with mock.patch.dict(os.environ, {"FRED_AS_KNOWN_RULE": "day_before"}):
            self.assertEqual(fred.as_known_on("2026-12-11"), "2026-12-10")
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("FRED_AS_KNOWN_RULE", None)
            self.assertEqual(fred.as_known_on("2026-12-11"), "2026-12-11")     # default = current contract
        with self.assertRaises(ValueError):
            fred.as_known_on("2026-12-10", "same_day_after_close")

    def test_requests_use_the_real_time_date_and_skip_missing_values(self):
        obs = {"observations": [{"date": "2026-12-07", "value": "70.1"}, {"date": "2026-12-08", "value": "."}]}
        with mock.patch.object(requests, "get", return_value=_resp(obs)) as g:
            r = fred.fetch("FAKESERIES", "2026-12-10", rule="day_before")
        p = g.call_args.kwargs["params"]
        self.assertEqual((p["realtime_start"], p["realtime_end"]), ("2026-12-09", "2026-12-09"))
        self.assertEqual(r["known_on"], "2026-12-09")
        self.assertEqual(fred.values(r["data"]), [("2026-12-07", 70.1)])
        self.assertNotIn(SECRET + "F", fred.cache.fred_cache_path("FAKESERIES", "asof_2026-12-09").read_text())

    def test_wider_cached_file_is_reused_narrower_is_not(self):
        wide = cache.fred_cache_path("FAKESERIES", "asof_2026-12-09")
        cache.write_json(wide, {"_request": {"observation_start": "2021-12-01"}, "response": {"observations": []}})
        with mock.patch.object(requests, "get") as g:
            fred.observations("FAKESERIES", "2026-12-09", start="2026-07-01")
            g.assert_not_called()
        cache.write_json(wide, {"_request": {"observation_start": "2026-07-01"}, "response": {"observations": []}})
        with mock.patch.object(requests, "get", return_value=_resp({"observations": []})) as g:
            fred.observations("FAKESERIES", "2026-12-09", start="2021-12-01")
            self.assertEqual(g.call_count, 1)
        self.assertTrue(cache.fred_cache_path("FAKESERIES", "asof_2026-12-09__from_2021-12-01").exists())


# ------------------------------------------------------------------ universe files
class UniverseTests(Base):
    def test_reads_calibration_and_profile_formats(self):
        d = Path(self.tmp.name)
        (d / "u.yaml").write_text("profiles:\n  a: {benchmarks: [XOP], tickers: [FAKEA], supplementary: [FAKEZ]}\n"
                                  "  b: {benchmarks: [XLRE], tickers: [FAKEB, FAKEA]}\n")
        self.assertEqual(alpha_vantage.symbols_from_universe(d / "u.yaml"), ["XOP", "FAKEA", "FAKEZ", "XLRE", "FAKEB"])
        prof = d / "profiles"
        prof.mkdir()
        (prof / "p.yaml").write_text("profile_id: p\nuniverse:\n  tickers: [OG1, OG2]\n  benchmarks: [XOP]\n")
        self.assertEqual(alpha_vantage.symbols_from_universe(prof), ["XOP", "OG1", "OG2"])

    def test_cache_writes_are_atomic(self):
        p = cache.av_cache_path("TIME_SERIES_DAILY", "FAKEA")
        cache.write_json(p, {"a": 1})
        self.assertTrue(p.exists())
        self.assertEqual(list(p.parent.glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
