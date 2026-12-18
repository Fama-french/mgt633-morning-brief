"""Cost model (Issue #16, report section 4). Owner: Karl.

    python -m costs.cost_model            # reads the real logs + results, writes costs/tables/
    python -m costs.cost_model --check    # prints the tables, writes nothing

Inputs (nothing is estimated or typed in by hand):
  costs/logs/runs.jsonl   one line per real run (Contract 5), appended by pipeline/run_morning.py
  costs/pricing.yaml      list prices with their source and date, D12 (today's cost), data-plan prices
  tests/results/*.json    scored test runs (tests/run_tests.py): PASS/FAIL counts, each model run once

Outputs (costs/tables/): tokens_per_brief, cost_per_brief, cost_per_correct_answer, scale, vs_today,
model_choice, data_costs, launch_bill (.md, for the report) and summary.json (every number, for checking).

Rules:
  - Token counts come only from run logs. Each run is re-priced from its tokens at list price, so both backends
    compare like for like, and shown next to the cost the run itself logged (OpenRouter's bill, or Claude Code's
    list-price estimate).
  - A metric with no data says PENDING and which run would fill it. It is never filled with a guess.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from statistics import mean

import yaml

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "costs" / "logs" / "runs.jsonl"
PRICING = ROOT / "costs" / "pricing.yaml"
RESULTS = ROOT / "tests" / "results"
TABLES = ROOT / "costs" / "tables"
DEFAULT_MODEL = "claude-opus-5-5"            # D8: default model
MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
PRICE_FIELDS = ("input", "cache_write_5m", "cache_write_1h", "cache_read", "output")
LOGGED_VS_LIST_TOLERANCE = 0.05              # count runs whose logged cost is > 5 % away from list price
PENDING_RUNS = ("PENDING: no real run is logged yet. Needs `python -m pipeline.run_morning --date <day> "
                "--profile all` (#12), which appends to `costs/logs/runs.jsonl`.")


# ============================================================================== inputs
def load_pricing(path: Path = PRICING) -> dict:
    p = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for m, row in p["models"].items():
        for block in (row, row.get("long_prompt") or {}):
            if block and any(block.get(k) is None for k in PRICE_FIELDS):
                raise ValueError(f"pricing.yaml: {m} is missing a price ({', '.join(PRICE_FIELDS)})")
    return p


def normalize_model(name: str | None) -> str | None:
    """'anthropic/claude-opus-5.5', 'Claude-Opus-5-5' -> 'claude-opus-5-5'."""
    if not name:
        return None
    n = str(name).strip().lower().split("/")[-1]
    return re.sub(r"(\d)\.(\d)", r"\1-\2", n)


def load_runs(path: Path = LOGS) -> tuple[list[dict], list[str]]:
    """Run logs and problems. A bad line is reported, never silently dropped."""
    runs, problems = [], []
    if not Path(path).exists():
        return runs, [f"{Path(path).name} does not exist yet"]
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"line {i}: not JSON")
            continue
        missing = [k for k in ("model", "input_tokens", "output_tokens") if r.get(k) is None]
        if missing:
            problems.append(f"line {i}: missing {', '.join(missing)}")
            continue
        runs.append(r)
    return runs, problems


def prompt_tokens(run: dict) -> int:
    """All input tokens of a run: uncached + cache reads + cache writes (Contract 5)."""
    return sum(int(run.get(k) or 0) for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens"))


def list_price(run: dict, pricing: dict) -> dict | None:
    """USD at list price for one run, or None if its model is not in pricing.yaml."""
    model = normalize_model(run.get("model"))
    row = pricing["models"].get(model)
    if row is None:
        return None
    tier = "standard"
    lp = row.get("long_prompt")
    if lp and prompt_tokens(run) > lp["threshold_tokens"]:
        row, tier = lp, "long_prompt"
    ttl = run.get("cache_ttl") or pricing.get("default_cache_write_ttl", "5m")
    usd = (int(run.get("input_tokens") or 0) * row["input"]
           + int(run.get("cache_write_tokens") or 0) * row[f"cache_write_{ttl}"]
           + int(run.get("cache_read_tokens") or 0) * row["cache_read"]
           + int(run.get("output_tokens") or 0) * row["output"]) / 1_000_000
    return {"model": model, "usd": usd, "tier": tier, "cache_ttl": ttl}


def load_results(folder: Path = RESULTS, pricing: dict | None = None) -> list[dict]:
    """One entry per scored test run: tests/results/<stamp>_<label>.json written by tests/run_tests.py.

    The JSON is read, not the CSV: in the CSV each case carries the cost of the run(s) it reads, and several cases
    share one run, so summing that column counts a run several times. The JSON's "runs" lists each model run once
    (tokens, logged cost, model, backend, prompt version). Pass rate = PASS / (PASS + FAIL), as in run_tests.
    If the run logs are saved next to the results (<stamp>_<label>/runs/<run>/run_log.json), each run is also
    re-priced at list price, so different backends compare like for like."""
    out = []
    for f in sorted(Path(folder).glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("summary"), dict) or "runs" not in data:
            continue
        s, settings, runs = data["summary"], data.get("settings") or {}, data.get("runs") or {}
        passed, failed = int(s.get("PASS") or 0), int(s.get("FAIL") or 0)
        models = sorted({normalize_model(r.get("model")) for r in runs.values() if r.get("model")})
        logged = [r.get("cost_usd") for r in runs.values()]
        list_usd = None
        if pricing is not None and runs:
            priced = []
            for key in runs:
                log_file = f.with_suffix("") / "runs" / key / "run_log.json"
                p = list_price(json.loads(log_file.read_text(encoding="utf-8")), pricing) if log_file.exists() else None
                priced.append(p["usd"] if p else None)
            list_usd = sum(priced) if all(x is not None for x in priced) else None
        out.append({
            "file": f"tests/results/{f.name}", "label": settings.get("label") or data.get("label") or f.stem,
            "model": models[0] if len(models) == 1 else None, "models": models,
            "prompt_version": settings.get("prompt_version"), "backend": settings.get("backend"),
            "mode": settings.get("mode") or "", "cases": int(s.get("cases") or 0), "passed": passed, "failed": failed,
            "unscored": int(s.get("cases") or 0) - passed - failed,
            "pass_rate": passed / (passed + failed) if passed + failed else None,
            "runs": len(runs),
            "cost_usd": sum(float(c) for c in logged) if runs and all(c is not None for c in logged) else None,
            "cost_sources": sorted({str(r.get("cost_source")) for r in runs.values() if r.get("cost_source")}),
            "list_usd": list_usd,
        })
    return out


def run_cost(r: dict) -> tuple[float | None, str]:
    """Cost of one scored test run: list price if every run log was found, else the logged cost."""
    if r.get("list_usd") is not None:
        return r["list_usd"], "list price"
    if r.get("cost_usd") is not None:
        return r["cost_usd"], "logged (" + (", ".join(r.get("cost_sources") or []) or "source not logged") + ")"
    return None, "–"


# ============================================================================== calculations
def _stats(values: list[float]) -> dict:
    return {"mean": mean(values), "min": min(values), "max": max(values)} if values else {}


def summarize_runs(runs: list[dict], pricing: dict) -> list[dict]:
    """One row per (backend, model, prompt_version): tokens and cost per brief over the real runs."""
    groups: dict[tuple, list[dict]] = {}
    for r in runs:
        key = (r.get("backend") or "?", normalize_model(r.get("model")), r.get("prompt_version") or "?")
        groups.setdefault(key, []).append(r)
    rows = []
    for (backend, model, pv), rs in sorted(groups.items(), key=lambda kv: tuple(map(str, kv[0]))):
        priced = [list_price(r, pricing) for r in rs]
        list_usd = [p["usd"] for p in priced if p]
        logged = [float(r["cost_usd"]) for r in rs if r.get("cost_usd") is not None]
        apart = sum(1 for r, p in zip(rs, priced) if p and p["usd"] > 0 and r.get("cost_usd") is not None
                    and abs(float(r["cost_usd"]) - p["usd"]) / p["usd"] > LOGGED_VS_LIST_TOLERANCE)
        rows.append({
            "backend": backend, "model": model, "prompt_version": pv, "runs": len(rs),
            "profiles": sorted({r.get("profile_id") or "?" for r in rs}),
            "dates": sorted({r.get("date") or "?" for r in rs}),
            "prompt_tokens": _stats([prompt_tokens(r) for r in rs]),
            "output_tokens": _stats([int(r.get("output_tokens") or 0) for r in rs]),
            "list_usd": _stats(list_usd) if len(list_usd) == len(rs) else {},
            "unpriced_runs": len(rs) - len(list_usd),
            "logged_usd": _stats(logged), "logged_runs": len(logged),
            "cost_sources": sorted({r.get("cost_source") or "not logged" for r in rs}),
            "long_prompt_runs": sum(1 for p in priced if p and p["tier"] == "long_prompt"),
            "logged_vs_list_apart": apart,
        })
    return rows


def cost_per_brief(runs: list[dict], pricing: dict, model: str) -> float | None:
    """Mean list-price cost of one brief for `model` over all its real runs (any backend)."""
    usd = [p["usd"] for p in (list_price(r, pricing) for r in runs) if p and p["model"] == model]
    return mean(usd) if usd else None


def scale(per_brief: float | None, volumes) -> list[dict]:
    return [{"briefs_per_month": v, "usd_per_month": None if per_brief is None else per_brief * v} for v in volumes]


def today_cost(d12: dict) -> dict:
    """D12 arithmetic only: minutes x loaded rate x mornings + terminal seat."""
    per_minute = d12["loaded_usd_per_hour"] / 60
    per_morning = d12["minutes_per_morning"] * per_minute
    labor = per_morning * d12["mornings_per_month"]
    return {"usd_per_minute": per_minute, "labor_usd_per_morning": per_morning, "labor_usd_per_month": labor,
            "terminal_usd_per_month": d12["terminal_usd_per_month"],
            "total_usd_per_month": labor + d12["terminal_usd_per_month"]}


def today_range(d12: dict) -> list[dict]:
    """Today's cost at each end of the reported minutes range (same rate, mornings and seat as D12)."""
    return [{"minutes": m, **today_cost({**d12, "minutes_per_morning": m})} for m in d12.get("minutes_range") or []]


