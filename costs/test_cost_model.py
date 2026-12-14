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

    def write_results(self, name, rows):
        with (self.results / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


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


class Results(TmpCase):
    def test_cost_per_correct_answer(self):
        self.write_results("2026-12-16_baseline.csv", [
            {"case_id": f"c{i}", "pass/fail": v, "tokens": 100, "cost": "0.1", "model": "anthropic/claude-opus-5.5"}
            for i, v in enumerate(["pass", "pass", "fail", "PASS"])])
        (r,) = cm.load_results(self.results)
        self.assertEqual((r["cases"], r["passed"], r["unscored"], r["model"], r["label"]),
                         (4, 3, 0, "claude-opus-5-5", "baseline"))
        self.assertAlmostEqual(r["cost_usd"], 0.4, places=12)
        summary, _ = cm.build(self.logs, self.results)
        self.assertAlmostEqual(summary["cost_per_correct"][0]["per_correct"], 0.4 / 3, places=12)

    def test_missing_cost_gives_no_cost_per_correct(self):
        self.write_results("2026-12-16_x.csv", [{"case_id": "a", "pass/fail": "pass", "cost": ""},
                                                {"case_id": "b", "pass/fail": "pass", "cost": "0.2"}])
        (r,) = cm.load_results(self.results)
        self.assertIsNone(r["cost_usd"])
        summary, _ = cm.build(self.logs, self.results)
        self.assertIsNone(summary["cost_per_correct"][0]["per_correct"])

    def test_zero_passed_gives_no_cost_per_correct(self):
        self.write_results("2026-12-16_x.csv", [{"case_id": "a", "pass/fail": "fail", "cost": "0.2"}])
        summary, _ = cm.build(self.logs, self.results)
        self.assertIsNone(summary["cost_per_correct"][0]["per_correct"])

    def test_unrecognized_verdict_is_unscored(self):
        self.write_results("2026-12-16_x.csv", [{"case_id": "a", "result": "maybe", "cost": "0.2"}])
        (r,) = cm.load_results(self.results)
        self.assertEqual((r["passed"], r["unscored"]), (0, 1))

    def test_csv_without_pass_column_is_ignored(self):
        self.write_results("2026-12-16_other.csv", [{"a": 1}])
        self.assertEqual(cm.load_results(self.results), [])

    def test_model_choice(self):
        for m, verdicts in (("claude-opus-5-5", ["pass", "pass"]), ("claude-haiku-5-5", ["pass", "fail"])):
            self.write_results(f"2026-12-16_{m}.csv", [{"case_id": str(i), "pass/fail": v, "cost": "0.05", "model": m}
                                                       for i, v in enumerate(verdicts)])
        rows = {r["model"]: r for r in cm.model_choice([run()], cm.load_results(self.results), PRICING)}
        self.assertEqual(rows["claude-opus-5-5"]["pass_rate"], 1.0)
        self.assertAlmostEqual(rows["claude-opus-5-5"]["cost_per_correct"], 0.05, places=12)
        self.assertAlmostEqual(rows["claude-opus-5-5"]["cost_per_brief"], 0.026, places=12)
        self.assertEqual(rows["claude-haiku-5-5"]["pass_rate"], 0.5)
        self.assertAlmostEqual(rows["claude-haiku-5-5"]["cost_per_correct"], 0.1, places=12)
        self.assertIsNone(rows["claude-sonnet-5-5"]["pass_rate"])


class Arithmetic(unittest.TestCase):
    def test_today_d12(self):
        t = cm.today_cost(PRICING["today_d12"])
        self.assertEqual((t["usd_per_minute"], t["labor_usd_per_morning"], t["labor_usd_per_month"],
                          t["total_usd_per_month"]), (2.0, 90.0, 1980.0, 4480.0))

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
