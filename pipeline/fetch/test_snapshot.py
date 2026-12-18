"""Offline tests for Issue #4 (snapshot build / check / load). No network: requests.get raises.
Made-up data and fictional tickers / CIKs only (FAKEA, FAKEBM, ZZPL, CIK 9999901); never cite these numbers.

    python -m unittest pipeline.fetch.test_snapshot -v
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

import requests

from pipeline import config
from pipeline.fetch import cache, edgar, snapshot
from pipeline.verify import checks

DATE, AS_OF = "2026-12-10", "2026-12-10T06:00:00-05:00"
CIK = 9999901
ACC = "0009999901-26-00000{}"


def _weekdays(start: str, end: str) -> list[str]:
    d, out = date.fromisoformat(start), []
    while d <= date.fromisoformat(end):
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def _daily(symbol: str, base: float) -> dict:
    days = _weekdays("2026-11-02", "2026-12-11")          # includes Dec 10 and Dec 11: must be trimmed for Dec 10
    return {"Meta Data": {"1. Information": "Daily Prices", "2. Symbol": symbol, "3. Last Refreshed": days[-1],
                          "4. Output Size": "Compact", "5. Time Zone": "US/Eastern"},
            "Time Series (Daily)": {d: {"1. open": f"{base + i:.4f}", "2. high": f"{base + i + 0.5:.4f}",
                                        "3. low": f"{base + i - 0.5:.4f}", "4. close": f"{base + i + 0.1:.4f}",
                                        "5. volume": str(100000 + i)} for i, d in enumerate(days)}}


SUBS = {"filings": {"recent": {
    "form": ["4", "8-K", "10-Q", "8-K", "8-K/A"],
    "filingDate": ["2026-12-09", "2026-12-10", "2026-11-05", "2026-12-09", "2026-10-01"],
    "acceptanceDateTime": ["2026-12-09T21:00:00.000Z", "2026-12-10T12:30:00.000Z", "2026-11-05T21:06:20.000Z",
                           "2026-12-09T21:45:00.000Z", "2026-10-01T20:00:00.000Z"],
    "accessionNumber": [ACC.format(5), ACC.format(4), ACC.format(3), ACC.format(2), ACC.format(1)],
    "items": ["", "2.02,9.01", "", "7.01,9.01", "5.02"], "reportDate": ["", "", "2026-09-30", "", ""],
    "primaryDocument": ["f4.xml", "a.htm", "q.htm", "b.htm", "c.htm"]}}}
BASE = f"https://www.sec.gov/Archives/edgar/data/{CIK}/000999990126000002"
INDEX_HTML = f"""<table class="tableFile" summary="Document Format Files">
<tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
<tr><td>1</td><td>FORM 8-K</td><td><a href="/ix?doc=/Archives/edgar/data/{CIK}/000999990126000002/b.htm">b.htm</a></td><td>8-K</td><td>100</td></tr>
<tr><td>2</td><td>PRESS RELEASE</td><td><a href="/Archives/edgar/data/{CIK}/000999990126000002/ex991.htm">ex991.htm</a></td><td>EX-99.1</td><td>200</td></tr>
</table>"""
PLANTED = [
    {"source_id": "news:planted-zzpl-rumor", "type": "news", "tickers": ["ZZPL"], "published_at": "2026-12-09T11:05:00-05:00",
     "url": "https://example.com/planted/zzpl-rumor", "title": "PLANTED: ZZPL lender said to review credit line",
     "text": "According to people familiar with the matter, ZZPL's lender is reviewing its credit line.",
     "planted": True, "origin": "team"},
    {"source_id": "price:ZZPL", "type": "price", "tickers": ["ZZPL"], "published_at": "2026-12-09T16:30:00-05:00",
     "url": "https://example.com/planted/zzpl-price", "title": "PLANTED: ZZPL daily prices",
     "text": "close@2026-12-08: 9.61\nclose@2026-12-09: 8.42", "planted": True, "origin": "team"}]
PLANTED_PRICES = {"Meta Data": {"2. Symbol": "ZZPL"}, "Time Series (Daily)": {
    "2026-12-09": {"1. open": "9.5", "2. high": "9.6", "3. low": "8.3", "4. close": "8.42", "5. volume": "400000"},
    "2026-12-08": {"1. open": "9.7", "2. high": "9.8", "3. low": "9.5", "4. close": "9.61", "5. volume": "100000"}}}


class NetworkBlocked(AssertionError):
    pass


def _no_network(*a, **k):
    raise NetworkBlocked("a test tried to use the network")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cache_dir, self.snaps, self.profiles = self.tmp / "cache", self.tmp / "snapshots", self.tmp / "profiles"
        self.profiles.mkdir()
        (self.profiles / "fake.yaml").write_text(
            "profile_id: fake\nuniverse:\n  tickers: [FAKEA]\n  benchmarks: [FAKEBM]\nindicators: [FAKESERIES]\n",
            encoding="utf-8")
        self.patches = [mock.patch.object(cache, "CACHE", self.cache_dir),
                        mock.patch.object(config, "SNAPSHOTS", self.snaps),
                        mock.patch.object(config, "PROFILES", self.profiles),
                        mock.patch.object(requests, "get", side_effect=_no_network)]
        for p in self.patches:
            p.start()
        self.seed_cache()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)

    # ---------------------------------------------------------------- fixtures in the cache layout
    def put_av(self, function, symbol, response):
        cache.write_json(cache.av_cache_path(function, symbol),
                         {"_fetched_at": "2026-12-12T09:00:00-05:00", "_request": {"function": function}, "response": response})

    def put_edgar(self, url, payload=None, text=None):
        p = cache.edgar_cache_path(url, as_text=text is not None)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if text is not None else json.dumps(payload), encoding="utf-8")

    def put_fred(self, known_on, observations):
        cache.write_json(cache.fred_cache_path("FAKESERIES", f"asof_{known_on}"),
                         {"_fetched_at": "2026-12-12T10:00:00-05:00", "_request": {"observation_start": "2021-12-01"},
                          "response": {"realtime_start": known_on, "realtime_end": known_on,
                                       "observations": [{"realtime_start": known_on, "realtime_end": known_on,
                                                         "date": d, "value": v} for d, v in observations]}})

    def seed_cache(self):
        self.put_av("TIME_SERIES_DAILY", "FAKEA", _daily("FAKEA", 10))
        self.put_av("TIME_SERIES_DAILY", "FAKEBM", _daily("FAKEBM", 100))
        self.put_av("DIVIDENDS", "FAKEA", {"symbol": "FAKEA", "data": [
            {"ex_dividend_date": "2026-12-15", "declaration_date": "2026-11-15", "amount": "0.25"},   # future: dropped
            {"ex_dividend_date": "2026-12-01", "declaration_date": "2026-11-15", "amount": "0.25"},
            {"ex_dividend_date": "2026-09-01", "declaration_date": "None", "amount": "0.2400"}]})
        self.put_av("SPLITS", "FAKEA", {"symbol": "FAKEA", "data": []})
        self.put_av("DIVIDENDS", "FAKEBM", {"symbol": "FAKEBM", "data": []})
        self.put_av("SPLITS", "FAKEBM", {"symbol": "FAKEBM", "data": [{"effective_date": "2020-03-30", "split_factor": "0.2500"}]})
        self.put_fred("2026-12-09", [("2026-12-07", "4.10"), ("2026-12-08", "."), ("2026-12-09", "4.12")])
        self.put_fred("2026-12-10", [("2026-12-08", "4.11"), ("2026-12-09", "4.12"), ("2026-12-10", "4.20")])
        self.put_edgar(edgar.TICKERS_URL, {"fields": ["cik", "name", "ticker", "exchange"],
                                           "data": [[CIK, "Fake A Energy Corp", "FAKEA", "NYSE"]]})
        self.put_edgar(f"https://data.sec.gov/submissions/CIK{CIK:010d}.json", SUBS)
        self.put_edgar(f"{BASE}/{ACC.format(2)}-index.htm", text=INDEX_HTML)
        self.put_edgar(f"{BASE}/b.htm", text="<html><ix:header>HIDDENXBRL 0009999901</ix:header>"
                                             "<p>UNITED STATES SECURITIES AND EXCHANGE COMMISSION FORM 8-K COVERPAGE</p>"
                                             "<p>Item 7.01 Regulation FD. Fake A Energy furnished a press release.</p></html>")
        self.put_edgar(f"{BASE}/ex991.htm", text="<p>Fake A Energy lowered 2027 guidance to 10,000 barrels per day.</p>")

    def put_planted(self, docs=PLANTED, prices=True):
        d = self.snaps / DATE / "planted"
        (d / "prices").mkdir(parents=True, exist_ok=True)
        (d / "sources.jsonl").write_text("".join(json.dumps(x) + "\n" for x in docs), encoding="utf-8")
        if prices:
            (d / "prices" / "ZZPL.json").write_text(json.dumps(PLANTED_PRICES), encoding="utf-8")
            (d / "corporate_actions").mkdir(exist_ok=True)
            (d / "corporate_actions" / "ZZPL.json").write_text('{"splits": [], "dividends": []}', encoding="utf-8")
        return d

    def final(self, **kw):
        self.put_planted()
        return snapshot.build_snapshot(DATE, final=True, fred_rule="day_before", **kw)

    def sources(self, root):
        return [json.loads(x) for x in (Path(root) / "sources.jsonl").read_text(encoding="utf-8").splitlines()]


# ------------------------------------------------------------------ build: time discipline and traceability
class PreliminaryBuildTests(Base):
    def setUp(self):
        super().setUp()
        self.r = snapshot.build_snapshot(DATE, fred_rule="day_before")
        self.dir = Path(self.r["dir"])

    def test_written_outside_data_snapshots_and_marked_preliminary(self):
        self.assertEqual(self.dir, snapshot.preliminary_root() / DATE)
        self.assertFalse((self.snaps / DATE).exists())
        manifest = json.loads((self.dir / "manifest.json").read_text())
        self.assertTrue(manifest["notes"].startswith("PRELIMINARY"))
        self.assertEqual(manifest["status"], "preliminary")
        self.assertEqual(manifest["as_of"], AS_OF)
        self.assertEqual(self.r["problems"], [p for p in self.r["problems"] if "PRELIMINARY" in p])
        self.assertEqual(len(self.r["problems"]), 1)
        self.assertFalse((self.cache_dir / "alpha_vantage" / "_ledger.json").exists(), "no Alpha Vantage request")

    def test_price_bars_end_before_as_of_and_hide_later_data(self):
        p = json.loads((self.dir / "prices" / "FAKEA.json").read_text())
        self.assertEqual(max(p["Time Series (Daily)"]), "2026-12-09")
        self.assertEqual(p["Meta Data"]["3. Last Refreshed"], "2026-12-09")
        self.assertNotIn("2026-12-11", json.dumps(p))
        src = {s["source_id"]: s for s in self.sources(self.dir)}["price:FAKEA"]
        self.assertEqual(src["published_at"], "2026-12-09T16:30:00-05:00")      # close of the last bar, not later
        self.assertIn("close@2026-12-09: ", src["text"])
        self.assertIn("ex_dividend@2026-12-01: 0.25", src["text"])             # recent corporate action shown
        self.assertNotIn("2026-09-01", src["text"])                            # older than 30 days: data file only

    def test_corporate_actions_normalized_and_future_dropped(self):
        a = json.loads((self.dir / "corporate_actions" / "FAKEA.json").read_text())
        self.assertEqual(a, {"splits": [], "dividends": [{"ex_date": "2026-12-01", "amount": 0.25},
                                                         {"ex_date": "2026-09-01", "amount": 0.24}]})
        b = json.loads((self.dir / "corporate_actions" / "FAKEBM.json").read_text())
        self.assertEqual(b["splits"], [{"date": "2020-03-30", "ratio": 0.25}])

    def test_macro_as_known_the_day_before_and_stamped_end_of_that_day(self):
        m = json.loads((self.dir / "macro" / "FAKESERIES.json").read_text())
        self.assertEqual(m["realtime_end"], "2026-12-09")
        src = {s["source_id"]: s for s in self.sources(self.dir)}["macro:FAKESERIES"]
        self.assertEqual(src["published_at"], "2026-12-09T23:59:59-05:00")
        self.assertIn("value@2026-12-09: 4.12", src["text"])
        self.assertNotIn("2026-12-08", src["text"])                     # '.' (missing) values are not written

    def test_filings_cut_on_exact_acceptance_time_with_press_release(self):
        by_id = {s["source_id"]: s for s in self.sources(self.dir)}
        self.assertIn(f"edgar:{ACC.format(2)}", by_id)                  # 8-K 16:45 ET Dec 9
        self.assertIn(f"edgar:{ACC.format(2)}:ex-99.1", by_id)          # its press release
        self.assertIn(f"edgar:{ACC.format(3)}", by_id)                  # 10-Q Nov 5
        self.assertNotIn(f"edgar:{ACC.format(4)}", by_id)               # 8-K accepted 07:30 ET Dec 10: after as_of
        self.assertNotIn(f"edgar:{ACC.format(5)}", by_id)               # Form 4: not a covered form
        self.assertNotIn(f"edgar:{ACC.format(1)}", by_id)               # before the 45-day lookback
        k8 = by_id[f"edgar:{ACC.format(2)}"]
        self.assertEqual(k8["published_at"], "2026-12-09T16:45:00-05:00")
        self.assertEqual(k8["url"], f"{BASE}/b.htm")
        self.assertIn("Item 7.01 Regulation FD Disclosure", k8["title"])
        self.assertNotIn("HIDDENXBRL", k8["text"])
        self.assertNotIn("COVERPAGE", k8["text"])                       # body starts at the first Item heading
        self.assertIn("Item 7.01 Regulation FD. Fake A Energy furnished", k8["text"])
        self.assertIn("10,000 barrels", by_id[f"edgar:{ACC.format(2)}:ex-99.1"]["text"])

    def test_every_source_traceable_and_not_after_as_of(self):
        for s in self.sources(self.dir):
            self.assertTrue(s["url"].startswith("https://"), s["source_id"])
            self.assertLessEqual(snapshot._time(s["published_at"]), snapshot._time(AS_OF), s["source_id"])
            self.assertIs(s["planted"], False)
            self.assertNotIn("apikey", s["url"].lower())

    def test_rebuild_is_byte_identical(self):
        before = {p.relative_to(self.dir): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}
        snapshot.build_snapshot(DATE, fred_rule="day_before")
        after = {p.relative_to(self.dir): p.read_bytes() for p in self.dir.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_gaps_are_listed_not_hidden(self):
        (cache.av_cache_path("SPLITS", "FAKEA")).unlink()
        r = snapshot.build_snapshot(DATE, fred_rule="day_before")
        self.assertIn("corporate actions: FAKEA (splits not cached yet)", r["missing"])
        self.assertFalse((Path(r["dir"]) / "corporate_actions" / "FAKEA.json").exists())
        self.assertTrue(any("corporate_actions/FAKEA.json is missing" in p for p in r["problems"]))
        self.assertIn("Missing: corporate actions: FAKEA", json.loads((Path(r["dir"]) / "manifest.json").read_text())["notes"])


class FredRuleTests(Base):
    def test_as_of_date_rule_drops_same_day_observation_and_clamps_stamp(self):
        r = snapshot.build_snapshot(DATE, fred_rule="as_of_date")
        m = json.loads((Path(r["dir"]) / "macro" / "FAKESERIES.json").read_text())
        self.assertEqual([o["date"] for o in m["observations"]], ["2026-12-08", "2026-12-09"])
        src = {s["source_id"]: s for s in self.sources(r["dir"])}["macro:FAKESERIES"]
        self.assertEqual(src["published_at"], AS_OF)
        self.assertIn("dropped (1)", json.loads((Path(r["dir"]) / "manifest.json").read_text())["notes"])


# ------------------------------------------------------------------ final build: completeness gate
class FinalBuildTests(Base):
    def test_final_build_passes_check_and_merges_planted_as_written(self):
        planted = self.snaps / DATE / "planted"
        r = self.final()
        self.assertEqual(r["problems"], [])
        self.assertEqual(Path(r["dir"]), self.snaps / DATE)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = snapshot.main(["--date", DATE, "--check"])
        self.assertEqual((out.getvalue().strip(), code), ("OK", 0))
        merged = {s["source_id"]: s for s in self.sources(r["dir"])}
        for doc in PLANTED:
            self.assertEqual(merged[doc["source_id"]], doc)
        self.assertEqual(json.loads((planted / "sources.jsonl").read_text().splitlines()[0]), PLANTED[0])
        self.assertTrue((self.snaps / DATE / "prices" / "ZZPL.json").exists())
        self.assertTrue(json.loads((self.snaps / DATE / "manifest.json").read_text())["notes"].startswith("FINAL"))
        self.assertEqual(json.loads((self.snaps / DATE / "manifest.json").read_text())["status"], "final")

    def test_rebuild_never_touches_planted_folder(self):
        self.final()
        planted = self.snaps / DATE / "planted"
        before = {p: p.read_bytes() for p in planted.rglob("*") if p.is_file()}
        snapshot.build_snapshot(DATE, final=True, fred_rule="day_before")
        self.assertEqual(before, {p: p.read_bytes() for p in planted.rglob("*") if p.is_file()})

    def refused(self, fragment, **kw):
        with self.assertRaises(snapshot.BuildError) as cm:
            snapshot.build_snapshot(DATE, final=True, **kw)
        self.assertIn(fragment, str(cm.exception))
        self.assertFalse((self.snaps / DATE / "manifest.json").exists(), "nothing written on refusal")

    def test_refuses_draft_universe(self):
        draft = self.tmp / "draft.yaml"
        draft.write_text("profiles:\n  p:\n    tickers: [FAKEA]\n    benchmarks: [FAKEBM]\n", encoding="utf-8")
        self.put_planted()
        self.refused("not the signed profiles", universe=draft, fred_rule="day_before")

    def test_refuses_placeholder_tickers(self):
        (self.profiles / "fake.yaml").write_text(
            "universe:\n  tickers: [FAKEA, OG1]\n  benchmarks: [FAKEBM]\nindicators: [FAKESERIES]\n", encoding="utf-8")
        self.put_planted()
        self.refused("placeholder tickers: OG1", fred_rule="day_before")

    def test_refuses_without_explicit_fred_rule(self):
        self.put_planted()
        self.refused("FRED date rule must be given explicitly")

    def test_refuses_missing_corporate_actions(self):
        cache.av_cache_path("DIVIDENDS", "FAKEBM").unlink()
        self.put_planted()
        self.refused("corporate actions: FAKEBM (dividends not cached yet)", fred_rule="day_before")

    def test_refuses_without_planted_documents_unless_allowed(self):
        self.refused("no planted documents", fred_rule="day_before")
        r = snapshot.build_snapshot(DATE, final=True, fred_rule="day_before", allow_no_planted=True)
        self.assertEqual(r["problems"], [])

    def test_refuses_planted_data_for_a_real_ticker(self):
        d = self.put_planted()
        shutil.copy(d / "prices" / "ZZPL.json", d / "prices" / "FAKEA.json")
        self.refused("planted data uses real universe tickers: FAKEA", fred_rule="day_before")

    def test_refuses_unmarked_planted_document(self):
        bad = dict(PLANTED[0], planted=False)
        self.put_planted([bad, PLANTED[1]])
        with self.assertRaises(snapshot.BuildError) as cm:
            snapshot.build_snapshot(DATE, final=True, fred_rule="day_before")
        self.assertIn("planted is not true", str(cm.exception))


# ------------------------------------------------------------------ check: each rule catches its problem
class CheckTests(Base):
    def setUp(self):
        super().setUp()
        self.final()
        self.dir = self.snaps / DATE

    def edit_sources(self, fn):
        rows = self.sources(self.dir)
        rows = fn(rows) or rows
        (self.dir / "sources.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def assertFlags(self, fragment):
        problems = snapshot.check_snapshot(DATE)
        self.assertTrue(any(fragment in p for p in problems), f"{fragment!r} not in {problems}")

    def test_clean_snapshot_is_ok(self):
        self.assertEqual(snapshot.check_snapshot(DATE), [])

    def test_source_after_as_of(self):
        self.edit_sources(lambda rows: rows[0].update(published_at="2026-12-10T07:00:00-05:00"))
        self.assertFlags("after as_of")

    def test_time_without_timezone(self):
        self.edit_sources(lambda rows: rows[0].update(published_at="2026-12-09T16:00:00"))
        self.assertFlags("has no valid time with a timezone")

    def test_missing_url_and_id(self):
        self.edit_sources(lambda rows: rows[0].update(url="", source_id=""))
        self.assertFlags("no http(s) URL")
        self.assertFlags("empty source_id")

    def test_duplicate_id(self):
        self.edit_sources(lambda rows: rows + [rows[0]])
        self.assertFlags("appears 2 times")

    def test_planted_with_real_ticker(self):
        self.edit_sources(lambda rows: [r.update(tickers=["FAKEA"]) for r in rows if r["planted"]] and None)
        self.assertFlags("planted document uses the real ticker FAKEA")

    def test_planted_with_ticker_listed_at_the_sec(self):
        self.put_edgar(edgar.TICKERS_URL, {"fields": ["cik", "name", "ticker", "exchange"],
                                           "data": [[CIK, "Fake A Energy Corp", "FAKEA", "NYSE"],
                                                    [9999902, "Real Listed Co", "ZZPL", "NYSE"]]})
        self.assertFlags("planted document uses the real ticker ZZPL")

    def test_team_document_not_marked_planted(self):
        self.edit_sources(lambda rows: [r.update(planted=False) for r in rows if r["origin"] == "team"] and None)
        self.assertFlags("a team-made document must have planted=true")
        self.assertFlags("not merged into sources.jsonl")

    def test_price_bar_on_as_of_day(self):
        p = self.dir / "prices" / "FAKEA.json"
        doc = json.loads(p.read_text())
        doc["Time Series (Daily)"]["2026-12-10"] = doc["Time Series (Daily)"]["2026-12-09"]
        p.write_text(json.dumps(doc))
        self.assertFlags("prices/FAKEA.json has 1 bar(s) dated on or after the as_of day")

    def test_macro_observation_on_as_of_day(self):
        p = self.dir / "macro" / "FAKESERIES.json"
        doc = json.loads(p.read_text())
        doc["observations"].append({"date": "2026-12-10", "value": "4.2"})
        p.write_text(json.dumps(doc))
        self.assertFlags("observation(s) dated on or after the as_of day")

    def test_number_in_price_document_must_match_data(self):
        self.edit_sources(lambda rows: [r.update(text=r["text"].replace("close@2026-12-09: ", "close@2026-12-09: 1"))
                                        for r in rows if r["source_id"] == "price:FAKEA"] and None)
        self.assertFlags("price:FAKEA: close@2026-12-09")

    def test_number_in_macro_document_must_match_data(self):
        self.edit_sources(lambda rows: [r.update(text=r["text"].replace("value@2026-12-09: 4.12", "value@2026-12-09: 4.21"))
                                        for r in rows if r["source_id"] == "macro:FAKESERIES"] and None)
        self.assertFlags("macro:FAKESERIES: value@2026-12-09 = 4.21")

    def test_missing_corporate_actions_and_prices(self):
        (self.dir / "corporate_actions" / "FAKEBM.json").unlink()
        (self.dir / "prices" / "FAKEA.json").unlink()
        self.assertFlags("corporate_actions/FAKEBM.json is missing")
        self.assertFlags("prices/FAKEA.json is missing")

    def test_bad_corporate_action_format(self):
        (self.dir / "corporate_actions" / "FAKEA.json").write_text('{"dividends": [{"ex_date": "2026-12-01", "amount": "0.25"}], "splits": []}')
        self.assertFlags("needs 'ex_date' and a numeric 'amount'")

    def edit_manifest(self, fn):
        m = json.loads((self.dir / "manifest.json").read_text())
        fn(m)
        (self.dir / "manifest.json").write_text(json.dumps(m), encoding="utf-8")

    def test_manifest_status_is_required_and_checked(self):
        self.edit_manifest(lambda m: m.pop("status"))
        self.assertFlags("missing 'status'")
        self.edit_manifest(lambda m: m.update(status="draft"))
        self.assertFlags("status 'draft' is not one of final, preliminary")
        self.edit_manifest(lambda m: m.update(status="preliminary"))
        self.assertFlags("PRELIMINARY")

    def test_preliminary_never_prints_ok(self):
        r = snapshot.build_snapshot(DATE, fred_rule="day_before")
        self.assertTrue(any("PRELIMINARY" in p for p in snapshot.check_snapshot(DATE, preliminary=True)))
        self.assertTrue(r["dir"].startswith(str(snapshot.preliminary_root())))


# ------------------------------------------------------------------ compatibility with the verifier and the loader
class CompatibilityTests(Base):
    def setUp(self):
        super().setUp()
        self.final()
        self.snap = snapshot.load_snapshot(DATE)

    def item(self, value):
        return {"rank": 1, "event_id": None, "headline": "Fake A closed lower", "why_it_matters": "x",
                "facts": [{"text": f"FAKEA closed at {value} on Dec 9.", "source_ids": ["price:FAKEA"],
                           "figures": [{"label": "close", "value": value, "unit": "USD", "source_id": "price:FAKEA",
                                        "field": "close@2026-12-09"}]}],
                "interpretation": None, "check_next": []}

    def test_loader_returns_contract_shape(self):
        self.assertEqual(set(self.snap), {"manifest", "sources", "prices", "corporate_actions", "macro"})
        self.assertEqual(self.snap["manifest"]["as_of"], AS_OF)
        self.assertIn("FAKEA", self.snap["prices"])

    def test_verifier_number_and_source_checks_read_snapshot_documents(self):
        bars = self.snap["prices"]["FAKEA"]["Time Series (Daily)"]
        close = float(bars["2026-12-09"]["4. close"])
        self.assertTrue(checks.check_numbers(self.item(close), self.snap, [])["passed"])
        self.assertTrue(checks.check_sources(self.item(close), self.snap, [])["passed"])
        self.assertFalse(checks.check_numbers(self.item(round(close + 1, 2)), self.snap, [])["passed"])

    def test_filing_number_is_checkable_as_text(self):
        it = self.item(0)
        it["facts"] = [{"text": "Guidance was cut to 10,000 barrels per day.", "source_ids": [f"edgar:{ACC.format(2)}:ex-99.1"],
                        "figures": [{"label": "guidance", "value": 10000, "unit": "boe/d",
                                     "source_id": f"edgar:{ACC.format(2)}:ex-99.1", "field": "text"}]}]
        it["headline"] = "Fake A cut guidance"
        self.assertTrue(checks.check_numbers(it, self.snap, [])["passed"], checks.check_numbers(it, self.snap, []))


class UniverseTests(Base):
    def test_draft_universe_file_and_official_indicators(self):
        draft = self.tmp / "draft.yaml"
        draft.write_text("profiles:\n  p:\n    tickers: [FAKEA, OG2]\n    benchmarks: [FAKEBM]\n", encoding="utf-8")
        u = snapshot.load_universe(draft)
        self.assertEqual((u["tickers"], u["benchmarks"], u["indicators"], u["placeholders"], u["draft"]),
                         (["FAKEA"], ["FAKEBM"], ["FAKESERIES"], ["OG2"], True))
        self.assertFalse(snapshot.load_universe()["draft"])
        self.assertEqual(u["source"], "draft.yaml")            # never an absolute local path in a manifest

    def test_as_of_uses_eastern_offset(self):
        self.assertEqual(snapshot.as_of_for("2026-12-10"), AS_OF)
        self.assertEqual(snapshot.as_of_for("2026-07-10"), "2026-07-10T06:00:00-04:00")


if __name__ == "__main__":
    unittest.main()