def vs_today(per_brief: float | None, d12: dict) -> dict:
    t = today_cost(d12)
    out = {**t, "ai_usd_per_morning": per_brief, "ai_usd_per_month": None,
           "breakeven_minutes_saved_per_morning": None, "ai_share_of_today_labor": None}
    if per_brief is not None:
        out["ai_usd_per_month"] = per_brief * d12["mornings_per_month"]
        out["breakeven_minutes_saved_per_morning"] = per_brief / t["usd_per_minute"]
        out["ai_share_of_today_labor"] = per_brief / t["labor_usd_per_morning"]
    return out


def model_choice(runs: list[dict], results: list[dict], pricing: dict) -> list[dict]:
    """Per model: cost per brief from the run logs, and the pass rate of its latest scored test run that actually
    ran the pipeline on that model alone (re-scores of saved runs and mixed-model results are skipped, so no run
    is counted twice)."""
    rows = []
    for m in MODELS:
        res = [r for r in results if r["model"] == m and r["mode"].startswith("ran the pipeline")]
        latest = max(res, key=lambda r: r["file"]) if res else None
        cost, cost_basis = run_cost(latest) if latest else (None, "–")
        rows.append({"model": m, "runs_logged": sum(1 for r in runs if normalize_model(r.get("model")) == m),
                     "cost_per_brief": cost_per_brief(runs, pricing, m),
                     "test_run": latest["file"] if latest else None,
                     "prompt_version": latest["prompt_version"] if latest else None,
                     "cases": latest["cases"] if latest else 0, "passed": latest["passed"] if latest else 0,
                     "failed": latest["failed"] if latest else 0,
                     "pass_rate": latest["pass_rate"] if latest else None,
                     "suite_cost": cost, "cost_basis": cost_basis,
                     "cost_per_correct": cost / latest["passed"] if cost is not None and latest["passed"] else None})
    return rows


