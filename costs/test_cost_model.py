"""Offline tests for costs/cost_model.py (Issue #16). Run: python -m unittest costs.test_cost_model -v

Every log and results file here is made up in a temp folder; expected dollars are worked out by hand from
pricing.yaml in the comments. Nothing is fetched, nothing in costs/logs or costs/tables is touched.
"""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from costs import cost_model as cm

PRICING = cm.load_pricing()
# One run, tokens chosen so the arithmetic is easy to follow.
TOK = {"input_tokens": 1000, "cache_write_tokens": 2000, "cache_read_tokens": 10000, "output_tokens": 500}


def run(model="claude-opus-5-5", backend="claude_code", **kw):
    return {"model": model, "backend": backend, "prompt_version": "v1", "profile_id": "maya_oil_gas",
            "date": "2026-12-10", **TOK, **kw}


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.logs = self.tmp / "runs.jsonl"
        self.results = self.tmp / "results"
        self.results.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def write_logs(self, rows, extra_lines=()):
        self.logs.write_text("\n".join([json.dumps(r) for r in rows] + list(extra_lines)) + "\n", encoding="utf-8")


class PricingFile(unittest.TestCase):
    def test_prices_match_the_page_read_on_2026_12_14(self):
        # https://platform.claude.com/docs/en/about-claude/pricing; a change here must be a deliberate re-check.
        want = {"claude-opus-5-5": (4, 5, 8, 0.20, 20), "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
                "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50)}
        for m, prices in want.items():
            self.assertEqual(tuple(PRICING["models"][m][k] for k in cm.PRICE_FIELDS), prices, m)
        lp = PRICING["models"]["claude-haiku-5-5"]["long_prompt"]
        self.assertEqual((lp["threshold_tokens"],) + tuple(lp[k] for k in cm.PRICE_FIELDS), (100000, 0.5, 0.625, 1.0, 0.05, 2.5))

    def test_d12_values(self):
        d = PRICING["today_d12"]
        self.assertEqual((d["minutes_per_morning"], d["loaded_usd_per_hour"], d["mornings_per_month"],
                          d["terminal_usd_per_month"]), (45, 120, 22, 2500))

    def test_missing_price_is_an_error_not_a_zero(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "p.yaml"
            p.write_text("models:\n  claude-opus-5-5:\n    input: 4\n    output: 20\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                cm.load_pricing(p)


class ListPrice(unittest.TestCase):
    def test_opus(self):
        # 1000×4 + 2000×5 + 10000×0.20 + 500×20 = 26,000 → $0.026
        self.assertAlmostEqual(cm.list_price(run(), PRICING)["usd"], 0.026, places=12)

    def test_sonnet(self):
        # 1000×2 + 2000×2.5 + 10000×0.10 + 500×10 = 13,000 → $0.013
        self.assertAlmostEqual(cm.list_price(run("claude-sonnet-5-5"), PRICING)["usd"], 0.013, places=12)

    def test_haiku_short_prompt(self):
        # 1000×0.10 + 2000×0.125 + 10000×0.01 + 500×0.50 = 700 → $0.0007
        p = cm.list_price(run("claude-haiku-5-5"), PRICING)
        self.assertAlmostEqual(p["usd"], 0.0007, places=12)
        self.assertEqual(p["tier"], "standard")

    def test_haiku_long_prompt_tier_starts_above_100k(self):
        at = {"input_tokens": 100000, "output_tokens": 0}
        over = {"input_tokens": 100000, "cache_read_tokens": 1, "output_tokens": 0}   # prompt = 100,001
        p_at = cm.list_price({"model": "claude-haiku-5-5", **at}, PRICING)
        p_over = cm.list_price({"model": "claude-haiku-5-5", **over}, PRICING)
        self.assertEqual(p_at["tier"], "standard")
        self.assertAlmostEqual(p_at["usd"], 0.01, places=12)                      # 100,000 × 0.10
        self.assertEqual(p_over["tier"], "long_prompt")
        self.assertAlmostEqual(p_over["usd"], (100000 * 0.5 + 1 * 0.05) / 1e6, places=12)

    def test_long_prompt_tier_counts_cache_writes(self):
        r = {"model": "claude-haiku-5-5", "input_tokens": 50000, "cache_write_tokens": 50001, "output_tokens": 0}
        self.assertEqual(cm.list_price(r, PRICING)["tier"], "long_prompt")

    def test_opus_has_no_long_prompt_tier(self):
        r = {"model": "claude-opus-5-5", "input_tokens": 500000, "output_tokens": 0}
        self.assertAlmostEqual(cm.list_price(r, PRICING)["usd"], 2.0, places=12)  # 500,000 × 4

    def test_cache_write_ttl(self):
        r = {"model": "claude-opus-5-5", "input_tokens": 0, "cache_write_tokens": 1000, "output_tokens": 0}
        self.assertAlmostEqual(cm.list_price(r, PRICING)["usd"], 0.005, places=12)                       # default 5m
        self.assertAlmostEqual(cm.list_price({**r, "cache_ttl": "1h"}, PRICING)["usd"], 0.008, places=12)

    def test_missing_optional_token_fields_count_as_zero(self):
        r = {"model": "claude-opus-5-5", "input_tokens": 1000, "output_tokens": 1000, "cache_read_tokens": None}
        self.assertAlmostEqual(cm.list_price(r, PRICING)["usd"], 0.024, places=12)                       # 4,000 + 20,000

    def test_unknown_model_is_not_priced(self):
        self.assertIsNone(cm.list_price(run("gpt-something"), PRICING))

    def test_model_name_normalization(self):
        for name in ("anthropic/claude-opus-5.5", "claude-opus-5-5", "Claude-Opus-5.5", " anthropic/Claude-Opus-5-5 "):
            self.assertEqual(cm.normalize_model(name), "claude-opus-5-5", name)
        self.assertIsNone(cm.normalize_model(None))
        self.assertAlmostEqual(cm.list_price(run("anthropic/claude-sonnet-5.5"), PRICING)["usd"], 0.013, places=12)

    def test_prompt_tokens(self):
        self.assertEqual(cm.prompt_tokens(run()), 13000)


class Logs(TmpCase):
    def test_missing_log_file_is_reported(self):
        runs, problems = cm.load_runs(self.logs)
        self.assertEqual(runs, [])
        self.assertTrue(problems)

    def test_bad_lines_are_reported_not_dropped_silently(self):
        self.write_logs([run()], ["not json", json.dumps({"model": "claude-opus-5-5", "input_tokens": 1}), ""])
        runs, problems = cm.load_runs(self.logs)
        self.assertEqual(len(runs), 1)
        self.assertEqual(len(problems), 2)
        self.assertIn("line 2", problems[0])
        self.assertIn("output_tokens", problems[1])

    def test_summary_groups_by_backend_model_and_prompt(self):
        self.write_logs([run(cost_usd=0.026, cost_source="claude_code_list_price_estimate"),
                         run(input_tokens=3000, cost_usd=0.034, cost_source="claude_code_list_price_estimate"),
                         run("anthropic/claude-opus-5.5", "openrouter", cost_usd=0.03, cost_source="openrouter_billed"),
                         run(prompt_version="v2")])
        runs, _ = cm.load_runs(self.logs)
        g = {(r["backend"], r["model"], r["prompt_version"]): r for r in cm.summarize_runs(runs, PRICING)}
        self.assertEqual(set(g), {("claude_code", "claude-opus-5-5", "v1"), ("claude_code", "claude-opus-5-5", "v2"),
                                  ("openrouter", "claude-opus-5-5", "v1")})
        cc = g[("claude_code", "claude-opus-5-5", "v1")]
        self.assertEqual(cc["runs"], 2)
        self.assertEqual(cc["prompt_tokens"], {"mean": 14000, "min": 13000, "max": 15000})
        # second run: 3000×4 + 10,000 + 2,000 + 10,000 = 34,000 → $0.034
        self.assertAlmostEqual(cc["list_usd"]["mean"], 0.030, places=12)
        self.assertAlmostEqual(cc["list_usd"]["max"], 0.034, places=12)
        self.assertEqual(cc["logged_vs_list_apart"], 0)
        orr = g[("openrouter", "claude-opus-5-5", "v1")]
        self.assertEqual(orr["logged_vs_list_apart"], 1)          # 0.03 vs 0.026 is 15 % apart
        self.assertEqual(orr["cost_sources"], ["openrouter_billed"])
        self.assertEqual(g[("claude_code", "claude-opus-5-5", "v2")]["logged_runs"], 0)

    def test_cost_per_brief_uses_only_that_model(self):
        runs = [run(), run(input_tokens=3000), run("claude-sonnet-5-5")]
        self.assertAlmostEqual(cm.cost_per_brief(runs, PRICING, "claude-opus-5-5"), 0.030, places=12)
        self.assertAlmostEqual(cm.cost_per_brief(runs, PRICING, "claude-sonnet-5-5"), 0.013, places=12)
        self.assertIsNone(cm.cost_per_brief(runs, PRICING, "claude-haiku-5-5"))


def results_json(label, runs, verdicts, mode="ran the pipeline", prompt="v1"):
    """A results file in the shape tests/run_tests.py writes (write_results): settings, summary, runs, cases."""
    count = {k: sum(1 for v in verdicts if v == k) for k in ("PASS", "FAIL", "N/A", "NO KEY", "PENDING", "ERROR")}
    scored = count["PASS"] + count["FAIL"]
    models = sorted({r["model"] for r in runs.values() if r.get("model")})
    return {"label": label,
            "settings": {"label": label, "ran_at": "2026-12-17T20:00:00-05:00", "mode": mode,
                         "model": ", ".join(models), "prompt_version": prompt, "backend": "claude_code",
                         "runs": f"{len(runs)} found, 0 failed", "duration_s": 1.0},
            "summary": {**count, "cases": len(verdicts),
                        "pass_rate": round(count["PASS"] / scored, 3) if scored else None, "traps_pass": 0, "traps_fail": 0},
            "runs": runs,
            "cases": [{"case": f"T{i:02d}", "result": v, "cost_usd": 0.026} for i, v in enumerate(verdicts, 1)]}


def three_runs(model="claude-opus-5-5", cost=0.026):
    return {f"2026-12-10/{p}": {"tokens": 13500, "cost_usd": cost, "cost_source": "claude_code_list_price_estimate",
                                "model": model, "prompt_version": "v1", "backend": "claude_code"}
            for p in ("maya_oil_gas", "daniel_cre_credit", "maya_oil_gas__no-traps")}


class Results(TmpCase):
    def put(self, stem, data, run_logs=None, csv_rows=None):
        (self.results / f"{stem}.json").write_text(json.dumps(data), encoding="utf-8")
        for key, log in (run_logs or {}).items():
            d = self.results / stem / "runs" / key
            d.mkdir(parents=True, exist_ok=True)
            (d / "run_log.json").write_text(json.dumps(log), encoding="utf-8")
        if csv_rows:
            with (self.results / f"{stem}.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(csv_rows[0]))
                w.writeheader()
                w.writerows(csv_rows)

    def test_each_run_counted_once_not_per_case(self):
        # 5 cases share 3 runs of $0.026: the CSV's per-case column would add up to $0.130; the true cost is $0.078.
        verdicts = ["PASS", "PASS", "FAIL", "PASS", "N/A"]
        self.put("2026-12-17_2000_baseline", results_json("baseline", three_runs(), verdicts),
                 csv_rows=[{"case": f"T{i}", "result": v, "cost_usd": "0.026"} for i, v in enumerate(verdicts)])
        (r,) = cm.load_results(self.results, PRICING)
        self.assertEqual((r["label"], r["cases"], r["passed"], r["failed"], r["unscored"], r["runs"]),
                         ("baseline", 5, 3, 1, 1, 3))
        self.assertAlmostEqual(r["cost_usd"], 0.078, places=12)
        self.assertEqual(r["pass_rate"], 0.75)                                         # 3 / (3 + 1), N/A not scored
        summary, tables = cm.build(self.logs, self.results)
        row = summary["cost_per_correct"][0]
        self.assertAlmostEqual(row["per_correct"], 0.026, places=12)                   # $0.078 ÷ 3 PASS
        self.assertTrue(row["cost_basis"].startswith("logged"))
        self.assertIn("$0.0260", tables["cost_per_correct_answer.md"])

    def test_runs_are_repriced_at_list_price_when_their_logs_are_saved(self):
        runs = three_runs(cost=0.03)                                                   # logged 0.03, list is 0.026
        self.put("2026-12-17_2000_baseline", results_json("baseline", runs, ["PASS", "PASS"]),
                 run_logs={k: run() for k in runs})
        (r,) = cm.load_results(self.results, PRICING)
        self.assertAlmostEqual(r["list_usd"], 0.078, places=12)
        self.assertEqual(cm.run_cost(r), (r["list_usd"], "list price"))
        summary, _ = cm.build(self.logs, self.results)
        self.assertAlmostEqual(summary["cost_per_correct"][0]["per_correct"], 0.039, places=12)   # 0.078 ÷ 2

    def test_one_missing_run_log_falls_back_to_logged_cost(self):
        runs = three_runs(cost=0.03)
        first = next(iter(runs))
        self.put("2026-12-17_2000_baseline", results_json("baseline", runs, ["PASS"]), run_logs={first: run()})
        (r,) = cm.load_results(self.results, PRICING)
        self.assertIsNone(r["list_usd"])
        self.assertAlmostEqual(cm.run_cost(r)[0], 0.09, places=12)

    def test_missing_logged_cost_gives_no_cost(self):
        runs = three_runs()
        runs[next(iter(runs))]["cost_usd"] = None
        self.put("2026-12-17_2000_x", results_json("x", runs, ["PASS"]))
        summary, _ = cm.build(self.logs, self.results)
        self.assertIsNone(summary["cost_per_correct"][0]["per_correct"])

    def test_zero_pass_gives_no_cost_per_correct(self):
        self.put("2026-12-17_2000_x", results_json("x", three_runs(), ["FAIL", "ERROR"]))
        summary, _ = cm.build(self.logs, self.results)
        self.assertIsNone(summary["cost_per_correct"][0]["per_correct"])

    def test_model_comes_from_the_runs(self):
        self.put("2026-12-17_2000_h", results_json("h", three_runs("anthropic/claude-haiku-5.5"), ["PASS"]))
        mixed = {**three_runs(), "2026-12-11/maya_oil_gas": {**three_runs()["2026-12-10/maya_oil_gas"],
                                                            "model": "claude-sonnet-5-5"}}
        self.put("2026-12-17_2001_mixed", results_json("mixed", mixed, ["PASS"]))
        by = {r["label"]: r for r in cm.load_results(self.results, PRICING)}
        self.assertEqual(by["h"]["model"], "claude-haiku-5-5")
        self.assertIsNone(by["mixed"]["model"])
        self.assertEqual(by["mixed"]["models"], ["claude-opus-5-5", "claude-sonnet-5-5"])

    def test_other_files_are_ignored(self):
        (self.results / "notes.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
        (self.results / "list.json").write_text("[1, 2]", encoding="utf-8")
        (self.results / "bad.json").write_text("{not json", encoding="utf-8")
        (self.results / "2026-12-17_x.csv").write_text("case,result,cost_usd\nT1,PASS,9\n", encoding="utf-8")
        self.assertEqual(cm.load_results(self.results, PRICING), [])

    def test_model_choice_uses_latest_real_run_per_model(self):
        self.put("2026-12-17_2000_opus", results_json("opus", three_runs(), ["PASS", "FAIL"]))
        self.put("2026-12-17_2100_opus2", results_json("opus2", three_runs(), ["PASS", "PASS"]))
        self.put("2026-12-17_2200_rescore", results_json("rescore", three_runs(), ["FAIL", "FAIL"],
                                                         mode="scored saved runs in tests/results/x/runs"))
        self.put("2026-12-17_2000_haiku", results_json("haiku", three_runs("claude-haiku-5-5", 0.0007),
                                                       ["PASS", "FAIL", "FAIL", "PASS"]))
        rows = {r["model"]: r for r in cm.model_choice([run()], cm.load_results(self.results, PRICING), PRICING)}
        opus = rows["claude-opus-5-5"]
        self.assertEqual((opus["test_run"], opus["pass_rate"]), ("tests/results/2026-12-17_2100_opus2.json", 1.0))
        self.assertAlmostEqual(opus["cost_per_correct"], 0.039, places=12)              # 0.078 ÷ 2
        self.assertAlmostEqual(opus["cost_per_brief"], 0.026, places=12)
        haiku = rows["claude-haiku-5-5"]
        self.assertEqual(haiku["pass_rate"], 0.5)
        self.assertAlmostEqual(haiku["cost_per_correct"], 0.00105, places=12)           # 0.0021 ÷ 2
        self.assertIsNone(rows["claude-sonnet-5-5"]["pass_rate"])

    def test_reads_what_the_real_test_runner_writes(self):
        try:
            from tests import run_tests as rt
        except (Exception, SystemExit):                                                 # noqa: BLE001  stub on old main
            self.skipTest("tests/run_tests.py is not on this branch")
        if not hasattr(rt, "write_results"):
            self.skipTest("tests/run_tests.py has no write_results")
        rows = [{"case": f"T{i:02d}", "title": "t", "tested": "t", "expected": "e", "got": "g", "result": v,
                 "designed_to_fail": False, "tokens": 13500, "cost_usd": 0.026}
                for i, v in enumerate([rt.PASS, rt.PASS, rt.FAIL, rt.NA], 1)]
        settings = {"label": "baseline", "ran_at": "2026-12-17T20:00:00-05:00", "mode": "ran the pipeline",
                    "model": "claude-opus-5-5", "prompt_version": "v1", "backend": "claude_code"}
        old = rt.RESULTS
        rt.RESULTS = self.results
        try:
            rt.write_results(rows, "baseline", settings, three_runs(), "2026-12-17_2000")
        finally:
            rt.RESULTS = old
        (r,) = cm.load_results(self.results, PRICING)
        self.assertEqual((r["model"], r["passed"], r["failed"], r["unscored"], r["runs"]),
                         ("claude-opus-5-5", 2, 1, 1, 3))
        self.assertAlmostEqual(r["cost_usd"], 0.078, places=12)


class Arithmetic(unittest.TestCase):
    def test_today_d12(self):
        t = cm.today_cost(PRICING["today_d12"])
        self.assertEqual((t["usd_per_minute"], t["labor_usd_per_morning"], t["labor_usd_per_month"],
                          t["total_usd_per_month"]), (2.0, 90.0, 1980.0, 4480.0))

    def test_today_range(self):
        lo, hi = cm.today_range({**PRICING["today_d12"], "minutes_range": [30, 45]})
        self.assertEqual((lo["minutes"], lo["labor_usd_per_morning"], lo["labor_usd_per_month"],
                          lo["total_usd_per_month"]), (30, 60.0, 1320.0, 3820.0))
        self.assertEqual((hi["labor_usd_per_month"], hi["total_usd_per_month"]), (1980.0, 4480.0))
        self.assertEqual(cm.today_range({**PRICING["today_d12"], "minutes_range": None}), [])

    def test_vs_today(self):
        v = cm.vs_today(0.026, PRICING["today_d12"])
        self.assertAlmostEqual(v["ai_usd_per_month"], 0.572, places=12)                  # 0.026 × 22
        self.assertAlmostEqual(v["breakeven_minutes_saved_per_morning"], 0.013, places=12)  # 0.026 ÷ $2/min
        self.assertIsNone(cm.vs_today(None, PRICING["today_d12"])["breakeven_minutes_saved_per_morning"])

    def test_scale(self):
        s = cm.scale(0.026, [100, 10000])
        self.assertAlmostEqual(s[0]["usd_per_month"], 2.6, places=12)
        self.assertAlmostEqual(s[1]["usd_per_month"], 260.0, places=9)
        self.assertEqual([x["usd_per_month"] for x in cm.scale(None, [100])], [None])

    def test_launch_bill_adds_data_costs(self):
        import copy
        p = copy.deepcopy(PRICING)
        p["data"]["fred"]["usd_per_month"] = 5          # made-up price, only to check data cost is added
        class_, _ = cm.launch_bill(0.026, p)
        self.assertAlmostEqual(class_["total_usd"], 1.144 + 5, places=12)

    def test_launch_bill(self):
        class_, firm = cm.launch_bill(0.026, PRICING)
        self.assertEqual(class_["briefs_per_month"], 44)
        self.assertAlmostEqual(class_["total_usd"], 1.144, places=12)                   # 44 × 0.026, data + hosting free
        self.assertIsNone(firm["total_usd"])                                            # hosting not priced
        self.assertAlmostEqual(firm["api_plus_data_usd"], 260 + 49.99, places=9)
        self.assertTrue(all(b["api_usd"] is None and b["total_usd"] is None for b in cm.launch_bill(None, PRICING)))


class Tables(TmpCase):
    def test_no_runs_means_pending_never_a_number(self):
        summary, tables = cm.build(self.logs, self.results)
        self.assertIsNone(summary["cost_per_brief_default"])
        for name in ("tokens_per_brief.md", "cost_per_brief.md", "cost_per_correct_answer.md", "scale.md", "model_choice.md"):
            self.assertIn("PENDING", tables[name], name)
            self.assertNotIn("$", tables[name].replace("`", ""), name)   # no dollar figure without runs
        self.assertIn("PENDING", tables["launch_bill.md"])
        self.assertIn("$4,480.00", tables["vs_today.md"])                # D12 needs no run
        self.assertIn("| 30 min | $60.00 | $1,320.00 | $3,820.00 |", tables["vs_today.md"])  # Leo's 30-45 min range

    def test_tables_from_runs(self):
        self.write_logs([run(), run(input_tokens=3000)])
        summary, tables = cm.build(self.logs, self.results)
        self.assertIn("| 10,000 | $300.00 |", tables["scale.md"])          # 0.030 × 10,000
        self.assertIn("| 100 | $3.00 |", tables["scale.md"])
        self.assertIn("**0.015 minutes**", tables["vs_today.md"])        # $0.030 ÷ $2 per minute
        self.assertIn("13,000", tables["tokens_per_brief.md"])

    def test_build_is_deterministic_and_writes(self):
        self.write_logs([run(), run("claude-sonnet-5-5", "openrouter", cost_usd=0.013)])
        a = cm.build(self.logs, self.results)
        b = cm.build(self.logs, self.results)
        self.assertEqual(a, b)
        out = self.tmp / "tables"
        paths = cm.write(*a, out=out)
        self.assertEqual(len(paths), len(a[1]) + 1)
        self.assertEqual(json.loads((out / "summary.json").read_text())["inputs"]["runs"], 2)

    def test_cli_check_writes_nothing(self):
        out = self.tmp / "tables"
        self.assertEqual(cm.main(["--logs", str(self.logs), "--results", str(self.results), "--out", str(out), "--check"]), 0)
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
