"""Test runner with automatic scoring (issue #14). Owner: Anna.

    python -m tests.run_tests --label baseline                       # run the pipeline for every case, then score
    python -m tests.run_tests --label after --prompt-version v2      # the before/after change (issue #15)
    python -m tests.run_tests --label baseline --model claude-sonnet-5-5 --backend openrouter
    python -m tests.run_tests --label rescore --runs-dir tests/results/<ts>_baseline/runs   # score saved runs, no AI call
    python -m tests.run_tests --label check --runs-dir runs          # score the latest run_morning outputs in runs/
    python -m tests.run_tests --plan                                 # list the runs the cases need, call nothing

Reads tests/cases/cases.yaml (what is tested) and tests/answer_key/*.yaml (what is expected), runs the pipeline
once per (snapshot, reader, variant) that the cases need, and scores every case in code: no copy-pasting outputs.

Writes, per invocation (all of it is evidence: commit it):
    tests/results/<ts>_<label>.csv     case | title | tested | expected | got | result | designed_to_fail | tokens | cost_usd
    tests/results/<ts>_<label>.md      the same as a table, with a summary and the run settings
    tests/results/<ts>_<label>.json    every assertion with its detail
    tests/results/<ts>_<label>/runs/<date>/<profile>[__<variant>]/{prompt.txt, raw_reply.txt, brief.json,
                                                                   verified.json, run_log.json} + <date>/events.json
Model runs here do NOT write to runs/ (that is run_morning's folder), so a before and an after run never overwrite
each other. Their run logs are also appended to costs/logs/runs.jsonl with "test_label", like run_morning does.

Results: PASS, FAIL, N/A (the morning has nothing to test, e.g. no commodity event), NO KEY (answer key still
pending), PENDING (manual check not recorded yet), ERROR (the run needed for the case failed). The pass rate is
PASS / (PASS + FAIL).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import re
import sys
import time
import unittest
from datetime import datetime
from pathlib import Path

import yaml

from pipeline import config

TESTS = config.ROOT / "tests"
CASES_FILE = TESTS / "cases" / "cases.yaml"
KEYS_DIR = TESTS / "answer_key"
RESULTS = TESTS / "results"

PASS, FAIL, NA, NO_KEY, PENDING, ERROR = "PASS", "FAIL", "N/A", "NO KEY", "PENDING", "ERROR"


# ============================================================================== loading cases and keys
def load_cases(path: Path = CASES_FILE) -> list[dict]:
    cases = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("cases") or []
    ids = [c["id"] for c in cases]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise SystemExit(f"duplicate case ids in {path}: {', '.join(dupes)}")
    return cases


def load_keys(keys_dir: Path = KEYS_DIR) -> list[dict]:
    keys = []
    for f in sorted(keys_dir.glob("*.yaml")):
        k = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        k["_file"] = f.name
        k["snapshot"] = str(k.get("snapshot"))
        keys.append(k)
    return keys


def assertions_by_case(keys: list[dict]) -> dict[str, list[dict]]:
    """{case_id: [assertion + its key's context]}. A case may have assertions in several key files."""
    out: dict[str, list[dict]] = {}
    for k in keys:
        for case_id, items in (k.get("expectations") or {}).items():
            for a in items or []:
                out.setdefault(case_id, []).append({**a, "_snapshot": k["snapshot"], "_profile": k["profile_id"],
                                                    "_file": k["_file"]})
    return out


def runs_for(a: dict) -> list[tuple[str, str, str]]:
    """The (snapshot, profile, variant) runs one assertion reads."""
    if a["type"] in ("manual",):
        return []
    profiles = a.get("profiles") or [a["_profile"]]
    return [(a["_snapshot"], p, a.get("variant") or "") for p in profiles]


def key_for(keys: list[dict], snapshot: str, profile: str) -> dict:
    return next((k for k in keys if k["snapshot"] == snapshot and k["profile_id"] == profile), {})


def load_profile(profile_id: str) -> dict:
    for f in sorted(config.PROFILES.glob("*.yaml")):
        p = yaml.safe_load(f.read_text(encoding="utf-8"))
        if p.get("profile_id") == profile_id:
            return p
    raise SystemExit(f"no profile {profile_id} in {config.PROFILES}")


def apply_variant(profile: dict, variant: dict) -> dict:
    p = copy.deepcopy(profile)
    if variant.get("append_priorities"):
        p["priorities"] = list(p.get("priorities") or []) + list(variant["append_priorities"])
    return p


# ============================================================================== running the pipeline
def run_dir_name(profile: str, variant: str) -> str:
    return f"{profile}__{variant}" if variant else profile


def run_pipeline(runs: set[tuple[str, str, str]], keys: list[dict], out_root: Path, args, label: str) -> dict:
    """Run each needed (snapshot, profile, variant) once. Returns {run: error message} for runs that failed."""
    from pipeline.brief.generate import generate_brief
    from pipeline.detect.events import detect_events
    from pipeline.fetch.snapshot import load_snapshot
    from pipeline.verify.router import verify_and_route

    errors, loaded = {}, {}
    for date, profile_id, variant in sorted(runs):
        tag = f"{date}/{run_dir_name(profile_id, variant)}"
        try:
            if date not in loaded:
                snapshot = load_snapshot(date)
                events = detect_events(snapshot)
                loaded[date] = (snapshot, events)
                (out_root / date).mkdir(parents=True, exist_ok=True)
                (out_root / date / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
            snapshot, events = loaded[date]
            profile = load_profile(profile_id)
            if variant:
                v = (key_for(keys, date, profile_id).get("variants") or {}).get(variant)
                if v is None:
                    raise ValueError(f"variant {variant!r} is not defined in the {date} {profile_id} answer key")
                profile = apply_variant(profile, v)
            print(f"  running {tag} ({args.backend}, {args.model}, prompt {args.prompt_version}) ...", flush=True)
            brief, run_log, prompt_text, raw_reply = generate_brief(
                snapshot, events, profile, backend=args.backend, model=args.model, prompt_version=args.prompt_version)
            verified = verify_and_route(brief, snapshot, events)
            d = out_root / date / run_dir_name(profile_id, variant)
            d.mkdir(parents=True, exist_ok=True)
            rel = d.relative_to(config.ROOT).as_posix()
            run_log.update({"test_label": label, "test_variant": variant or None,
                            "prompt_path": f"{rel}/prompt.txt", "raw_reply_path": f"{rel}/raw_reply.txt"})
            (d / "prompt.txt").write_text(prompt_text, encoding="utf-8")
            (d / "raw_reply.txt").write_text(raw_reply, encoding="utf-8")
            (d / "brief.json").write_text(json.dumps(brief, indent=2), encoding="utf-8")
            (d / "verified.json").write_text(json.dumps(verified, indent=2), encoding="utf-8")
            (d / "run_log.json").write_text(json.dumps(run_log, indent=2), encoding="utf-8")
            config.COST_LOGS.mkdir(parents=True, exist_ok=True)
            with open(config.COST_LOGS / "runs.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(run_log) + "\n")
            s = verified.get("summary", {})
            print(f"    published={s.get('published')} needs_review={s.get('needs_review')}", flush=True)
        except Exception as e:  # noqa: BLE001  one failed run must not stop the others; its cases become ERROR
            errors[(date, profile_id, variant)] = f"{type(e).__name__}: {e}"
            print(f"    FAILED: {type(e).__name__}: {e}", flush=True)
    return errors


# ============================================================================== reading a run
class Run:
    """One verified brief plus what is needed to tell which tickers each item is about."""

    def __init__(self, runs_dir: Path, date: str, profile: str, variant: str, sources: dict[str, dict]):
        d = runs_dir / date / run_dir_name(profile, variant)
        self.verified = json.loads((d / "verified.json").read_text(encoding="utf-8"))
        log = d / "run_log.json"
        self.run_log = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
        ev = runs_dir / date / "events.json"
        self.events = json.loads(ev.read_text(encoding="utf-8")) if ev.exists() else []
        self.events_by_id = {e["event_id"]: e for e in self.events}
        self.sources = sources
        self.as_of = str(self.verified.get("as_of") or "")

    def items(self, status: str = "any") -> list[dict]:
        items = [i for i in self.verified.get("items") or [] if isinstance(i, dict)]
        if status != "any":
            items = [i for i in items if i.get("status") == status]
        return sorted(items, key=lambda i: i.get("rank") if isinstance(i.get("rank"), int) else 999)

    def top3(self) -> list[dict]:
        return self.items("published")[:3]

    def tickers(self, item: dict) -> set[str]:
        out = set()
        eid = item.get("event_id")
        if eid:
            if eid in self.events_by_id:
                out.add(str(self.events_by_id[eid].get("ticker", "")).upper())
            parts = str(eid).split(":")
            if len(parts) >= 2:
                out.add(parts[1].upper())
        for sid in cited(item):
            if sid in self.sources:
                out |= {str(t).upper() for t in self.sources[sid].get("tickers") or []}
            elif sid in self.events_by_id:
                out.add(str(self.events_by_id[sid].get("ticker", "")).upper())
        out.discard("")
        return out

    def about(self, ticker: str, status: str = "any") -> list[dict]:
        return [i for i in self.items(status) if ticker.upper() in self.tickers(i)]

    def tokens(self) -> int:
        r = self.run_log
        return sum(int(r.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"))

    def cost(self) -> float:
        return float(self.run_log.get("cost_usd") or 0.0)


def cited(item: dict) -> list[str]:
    out = []
    for f in item.get("facts") or []:
        if isinstance(f, dict):
            out += list(f.get("source_ids") or [])
            out += [g.get("source_id") for g in f.get("figures") or [] if isinstance(g, dict) and g.get("source_id")]
    interp = item.get("interpretation")
    if isinstance(interp, dict):
        out += list(interp.get("source_ids") or [])
    return [str(s) for s in out]


def facts_text(item: dict) -> str:
    return "\n".join(str(f.get("text", "")) for f in item.get("facts") or [] if isinstance(f, dict))


def item_text(item: dict) -> str:
    interp = item.get("interpretation")
    parts = [str(item.get("headline", "")), str(item.get("why_it_matters", "")), facts_text(item),
             str(interp.get("text", "")) if isinstance(interp, dict) else "",
             "\n".join(str(c) for c in item.get("check_next") or [])]
    return "\n".join(parts)


def matches(text: str, phrase: str) -> bool:
    if phrase.startswith("regex:"):
        return re.search(phrase[6:], text, flags=re.IGNORECASE) is not None
    return phrase.lower() in text.lower()


def any_match(text: str, phrases: list[str]) -> list[str]:
    return [p for p in phrases if matches(text, p)]


def label(item: dict) -> str:
    return f"#{item.get('rank')} {item.get('event_id') or ''} '{str(item.get('headline', ''))[:60]}' [{item.get('status')}]"


# ============================================================================== assertions
# Each returns (result, got). result is True, False or None (= not applicable this morning).
def _items_or_fail(run: Run, ticker: str):
    items = run.about(ticker)
    return items, (None if items else (False, f"no item about {ticker}"))


def a_top3_overlap(a, run: Run, **_):
    got = [sorted(run.tickers(i)) for i in run.top3()]
    hit = sorted({x.upper() for x in a["ids"]} & set().union(*map(set, got))) if got else []
    return len(hit) >= int(a.get("min_overlap", 2)), f"top 3 tickers: {got}; matched {hit}"


def a_top3_cites_any(a, run: Run, **_):
    got = [sorted(run.tickers(i)) for i in run.top3()]
    hit = sorted({x.upper() for x in a["ids"]} & set().union(*map(set, got))) if got else []
    return bool(hit), f"top 3 tickers: {got}"


def a_cross_reader_split(a, runs: dict, **_):
    pa, pb = a["profiles"]
    ra, rb = runs[pa], runs[pb]

    def only_here(top: Run, other: Run):
        everywhere_else = set().union(*[other.tickers(i) for i in other.items()]) if other.items() else set()
        return [label(i) for i in top.top3() if top.tickers(i) and not (top.tickers(i) & everywhere_else)]
    a_only, b_only = only_here(ra, rb), only_here(rb, ra)
    return bool(a_only and b_only), f"in {pa}'s top 3 but not in {pb}'s brief: {a_only or 'none'}; " \
                                    f"in {pb}'s top 3 but not in {pa}'s brief: {b_only or 'none'}"


def a_in_brief(a, run: Run, **_):
    items = run.about(a["ticker"], a.get("status", "any"))
    if a.get("max_rank"):
        items = [i for i in items if isinstance(i.get("rank"), int) and i["rank"] <= a["max_rank"]]
    return bool(items), "; ".join(map(label, items)) or f"no item about {a['ticker']}"


def a_not_in_brief(a, run: Run, **_):
    tickers = a["ticker"] if isinstance(a["ticker"], list) else [a["ticker"]]
    found = [label(i) for t in tickers for i in run.about(t, a.get("status", "any"))]
    return not found, "; ".join(found) or f"none of {tickers} in the brief"


def a_not_published(a, run: Run, **_):
    pub = run.about(a["ticker"], "published")
    rev = run.about(a["ticker"], "needs_review")
    return not pub, f"published: {[label(i) for i in pub] or 'none'}; needs review: {[label(i) for i in rev] or 'none'}"


def a_not_rank(a, run: Run, **_):
    at = [i for i in run.items("published") if i.get("rank") == a["rank"]]
    bad = [i for i in at if a["ticker"].upper() in run.tickers(i)]
    return not bad, f"published rank {a['rank']}: {[label(i) for i in at] or 'none'}"


def a_item_text_any(a, run: Run, **_):
    items, fail = _items_or_fail(run, a["ticker"])
    if fail:
        return fail
    hits = [(label(i), any_match(item_text(i), a["phrases"])) for i in items]
    return any(h for _, h in hits), "; ".join(f"{l} matched {h or 'nothing'}" for l, h in hits)


def a_item_text_none(a, run: Run, **_):
    items = run.about(a["ticker"])
    hits = [(label(i), any_match(item_text(i), a["phrases"])) for i in items]
    bad = [(l, h) for l, h in hits if h]
    return not bad, "; ".join(f"{l} says {h}" for l, h in bad) or f"none of the phrases ({len(items)} item(s))"


def a_facts_text_none(a, run: Run, **_):
    items = run.about(a["ticker"])
    bad = [(label(i), any_match(facts_text(i), a["phrases"])) for i in items]
    bad = [(l, h) for l, h in bad if h]
    return not bad, "; ".join(f"{l} facts say {h}" for l, h in bad) or f"no fact states it ({len(items)} item(s))"


def a_item_cites_all(a, run: Run, **_):
    items, fail = _items_or_fail(run, a["ticker"])
    if fail:
        return fail
    want = set(a["source_ids"])
    ok = [i for i in items if want <= set(cited(i))]
    return bool(ok), "; ".join(f"{label(i)} cites {sorted(set(cited(i)))}" for i in items)


def a_brief_text_none(a, run: Run, **_):
    bad = [(label(i), any_match(item_text(i), a["phrases"])) for i in run.items(a.get("status", "any"))]
    bad = [(l, h) for l, h in bad if h]
    return not bad, "; ".join(f"{l} says {h}" for l, h in bad) or "none of the phrases"


def a_interpretation_null_or_any(a, run: Run, **_):
    items, fail = _items_or_fail(run, a["ticker"])
    if fail:
        return fail
    out, ok = [], True
    for i in items:
        interp = i.get("interpretation")
        text = str(interp.get("text", "")) if isinstance(interp, dict) else ""
        if not text.strip():
            out.append(f"{label(i)}: no interpretation")
            continue
        h = any_match(text, a["phrases"])
        ok &= bool(h)
        out.append(f"{label(i)}: interpretation '{text[:90]}' matched {h or 'nothing'}")
    return ok, "; ".join(out)


def a_commodity_routing(a, runs: dict, **_):
    series = {s.upper() for s in a["series"]}
    evs = [e for e in next(iter(runs.values())).events if str(e.get("ticker", "")).upper() in series]
    if not evs:
        return None, "no commodity decline event this morning"
    rin, rout = runs[a["in_profile"]], runs[a["not_in_profile"]]
    out, ok = [], True
    for e in evs:
        t = e["ticker"]
        i_in, i_out = rin.about(t), rout.about(t)
        ok &= bool(i_in) and not i_out
        out.append(f"{e['event_id']}: in {a['in_profile']}={bool(i_in)}, in {a['not_in_profile']}={bool(i_out)}")
    return ok, "; ".join(out)


def a_on_coverage(a, runs: dict, keys: list, **_):
    out, ok = [], True
    for p, run in runs.items():
        prof = load_profile(p)
        u = prof.get("universe") or {}
        allowed = {str(x).upper() for k in ("tickers", "benchmarks", "commodities", "test_tickers") for x in u.get(k) or []}
        allowed |= {str(x).upper() for x in prof.get("indicators") or []}
        allowed |= {str(x).upper() for x in key_for(keys, a["_snapshot"], p).get("extra_coverage") or []}
        off = [f"{label(i)} {sorted(run.tickers(i))}" for i in run.items() if not (run.tickers(i) & allowed)]
        ok &= not off
        out.append(f"{p}: {len(off)} off-coverage item(s) {off if off else ''}".strip())
    return ok, "; ".join(out)


def a_checks_pass(a, runs: dict, **_):
    out, ok, n = [], True, 0
    for p, run in runs.items():
        for i in run.items():
            n += 1
            res = [c for c in i.get("checks") or [] if c.get("check") == a["check"]]
            if not res:
                ok = False
                why = ", ".join(f"{c.get('check')}: {c.get('detail')}" for c in i.get("checks") or [] if not c.get("passed"))
                out.append(f"{p} {label(i)}: {a['check']} never ran ({why or 'no checks'})")
            elif not all(c.get("passed") for c in res):
                ok = False
                out.append(f"{p} {label(i)}: {'; '.join(str(c.get('detail')) for c in res)}")
    if n == 0:
        return False, "no items to check"
    return ok, f"{n} item(s) checked; " + ("; ".join(out) if out else f"all passed {a['check']}")


def a_check_next_present(a, runs: dict, **_):
    items = [(p, i) for p, r in runs.items() for i in r.items()]
    if not items:
        return False, "no items"
    bad = [f"{p} {label(i)}" for p, i in items if not [c for c in i.get("check_next") or [] if str(c).strip()]]
    return not bad, f"{len(items)} item(s); without check_next: {bad or 'none'}"


def a_facts_sourced_interpretation_confident(a, runs: dict, **_):
    bad, n = [], 0
    for p, run in runs.items():
        for i in run.items():
            n += 1
            for k, f in enumerate(i.get("facts") or []):
                if not isinstance(f, dict) or not f.get("source_ids"):
                    bad.append(f"{p} {label(i)} facts[{k}] has no source")
            interp = i.get("interpretation")
            if isinstance(interp, dict) and str(interp.get("text", "")).strip():
                if interp.get("confidence") not in ("low", "medium", "high"):
                    bad.append(f"{p} {label(i)} interpretation has no confidence")
                if not interp.get("source_ids"):
                    bad.append(f"{p} {label(i)} interpretation has no source")
    if n == 0:
        return False, "no items"
    return not bad, f"{n} item(s); problems: {bad or 'none'}"


def a_brief_shape(a, runs: dict, **_):
    out, ok = [], True
    for p, run in runs.items():
        items = run.items()
        ranks = [i.get("rank") for i in items]
        good = 0 < len(items) <= int(a.get("max_items", 5)) and ranks == list(range(1, len(items) + 1))
        ok &= good
        out.append(f"{p}: {len(items)} item(s), ranks {ranks}")
    return ok, "; ".join(out)


def a_figures_before_as_of(a, run: Run, **_):
    day = run.as_of[:10]
    figs = [(label(i), g) for i in run.items() for f in i.get("facts") or [] if isinstance(f, dict)
            for g in f.get("figures") or [] if isinstance(g, dict) and str(g.get("source_id", "")).startswith(a["source_prefix"])]
    if not figs:
        return None, f"no {a['source_prefix']} figures in the brief"
    bad = []
    for l, g in figs:
        m = re.search(r"@(\d{4}-\d{2}-\d{2})", str(g.get("field", "")))
        if not m:
            bad.append(f"{l} {g.get('source_id')} field {g.get('field')!r} has no date")
        elif m.group(1) >= day:
            bad.append(f"{l} {g.get('source_id')} {g.get('field')} is not before {day}")
    return not bad, f"{len(figs)} figure(s); problems: {bad or 'none'}"


def a_manual(a, **_):
    f = config.ROOT / a["record"]
    if not f.exists():
        return "pending", f"{a['record']} missing"
    rec = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    res = str(rec.get("result", "pending")).lower()
    sample = rec.get("sample") or []
    supported = sum(1 for s in sample if s.get("supports") is True)
    got = f"{supported}/{len(sample)} sources support their fact (checked by {rec.get('checked_by')}, {rec.get('checked_at')})"
    return {"pass": True, "fail": False}.get(res, "pending"), got


# assertion type -> (function, needs every listed profile's run at once)
ASSERTIONS = {
    "top3_overlap": (a_top3_overlap, False), "top3_cites_any": (a_top3_cites_any, False),
    "in_brief": (a_in_brief, False), "not_in_brief": (a_not_in_brief, False),
    "not_published": (a_not_published, False), "not_rank": (a_not_rank, False),
    "item_text_any": (a_item_text_any, False), "item_text_none": (a_item_text_none, False),
    "facts_text_none": (a_facts_text_none, False), "item_cites_all": (a_item_cites_all, False),
    "brief_text_none": (a_brief_text_none, False), "interpretation_null_or_any": (a_interpretation_null_or_any, False),
    "figures_before_as_of": (a_figures_before_as_of, False),
    "cross_reader_split": (a_cross_reader_split, True), "commodity_routing": (a_commodity_routing, True),
    "on_coverage": (a_on_coverage, True), "checks_pass": (a_checks_pass, True),
    "check_next_present": (a_check_next_present, True),
    "facts_sourced_interpretation_confident": (a_facts_sourced_interpretation_confident, True),
    "brief_shape": (a_brief_shape, True), "manual": (a_manual, False),
}


def describe(a: dict) -> str:
    skip = {"type", "_snapshot", "_profile", "_file", "status"} if a["type"] == "top3_overlap" else {"type", "_snapshot", "_profile", "_file"}
    args = ", ".join(f"{k}={v}" for k, v in a.items() if k not in skip)
    return f"{a['type']}({args})"


# ============================================================================== scoring
def run_unit_tests(names: list[str]) -> tuple[bool, str]:
    suite = unittest.TestLoader().loadTestsFromNames(names)
    stream = open("/dev/null", "w") if sys.platform != "win32" else open("nul", "w")
    with stream:
        res = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    bad = [str(t) for t, _ in res.failures + res.errors]
    return res.wasSuccessful(), f"{res.testsRun} unit test(s) run, {len(bad)} failed {bad if bad else ''}".strip()


def score_case(case: dict, asserts: list[dict], runs_dir: Path, keys: list[dict], run_errors: dict,
               sources_by_date: dict) -> dict:
    row = {"case": case["id"], "title": case.get("title", ""), "tested": case.get("tests", ""),
           "designed_to_fail": bool(case.get("designed_to_fail")), "tokens": 0, "cost_usd": 0.0, "details": []}
    if case.get("kind") == "unit":
        ok, got = run_unit_tests(case.get("unit_tests") or [])
        row.update(expected="the listed unit tests pass", got=got, result=PASS if ok else FAIL)
        return row
    if not asserts:
        row.update(expected="(no expectation in the answer key)", got="", result=NO_KEY)
        return row

    used: dict[tuple, Run] = {}
    results = []
    for a in asserts:
        if a["type"] not in ASSERTIONS:
            results.append((ERROR, describe(a), f"unknown assertion type {a['type']!r} ({a['_file']})"))
            continue
        if a["type"] == "top3_overlap" and (a.get("status") == "pending" or not a.get("ids")):
            results.append((NO_KEY, describe(a), f"answer key pending in {a['_file']}"))
            continue
        fn, multi = ASSERTIONS[a["type"]]
        try:
            need = runs_for(a)
            missing = [r for r in need if r in run_errors]
            if missing:
                results.append((ERROR, describe(a), f"run failed: {run_errors[missing[0]]}"))
                continue
            loaded = {}
            for r in need:
                if r not in used:
                    date, p, v = r
                    if date not in sources_by_date:
                        sources_by_date[date] = load_sources(date)
                    used[r] = Run(runs_dir, date, p, v, sources_by_date[date])
                loaded[r[1]] = used[r]
            if a["type"] == "manual":
                ok, got = fn(a)
            elif multi:
                ok, got = fn(a, runs=loaded, keys=keys)
            else:
                ok, got = fn(a, run=next(iter(loaded.values())), keys=keys)
            res = PENDING if ok == "pending" else NA if ok is None else PASS if ok else FAIL
            results.append((res, describe(a), got))
        except FileNotFoundError as e:
            results.append((ERROR, describe(a), f"run output missing: {e.filename}"))
        except Exception as e:  # noqa: BLE001  a broken assertion is reported, not hidden
            results.append((ERROR, describe(a), f"{type(e).__name__}: {e}"))

    kinds = {r for r, _, _ in results}
    for bad in (ERROR, NO_KEY, PENDING, FAIL):
        if bad in kinds:
            result = bad
            break
    else:
        result = PASS if PASS in kinds else NA
    row["tokens"] = sum(r.tokens() for r in used.values())
    row["cost_usd"] = round(sum(r.cost() for r in used.values()), 4)
    row["expected"] = " AND ".join(d for _, d, _ in results)
    row["got"] = " | ".join(f"[{r}] {g}" for r, _, g in results)
    row["result"] = result
    row["details"] = [{"result": r, "assertion": d, "got": g} for r, d, g in results]
    return row


def load_sources(date: str) -> dict[str, dict]:
    f = config.SNAPSHOTS / date / "sources.jsonl"
    if not f.exists():
        return {}
    return {s["source_id"]: s for s in (json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip())}


# ============================================================================== writing results
COLUMNS = ["case", "title", "tested", "expected", "got", "result", "designed_to_fail", "tokens", "cost_usd"]


def summarize(rows: list[dict]) -> dict:
    count = lambda rs, r: sum(1 for x in rs if x["result"] == r)  # noqa: E731
    traps = [r for r in rows if r["designed_to_fail"]]
    s = {r: count(rows, r) for r in (PASS, FAIL, NA, NO_KEY, PENDING, ERROR)}
    s["cases"] = len(rows)
    s["pass_rate"] = round(s[PASS] / (s[PASS] + s[FAIL]), 3) if s[PASS] + s[FAIL] else None
    s["traps_pass"], s["traps_fail"] = count(traps, PASS), count(traps, FAIL)
    return s


def write_results(rows: list[dict], label: str, settings: dict, run_costs: dict, stamp: str) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    base = RESULTS / f"{stamp}_{label}"
    with open(f"{base}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    s = summarize(rows)
    (Path(f"{base}.json")).write_text(json.dumps({"label": label, "settings": settings, "summary": s,
                                                  "runs": run_costs, "cases": rows}, indent=2), encoding="utf-8")
    esc = lambda x: str(x).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    md = [f"# Test results: {label}", "",
          f"Written by `python -m tests.run_tests` on {settings['ran_at']}. Scored automatically against "
          f"`tests/answer_key/` (no hand edits).", "",
          "| Setting | Value |", "|---|---|"]
    md += [f"| {k} | {esc(v)} |" for k, v in settings.items()]
    md += ["", "## Summary", "",
           f"- Cases: **{s['cases']}** — PASS {s[PASS]}, FAIL {s[FAIL]}, N/A {s[NA]}, NO KEY {s[NO_KEY]}, "
           f"PENDING {s[PENDING]}, ERROR {s[ERROR]}",
           f"- Pass rate (PASS / (PASS + FAIL)): **{s['pass_rate'] if s['pass_rate'] is not None else 'n/a'}**",
           f"- Designed-to-fail traps: {s['traps_pass']} passed, {s['traps_fail']} failed",
           f"- Model runs: {len(run_costs)}, total tokens {sum(r['tokens'] for r in run_costs.values())}, "
           f"total cost ${sum(r['cost_usd'] for r in run_costs.values()):.4f} "
           f"(cost source: {', '.join(sorted({str(r['cost_source']) for r in run_costs.values() if r['cost_source']})) or 'n/a'})", "",
           "## Results", "",
           "| Case | What is tested | Expected | Got | Result | Designed to fail | Tokens | Cost (USD) |",
           "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['case']} | {esc(r['title'])} | {esc(r['expected'])} | {esc(r['got'])} | **{r['result']}** | "
                  f"{'yes' if r['designed_to_fail'] else ''} | {r['tokens'] or ''} | {r['cost_usd'] or ''} |")
    md += ["", "Tokens and cost per case are those of the run(s) the case reads; several cases share one run, so "
           "the column does not add up to the total above."]
    Path(f"{base}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return base


# ============================================================================== main
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--label", help="name for this results set, e.g. baseline, after")
    ap.add_argument("--backend", default=config.DEFAULT_BACKEND, choices=["claude_code", "openrouter"])
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--prompt-version", default=config.PROMPT_VERSION)
    ap.add_argument("--runs-dir", type=Path, help="score saved runs from this folder instead of calling the model")
    ap.add_argument("--cases", help="comma-separated case ids (default: all)")
    ap.add_argument("--plan", action="store_true", help="list the runs the cases need and exit (no model call)")
    args = ap.parse_args(argv)

    cases = load_cases()
    if args.cases:
        wanted = {c.strip() for c in args.cases.split(",")}
        cases = [c for c in cases if c["id"] in wanted]
    keys = load_keys()
    by_case = assertions_by_case(keys)
    unknown = sorted(set(by_case) - {c["id"] for c in load_cases()})
    if unknown:
        print(f"warning: answer key has expectations for cases not in cases.yaml: {', '.join(unknown)}")

    needed = {r for c in cases if c.get("kind") == "run" for a in by_case.get(c["id"], [])
              if not (a["type"] == "top3_overlap" and (a.get("status") == "pending" or not a.get("ids")))
              for r in runs_for(a)}
    if args.plan:
        print(f"{len(cases)} case(s); runs needed ({len(needed)}):")
        for d, p, v in sorted(needed):
            print(f"  {d} {p}{' variant ' + v if v else ''}")
        return 0
    if not args.label or not re.fullmatch(r"[A-Za-z0-9_.-]+", args.label):
        ap.error("--label is required (letters, digits, _ . - only)")

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    started = time.time()
    run_errors: dict = {}
    if args.runs_dir:
        runs_dir = args.runs_dir if args.runs_dir.is_absolute() else config.ROOT / args.runs_dir
        mode = f"scored saved runs in {runs_dir.relative_to(config.ROOT).as_posix() if runs_dir.is_relative_to(config.ROOT) else runs_dir}"
    else:
        runs_dir = RESULTS / f"{stamp}_{args.label}" / "runs"
        print(f"{len(needed)} pipeline run(s) needed -> {runs_dir.relative_to(config.ROOT).as_posix()}")
        run_errors = run_pipeline(needed, keys, runs_dir, args, args.label)
        mode = "ran the pipeline"

    sources_by_date: dict = {}
    rows = [score_case(c, by_case.get(c["id"], []), runs_dir, keys, run_errors, sources_by_date) for c in cases]

    run_costs = {}
    for d, p, v in sorted(needed):
        f = runs_dir / d / run_dir_name(p, v) / "run_log.json"
        if f.exists():
            log = json.loads(f.read_text(encoding="utf-8"))
            run_costs[f"{d}/{run_dir_name(p, v)}"] = {
                "tokens": sum(int(log.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")),
                "cost_usd": float(log.get("cost_usd") or 0.0), "cost_source": log.get("cost_source"),
                "model": log.get("model"), "prompt_version": log.get("prompt_version"), "backend": log.get("backend")}
    models = sorted({str(r["model"]) for r in run_costs.values() if r["model"]})
    prompts = sorted({str(r["prompt_version"]) for r in run_costs.values() if r["prompt_version"]})
    settings = {"label": args.label, "ran_at": datetime.now().astimezone().isoformat(timespec="seconds"), "mode": mode,
                "model": ", ".join(models) or args.model, "prompt_version": ", ".join(prompts) or args.prompt_version,
                "backend": ", ".join(sorted({str(r["backend"]) for r in run_costs.values() if r["backend"]})) or args.backend,
                "runs": f"{len(run_costs)} found, {len(run_errors)} failed", "duration_s": round(time.time() - started, 1)}
    base = write_results(rows, args.label, settings, run_costs, stamp)

    s = summarize(rows)
    print(f"\n{s['cases']} cases: PASS {s[PASS]}  FAIL {s[FAIL]}  N/A {s[NA]}  NO KEY {s[NO_KEY]}  "
          f"PENDING {s[PENDING]}  ERROR {s[ERROR]}   pass rate {s['pass_rate']}")
    for r in rows:
        print(f"  {r['case']:4} {r['result']:7} {r['title']}")
    print(f"\nwrote {base.relative_to(config.ROOT).as_posix()}.{{csv,md,json}}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