def launch_bill(per_brief: float | None, pricing: dict) -> list[dict]:
    v, data = pricing["volumes"], pricing["data"]
    class_data = sum(float(data[k]["usd_per_month"]) for k in ("alpha_vantage_free", "sec_edgar", "fred"))
    plans = (("Class launch", v["class_launch_briefs_per_month"], class_data, "free tiers: Alpha Vantage, EDGAR, FRED",
              0.0, "Streamlit Community Cloud, free"),
             ("Firm, 10,000 briefs/month", 10000, float(data["alpha_vantage_premium_entry"]["usd_per_month"]),
              "Alpha Vantage cheapest premium plan; EDGAR, FRED free", None, "firm's own server, not priced"))
    rows = []
    for name, briefs, data_usd, data_note, hosting, hosting_note in plans:
        api = None if per_brief is None else per_brief * briefs
        rows.append({"plan": name, "briefs_per_month": briefs, "api_usd": api, "data_usd": data_usd,
                     "data_note": data_note, "hosting_usd": hosting, "hosting_note": hosting_note,
                     "total_usd": api + data_usd + hosting if api is not None and hosting is not None else None,
                     "api_plus_data_usd": api + data_usd if api is not None else None})
    return rows


# ============================================================================== report tables
def _usd(x, digits=4) -> str:
    return "PENDING" if x is None else f"${x:,.{digits}f}"


def _n(x) -> str:
    return "PENDING" if x is None else f"{x:,.0f}"


def _span(s: dict, fmt) -> str:
    return "PENDING" if not s else f"{fmt(s['mean'])} ({fmt(s['min'])}–{fmt(s['max'])})"


def build(logs: Path = LOGS, results_dir: Path = RESULTS, pricing_path: Path = PRICING) -> tuple[dict, dict]:
    """(summary with every number, {filename: markdown table})."""
    pricing = load_pricing(pricing_path)
    runs, problems = load_runs(logs)
    results = load_results(results_dir, pricing)
    groups = summarize_runs(runs, pricing)
    per_brief = cost_per_brief(runs, pricing, DEFAULT_MODEL)
    d12 = pricing["today_d12"]
    summary = {
        "inputs": {"runs": len(runs), "log_problems": problems, "results_files": [r["file"] for r in results],
                   "pricing_checked_on": str(pricing["checked_on"]),
                   "cache_write_ttl_assumed": pricing.get("default_cache_write_ttl", "5m")},
        "by_backend_model": groups, "default_model": DEFAULT_MODEL, "cost_per_brief_default": per_brief,
        "scale": scale(per_brief, pricing["volumes"]["briefs_per_month"]),
        "vs_today": vs_today(per_brief, d12),
        "today_range": today_range(d12),
        "model_choice": model_choice(runs, results, pricing),
        "cost_per_correct": [{**{k: r[k] for k in ("file", "label", "model", "models", "prompt_version", "backend",
                                                   "mode", "cases", "passed", "failed", "unscored", "pass_rate", "runs")},
                              "cost_usd": run_cost(r)[0], "cost_basis": run_cost(r)[1],
                              "per_correct": run_cost(r)[0] / r["passed"] if run_cost(r)[0] is not None and r["passed"] else None}
                             for r in results],
        "launch_bill": launch_bill(per_brief, pricing),
    }
    src = (f"Source: `costs/logs/runs.jsonl` ({len(runs)} real run(s)); prices `costs/pricing.yaml` "
           f"(checked {pricing['checked_on']}).")
    t = {}

    lines = ["# Tokens per brief", "", src, "",
             "| Backend | Model | Prompt | Runs | Readers | Input tokens, mean (min–max) | Output tokens, mean (min–max) |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {g['backend']} | {g['model']} | {g['prompt_version']} | {g['runs']} | {', '.join(g['profiles'])} | "
              f"{_span(g['prompt_tokens'], _n)} | {_span(g['output_tokens'], _n)} |" for g in groups]
    if not groups:
        lines += ["| – | – | – | 0 | – | PENDING | PENDING |", "", PENDING_RUNS]
    lines += ["", "Input = uncached input + cache reads + cache writes (Contract 5)."]
    if problems:
        lines += ["", "Log problems: " + "; ".join(problems)]
    t["tokens_per_brief.md"] = "\n".join(lines) + "\n"

    lines = ["# Cost per brief", "", src, "",
             "| Backend | Model | Runs | List price per brief, mean (min–max) | Logged cost, mean | Logged as | Runs >5 % from list |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {g['backend']} | {g['model']} | {g['runs']} | {_span(g['list_usd'], _usd)} | "
              f"{_usd(g['logged_usd']['mean']) if g['logged_usd'] else 'not logged'} | {', '.join(g['cost_sources'])} | "
              f"{g['logged_vs_list_apart']} |" for g in groups]
    if not groups:
        lines += ["| – | – | 0 | PENDING | PENDING | – | – |", "", PENDING_RUNS]
    lines += ["", f"List price = the run's tokens × `pricing.yaml`. Assumption: cache writes are priced as "
                  f"{summary['inputs']['cache_write_ttl_assumed']} writes (the log doesn't record the duration). "
                  "`claude_code_list_price_estimate` is Claude Code's own estimate on a subscription login, not a bill; "
                  "`openrouter_billed` is what OpenRouter charged."]
    t["cost_per_brief.md"] = "\n".join(lines) + "\n"

    lines = ["# Cost per correct answer", "", "Source: scored test runs, `tests/results/*.json` (written by "
             "`tests/run_tests.py`).", "",
             "| Test run | Model | Prompt | Cases | PASS | FAIL | Not scored | Model runs | Cost of the runs | Cost basis | Cost per correct answer |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| [{r['label']}](../../{r['file']}) | {r['model'] or ', '.join(r['models'] or []) or 'not recorded'} | "
              f"{r['prompt_version'] or '–'} | {r['cases']} | {r['passed']} | {r['failed']} | {r['unscored']} | {r['runs']} | "
              f"{_usd(r['cost_usd'])} | {r['cost_basis']} | {_usd(r['per_correct'])} |" for r in summary["cost_per_correct"]]
    if not results:
        lines += ["| – | – | – | – | – | – | – | – | PENDING | – | PENDING |", "",
                  "PENDING: no scored test run yet. Needs `python -m tests.run_tests --label baseline` (#14)."]
    lines += ["", "Cost per correct answer = cost of the model runs the test run made (each run counted once) ÷ cases "
              "that PASS. Not scored = N/A, NO KEY, PENDING or ERROR. The per-case cost column in the results CSV is "
              "not added up: several cases share one run."]
    t["cost_per_correct_answer.md"] = "\n".join(lines) + "\n"

    lines = ["# Cost at scale", "", f"Default model {DEFAULT_MODEL} (D8). Cost per brief = mean list price over its "
             f"real runs: {_usd(per_brief)}. {src}", "", "| Briefs per month | API cost per month |", "|---|---|"]
    lines += [f"| {s['briefs_per_month']:,} | {_usd(s['usd_per_month'], 2)} |" for s in summary["scale"]]
    lines += ["", f"10,000 briefs/month ≈ {10000 / d12['mornings_per_month']:,.0f} analysts × "
              f"{d12['mornings_per_month']} mornings. List prices, no batch discount or extra caching."]
    if per_brief is None:
        lines += ["", PENDING_RUNS]
    t["scale.md"] = "\n".join(lines) + "\n"

    v = summary["vs_today"]
    be = v["breakeven_minutes_saved_per_morning"]
    lines = ["# Compared with today (one analyst)", "", f"Today: decision D12 (`docs/decisions.md`, signed; the terminal seat is \"~$2.5k\" there). AI cost: {src}", "",
             f"| | Per morning | Per month ({d12['mornings_per_month']} mornings) |", "|---|---|---|",
             f"| Analyst time today: {d12['minutes_per_morning']} min × ${d12['loaded_usd_per_hour']}/h | "
             f"{_usd(v['labor_usd_per_morning'], 2)} | {_usd(v['labor_usd_per_month'], 2)} |",
             f"| Terminal seat (Morning Brief doesn't replace it) | – | {_usd(v['terminal_usd_per_month'], 2)} |",
             f"| **Today, total** | – | **{_usd(v['total_usd_per_month'], 2)}** |",
             f"| Morning Brief API cost ({DEFAULT_MODEL}) | {_usd(v['ai_usd_per_morning'])} | {_usd(v['ai_usd_per_month'], 2)} |",
             ]
    rng = today_range(d12)
    if rng:
        lo, hi = rng[0], rng[-1]
        lines += ["", f"Range: {d12.get('minutes_range_source', 'reported range')}. Same rate, mornings and seat.", "",
                  "| Analyst time today | Labor per morning | Labor per month | Today, total per month |", "|---|---|---|---|"]
        lines += [f"| {r['minutes']} min | {_usd(r['labor_usd_per_morning'], 2)} | {_usd(r['labor_usd_per_month'], 2)} | "
                  f"{_usd(r['total_usd_per_month'], 2)} |" for r in (lo, hi)]
    lines += ["", f"One minute of analyst time = {_usd(v['usd_per_minute'], 2)}. Break-even: the brief pays for its API cost "
             f"if it saves **{'PENDING' if be is None else format(be, '.3f')} minutes** per morning. How many minutes it "
             "really saves is **not measured**; the analyst interview (#19) is the closest evidence."]
    t["vs_today.md"] = "\n".join(lines) + "\n"

    lines = ["# Model choice: pass rate vs cost (same snapshot)", "", src, "",
             "| Model | Real runs | List price per brief | Test run | PASS / (PASS + FAIL) | Pass rate | Cost per correct answer |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {m['model']} | {m['runs_logged']} | {_usd(m['cost_per_brief'])} | "
              f"{'[' + m['test_run'].split('/')[-1] + '](../../' + m['test_run'] + ')' if m['test_run'] else 'PENDING'} | "
              f"{str(m['passed']) + ' / ' + str(m['passed'] + m['failed']) if m['test_run'] else 'PENDING'} | "
              f"{'PENDING' if m['pass_rate'] is None else format(m['pass_rate'], '.0%')} | {_usd(m['cost_per_correct'])} |"
              for m in summary["model_choice"]]
    if any(m["pass_rate"] is None for m in summary["model_choice"]):
        lines += ["", "PENDING until the same snapshot is run and scored on each model through the OpenRouter backend "
                  "(`python -m tests.run_tests --label <model> --backend openrouter --model <model>`)."]
    lines += ["", "Pass rate = PASS / (PASS + FAIL), the latest test run that ran the pipeline on that model alone. "
              "Compare models only on runs with the same cases and prompt version (shown in each results file)."]
    t["model_choice.md"] = "\n".join(lines) + "\n"

    data = pricing["data"]
    lines = ["# Data costs", "", f"Source: `costs/pricing.yaml` (checked {pricing['checked_on']}).", "",
             "| Source | USD per month | Limit | Where checked |", "|---|---|---|---|"]
    for k, label in (("alpha_vantage_free", "Alpha Vantage, free tier (what we use)"),
                     ("alpha_vantage_premium_entry", "Alpha Vantage, cheapest premium plan"),
                     ("sec_edgar", "SEC EDGAR"), ("fred", "FRED (St. Louis Fed)")):
        lines.append(f"| {label} | {_usd(float(data[k]['usd_per_month']), 2)} | {data[k].get('limit', '–')} | {data[k]['source']} |")
    lines += ["", "The free tier's 25 requests a day is why snapshots are cached and fetched in batches; "
              "a firm running every morning needs a premium plan."]
    t["data_costs.md"] = "\n".join(lines) + "\n"

    lines = ["# Monthly bill for the launch plan", "", f"API = cost per brief ({_usd(per_brief)}, {DEFAULT_MODEL}) "
             f"× briefs. {src}", "", "| Plan | Briefs/month | API | Data | Hosting | Total |", "|---|---|---|---|---|---|"]
    for b in summary["launch_bill"]:
        if b["total_usd"] is not None:
            total = _usd(b["total_usd"], 2)
        elif b["api_plus_data_usd"] is not None:
            total = f"{_usd(b['api_plus_data_usd'], 2)} + hosting"
        else:
            total = "PENDING"
        hosting = "not priced" if b["hosting_usd"] is None else _usd(b["hosting_usd"], 2)
        lines.append(f"| {b['plan']} | {b['briefs_per_month']:,} | {_usd(b['api_usd'], 2)} | "
                     f"{_usd(b['data_usd'], 2)} ({b['data_note']}) | {hosting} ({b['hosting_note']}) | {total} |")
    lines += ["", f"Class launch: {pricing['volumes']['class_launch_note']}."]
    if per_brief is None:
        lines += ["", PENDING_RUNS]
    t["launch_bill.md"] = "\n".join(lines) + "\n"
    return summary, t


def write(summary: dict, tables: dict, out: Path = TABLES) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, text in tables.items():
        (out / name).write_text(text, encoding="utf-8")
        paths.append(out / name)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return paths + [out / "summary.json"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Cost tables for report section 4 (Issue #16).")
    ap.add_argument("--logs", type=Path, default=LOGS)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--pricing", type=Path, default=PRICING)
    ap.add_argument("--out", type=Path, default=TABLES)
    ap.add_argument("--check", action="store_true", help="print the tables, write nothing")
    args = ap.parse_args(argv)
    summary, tables = build(args.logs, args.results, args.pricing)
    if args.check:
        for name, text in tables.items():
            print(f"===== {name}\n{text}")
    else:
        for p in write(summary, tables, args.out):
            print("wrote", p.relative_to(ROOT) if p.is_relative_to(ROOT) else p)
    print(f"{summary['inputs']['runs']} run(s), {len(summary['inputs']['results_files'])} scored test run(s); "
          f"cost per brief ({DEFAULT_MODEL}): {_usd(summary['cost_per_brief_default'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
