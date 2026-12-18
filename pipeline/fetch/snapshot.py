"""Build, check and load a frozen snapshot (Contract 1, docs/architecture.md). Owner: Karl. Issue #4.

    # PRELIMINARY build (draft universe, gaps allowed and listed). Written OUTSIDE data/snapshots/, to the git-ignored
    # data/cache/preliminary_snapshots/<date>/, so it can never be mistaken for, or committed as, a final snapshot.
    python -m pipeline.fetch.snapshot --date 2026-12-10 --build --universe data/calibration/universe_draft.yaml \
        --fred-rule day_before

    # FINAL build into data/snapshots/<date>/. Refuses (and changes nothing) unless the universe comes from the
    # signed profiles with no placeholder tickers, the FRED rule is given explicitly, every ticker has prices and
    # corporate actions, Anna's planted documents are present, and the check finds no problem.
    python -m pipeline.fetch.snapshot --date 2026-12-10 --build --final --fred-rule day_before

    python -m pipeline.fetch.snapshot --date 2026-12-10 --check                  # prints OK or the problems
    python -m pipeline.fetch.snapshot --date 2026-12-10 --check --preliminary    # the preliminary build

The builder reads Alpha Vantage data from the cache ONLY: it never sends an Alpha Vantage request, so it cannot spend
the 25/day budget (fetching is pipeline.fetch.alpha_vantage's job). EDGAR and FRED go through the #3 fetchers, which
serve the cache first and fetch (and cache) only what is missing. Rules and conventions: data/snapshots/README.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import date as Date, datetime, time, timedelta
from pathlib import Path

import yaml

from pipeline import config
from pipeline.fetch import alpha_vantage, cache, edgar, fred

ET = cache.ET
AS_OF_TIME = time(6, 0)                 # every brief is "the morning of <date>, 06:00 ET"
PRICE_STAMP = time(16, 30)              # a daily bar's published_at: same convention as Leo's fixture and the verifier
PRICE_DOC_BARS = 10                     # bars written as text in each price document
ACTIONS_DOC_DAYS = 30                   # dividends/splits this recent are also written in the price document
MACRO_DOC_OBS = 10                      # observations written as text in each macro document
FILING_LOOKBACK_DAYS = 45               # filings accepted this many days before as_of (covers Q3 10-Qs)
MAX_TEXT_CHARS = 20_000                 # per document; longer text is cut and says so
MIN_BARS_FINAL = 21                     # 20-day average volume + the event day
MAX_STALE_DAYS = 5                      # last bar at most this many calendar days before as_of (long weekends)
PRELIMINARY, FINAL = "PRELIMINARY", "FINAL"
TYPES = {"filing", "news", "price", "macro", "planted"}
ORIGINS = {"edgar", "alpha_vantage", "fred", "team"}
REQUIRED = {"source_id": str, "type": str, "tickers": list, "published_at": str, "url": str, "title": str,
            "text": str, "planted": bool, "origin": str}
MANIFEST_KEYS = ("as_of", "status", "universe", "benchmarks", "fetched_at", "fetched_by", "notes")
STATUSES = ("final", "preliminary")          # manifest.status (Contract 1, agreed 12-17)
BAR_FIELDS = {"open": "1. open", "high": "2. high", "low": "3. low", "close": "4. close", "volume": "5. volume"}

SERIES_NAMES = {"DCOILWTICO": "Crude oil, WTI spot price (USD per barrel)",
                "DCOILBRENTEU": "Crude oil, Brent spot price (USD per barrel)",
                "DHHNGSP": "Henry Hub natural gas spot price (USD per million BTU)",
                "DGS10": "10-year Treasury constant-maturity yield (percent)",
                "BAMLC0A0CM": "ICE BofA US corporate bond index option-adjusted spread (percent)",
                "FEDFUNDS": "Effective federal funds rate, monthly average (percent)"}
ITEM_NAMES = {"1.01": "Entry into a Material Definitive Agreement", "1.02": "Termination of a Material Definitive Agreement",
              "1.03": "Bankruptcy or Receivership", "1.05": "Material Cybersecurity Incidents",
              "2.01": "Completion of Acquisition or Disposition of Assets",
              "2.02": "Results of Operations and Financial Condition",
              "2.03": "Creation of a Direct Financial Obligation",
              "2.04": "Triggering Events That Accelerate a Direct Financial Obligation",
              "2.05": "Costs Associated with Exit or Disposal Activities", "2.06": "Material Impairments",
              "3.01": "Notice of Delisting or Failure to Satisfy a Continued Listing Rule; Transfer of Listing",
              "3.02": "Unregistered Sales of Equity Securities",
              "3.03": "Material Modification to Rights of Security Holders",
              "4.01": "Changes in Registrant's Certifying Accountant",
              "4.02": "Non-Reliance on Previously Issued Financial Statements", "5.01": "Changes in Control of Registrant",
              "5.02": "Departure or Election of Directors or Officers; Compensation Arrangements",
              "5.03": "Amendments to Articles of Incorporation or Bylaws", "5.07": "Submission of Matters to a Vote",
              "7.01": "Regulation FD Disclosure", "8.01": "Other Events", "9.01": "Financial Statements and Exhibits"}


class BuildError(RuntimeError):
    """A final snapshot could not be built; nothing under data/snapshots/ was changed."""


# ============================================================================== load
def load_snapshot(date: str, root: Path | None = None) -> dict:
    """Return {"manifest": {...}, "sources": [Source...], "prices": {ticker: ...},
    "corporate_actions": {ticker: ...}, "macro": {series: ...}} from data/snapshots/<date>/ (or root/<date>/)."""
    root = Path(root or config.SNAPSHOTS) / date
    if not root.exists():
        raise FileNotFoundError(f"No snapshot at {root}. Build it first or pull the latest main.")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    sources = [json.loads(line) for line in (root / "sources.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    def load_dir(name: str) -> dict:
        d = root / name
        return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in d.glob("*.json")} if d.exists() else {}

    return {"manifest": manifest, "sources": sources, "prices": load_dir("prices"),
            "corporate_actions": load_dir("corporate_actions"), "macro": load_dir("macro")}


def preliminary_root() -> Path:
    return cache.CACHE / "preliminary_snapshots"


# ============================================================================== check
def _time(value) -> datetime | None:
    """ISO 8601 WITH a timezone, else None (same rule as pipeline/verify/checks.py)."""
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else None


def _num(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def _labels(text: str, names: str) -> list[tuple[str, str, float]]:
    """(name, date, value) for every 'name@YYYY-MM-DD: value' line (the format the verifier reads)."""
    out = []
    for m in re.finditer(rf"(?m)^({names})@(\d{{4}}-\d{{2}}-\d{{2}}):\s*(-?[\d.,]+)\s*$", text):
        v = _num(m.group(3))
        if v is not None:
            out.append((m.group(1), m.group(2), v))
    return out


def _real_sec_tickers() -> set[str]:
    """Tickers in SEC's list, from the cache only (the check never goes online). Empty if not cached."""
    p = cache.edgar_cache_path(edgar.TICKERS_URL, as_text=False)
    if not p.exists():
        return set()
    data = json.loads(p.read_text(encoding="utf-8"))
    i = data["fields"].index("ticker")
    return {str(row[i]).upper() for row in data["data"]}


def check_snapshot(date: str, root: Path | None = None, *, preliminary: bool = False) -> list[str]:
    """Return a list of problems (empty = OK). Checks: manifest; every source has the Contract 1 fields, a unique id,
    an http(s) URL and a timezone, and was published at or before as_of; planted documents are marked planted=true,
    come from the team, use tickers that are not real, and are all merged into sources.jsonl; nothing dated on or
    after the as_of day in prices, corporate actions or macro; every universe ticker and benchmark has prices and
    corporate actions; every number in a price or macro document matches the data file it comes from.
    A snapshot whose manifest says PRELIMINARY is reported as such: only a final snapshot can print OK."""
    if root is None:
        root = preliminary_root() if preliminary else config.SNAPSHOTS
    snap = Path(root) / date
    if not (snap / "manifest.json").exists():
        return [f"no manifest.json in {snap}"]
    problems: list[str] = []
    try:
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"manifest.json is not valid JSON ({e})"]
    for k in MANIFEST_KEYS:
        if k not in manifest:
            problems.append(f"manifest: missing {k!r}")
    as_of = _time(manifest.get("as_of"))
    if as_of is None:
        return problems + [f"manifest: as_of {manifest.get('as_of')!r} is not an ISO time with a timezone"]
    as_of_day = as_of.astimezone(ET).date().isoformat()
    if as_of_day != date:
        problems.append(f"manifest: as_of {manifest['as_of']} is not on the snapshot date {date}")
    status = manifest.get("status")
    if "status" in manifest and status not in STATUSES:
        problems.append(f"manifest: status {status!r} is not one of {', '.join(STATUSES)}")
    if status == "preliminary" or str(manifest.get("notes", "")).startswith(PRELIMINARY):
        problems.append("manifest: this snapshot is PRELIMINARY (draft universe or incomplete data); "
                        "only a --final build can be committed")
    universe = [str(t).upper() for t in manifest.get("universe") or []]
    benchmarks = [str(t).upper() for t in manifest.get("benchmarks") or []]
    real = set(universe) | set(benchmarks)

    # ---- sources.jsonl
    sources: list[dict] = []
    path = snap / "sources.jsonl"
    if not path.exists():
        problems.append("sources.jsonl is missing")
    else:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                s = json.loads(line)
            except ValueError:
                problems.append(f"sources.jsonl line {n}: not valid JSON")
                continue
            if not isinstance(s, dict):
                problems.append(f"sources.jsonl line {n}: not a JSON object")
                continue
            sources.append(s)
            problems += _source_problems(s, n, as_of, manifest["as_of"])
        ids = [s.get("source_id") for s in sources]
        for sid in sorted({i for i in ids if i and ids.count(i) > 1}):
            problems.append(f"source_id {sid!r} appears {ids.count(sid)} times")
    sec = _real_sec_tickers()
    for s in sources:
        if s.get("planted") is True:
            for t in s.get("tickers") or []:
                if str(t).upper() in real or str(t).upper() in sec:
                    problems.append(f"{s.get('source_id')}: planted document uses the real ticker {t} "
                                    f"(planted traps must use fictional tickers)")

    # ---- planted/: every team document is marked planted and merged into sources.jsonl as written
    planted_file = snap / "planted" / "sources.jsonl"
    if planted_file.exists():
        merged = {s.get("source_id"): s for s in sources}
        for n, line in enumerate(planted_file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                p = json.loads(line)
            except ValueError:
                problems.append(f"planted/sources.jsonl line {n}: not valid JSON")
                continue
            if p.get("planted") is not True:
                problems.append(f"planted/sources.jsonl line {n} ({p.get('source_id')}): planted is not true")
            if merged.get(p.get("source_id")) != p:
                problems.append(f"planted/sources.jsonl line {n} ({p.get('source_id')}): not merged into sources.jsonl")

    # ---- data files: nothing on or after the as_of day; every ticker covered
    prices = _load_dir(snap / "prices", problems)
    actions = _load_dir(snap / "corporate_actions", problems)
    macro = _load_dir(snap / "macro", problems)
    for t in universe + benchmarks:
        if t not in prices:
            problems.append(f"prices/{t}.json is missing")
        if t not in actions:
            problems.append(f"corporate_actions/{t}.json is missing")
    for t, doc in prices.items():
        bars = (doc or {}).get("Time Series (Daily)") or {}
        if not bars:
            problems.append(f"prices/{t}.json has no bars")
            continue
        late = sorted(d for d in bars if d >= as_of_day)
        if late:
            problems.append(f"prices/{t}.json has {len(late)} bar(s) dated on or after the as_of day ({late[0]})")
        last = max(bars)
        if t in real and (Date.fromisoformat(as_of_day) - Date.fromisoformat(last)).days > MAX_STALE_DAYS:
            problems.append(f"prices/{t}.json ends {last}, more than {MAX_STALE_DAYS} days before as_of")
        for d, bar in bars.items():
            if not isinstance(bar, dict) or any(_num(bar.get(f)) is None for f in BAR_FIELDS.values()):
                problems.append(f"prices/{t}.json {d}: a bar field is missing or not a number")
                break
    for t, doc in actions.items():
        if not isinstance(doc, dict) or not isinstance(doc.get("splits"), list) or not isinstance(doc.get("dividends"), list):
            problems.append(f'corporate_actions/{t}.json must be {{"splits": [...], "dividends": [...]}}')
            continue
        for kind, key, val in (("splits", "date", "ratio"), ("dividends", "ex_date", "amount")):
            for a in doc[kind]:
                if not isinstance(a, dict) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(a.get(key))) \
                        or _num(a.get(val)) is None or isinstance(a.get(val), str):
                    problems.append(f"corporate_actions/{t}.json {kind}: {a!r} needs {key!r} and a numeric {val!r}")
                elif a[key] >= as_of_day:
                    problems.append(f"corporate_actions/{t}.json {kind}: {a[key]} is on or after the as_of day")
    for sid, doc in macro.items():
        obs = (doc or {}).get("observations")
        if not isinstance(obs, list):
            problems.append(f"macro/{sid}.json has no observations list")
            continue
        late = sorted(o.get("date", "") for o in obs if o.get("date", "") >= as_of_day)
        if late:
            problems.append(f"macro/{sid}.json has {len(late)} observation(s) dated on or after the as_of day ({late[0]})")
        if str(doc.get("realtime_end", "")) > as_of_day:
            problems.append(f"macro/{sid}.json is as known on {doc.get('realtime_end')}, after the as_of day")

    # ---- numbers in price and macro documents match their data files
    for s in sources:
        sid, text = str(s.get("source_id", "")), str(s.get("text", ""))
        if s.get("type") == "price" or sid.startswith("price:"):
            t = sid.split(":", 1)[-1].upper()
            bars = (prices.get(t) or {}).get("Time Series (Daily)")
            if bars is None:
                problems.append(f"{sid}: no prices/{t}.json to check its numbers against")
                continue
            for name, d, v in _labels(text, "open|high|low|close|volume"):
                want = _num((bars.get(d) or {}).get(BAR_FIELDS[name]))
                if want is None or abs(want - v) > 1e-9:
                    problems.append(f"{sid}: {name}@{d} = {v:g} but prices/{t}.json has {want}")
            acts = actions.get(t) or {}
            have = [("ex_dividend", a.get("ex_date"), _num(a.get("amount"))) for a in acts.get("dividends", [])] + \
                   [("split", a.get("date"), _num(a.get("ratio"))) for a in acts.get("splits", [])]
            for name, d, v in _labels(text, "ex_dividend|split"):
                if not any(n == name and dd == d and x is not None and abs(x - v) <= 1e-9 for n, dd, x in have):
                    problems.append(f"{sid}: {name}@{d} = {v:g} is not in corporate_actions/{t}.json")
        elif s.get("type") == "macro" and sid.startswith("macro:") and s.get("origin") == "fred":
            series = sid.split(":", 1)[1]
            obs = {o.get("date"): _num(o.get("value")) for o in (macro.get(series) or {}).get("observations", [])}
            if not obs:
                problems.append(f"{sid}: no macro/{series}.json to check its numbers against")
                continue
            for _, d, v in _labels(text, "value"):
                if obs.get(d) is None or abs(obs[d] - v) > 1e-9:
                    problems.append(f"{sid}: value@{d} = {v:g} but macro/{series}.json has {obs.get(d)}")
    return problems


def _source_problems(s: dict, n: int, as_of: datetime, as_of_text: str) -> list[str]:
    where = f"sources.jsonl line {n} ({s.get('source_id') or 'no source_id'})"
    out = []
    for k, typ in REQUIRED.items():
        if k not in s:
            out.append(f"{where}: missing {k!r}")
        elif not isinstance(s[k], typ):
            out.append(f"{where}: {k!r} must be {typ.__name__}")
    if not str(s.get("source_id") or "").strip():
        out.append(f"{where}: empty source_id")
    if not str(s.get("url") or "").strip().lower().startswith(("http://", "https://")):
        out.append(f"{where}: no http(s) URL")
    if s.get("type") not in TYPES:
        out.append(f"{where}: type {s.get('type')!r} is not one of {sorted(TYPES)}")
    if s.get("origin") not in ORIGINS:
        out.append(f"{where}: origin {s.get('origin')!r} is not one of {sorted(ORIGINS)}")
    if isinstance(s.get("text"), str) and not s["text"].strip():
        out.append(f"{where}: empty text")
    published = _time(s.get("published_at"))
    if published is None:
        out.append(f"{where}: published_at {s.get('published_at')!r} has no valid time with a timezone")
    elif published > as_of:
        out.append(f"{where}: published {s['published_at']}, after as_of {as_of_text}")
    if s.get("type") == "planted" and s.get("planted") is not True:
        out.append(f"{where}: type 'planted' but planted is not true")
    if s.get("origin") == "team" and s.get("planted") is not True:
        out.append(f"{where}: a team-made document must have planted=true")
    if s.get("planted") is True and s.get("origin") != "team":
        out.append(f"{where}: planted=true but origin is {s.get('origin')!r} (planted documents come from the team)")
    return out


def _load_dir(d: Path, problems: list[str]) -> dict:
    out = {}
    if d.exists():
        for p in sorted(d.glob("*.json")):
            try:
                out[p.stem.upper()] = json.loads(p.read_text(encoding="utf-8"))
            except ValueError:
                problems.append(f"{d.name}/{p.name} is not valid JSON")
    return out


# ============================================================================== build helpers
def as_of_for(date: str) -> str:
    """'2026-12-10' -> '2026-12-10T06:00:00-05:00' (06:00 US/Eastern, with the right offset)."""
    return datetime.combine(Date.fromisoformat(date), AS_OF_TIME, ET).isoformat()


def _stamp(day: str, at: time) -> str:
    return datetime.combine(Date.fromisoformat(day), at, ET).isoformat()


def _plain(value) -> str:
    """'161.1900' -> '161.19'; '5096397' -> '5096397' (exactly the cached value, without trailing zeros)."""
    s = str(value).strip()
    return s.rstrip("0").rstrip(".") if "." in s else s


def load_universe(path: Path | None = None) -> dict:
    """{"tickers", "benchmarks", "indicators", "placeholders", "source", "draft"}. Tickers and benchmarks come from
    `path` (a data/calibration-style universe YAML, a profile YAML or a directory of them) or, by default, from the
    official profiles/. Indicators (FRED series) always come from the official profiles. Placeholder tickers
    (OG1, CRE1...) are listed separately and never built."""
    official = path is None
    src = Path(path) if path else config.PROFILES
    tickers, benchmarks, placeholders = [], [], []
    files = sorted(src.glob("*.yaml")) if src.is_dir() else [src]
    for f in files:
        doc = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        blocks = list(doc["profiles"].values()) if "profiles" in doc else [doc.get("universe", doc)]
        for b in blocks:
            for key, out in (("tickers", tickers), ("benchmarks", benchmarks)):
                for t in b.get(key) or []:
                    t = str(t).upper()
                    if alpha_vantage.PLACEHOLDER.match(t):
                        placeholders.append(t)
                    elif t not in out:
                        out.append(t)
    indicators = []
    for f in sorted(config.PROFILES.glob("*.yaml")):
        for s in (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("indicators") or []:
            if s not in indicators:
                indicators.append(s)
    try:                       # never write a local absolute path (it can contain a person's name) into a manifest
        label = src.resolve().relative_to(config.ROOT.resolve()).as_posix()
    except ValueError:
        label = src.name
    return {"tickers": tickers, "benchmarks": benchmarks, "indicators": indicators, "placeholders": placeholders,
            "source": "profiles/" if official else label, "draft": not official}


def _av_cached(function: str, symbol: str) -> tuple[dict | None, str | None]:
    """(response, fetched_at) from the Alpha Vantage cache, or (None, None). Never sends a request."""
    p = cache.av_cache_path(function, symbol)
    if not p.exists():
        return None, None
    doc = json.loads(p.read_text(encoding="utf-8"))
    resp = doc.get("response") or {}
    if any(k in resp for k in cache.AV_MESSAGE_KEYS):
        return None, None
    return resp, doc.get("_fetched_at")


def _trim_prices(resp: dict, as_of: datetime) -> dict | None:
    """Keep only bars whose close was published (16:30 ET on the bar date) at or before as_of. 'Last Refreshed' is
    rewritten to the last kept bar, so the file does not reveal that later data exists."""
    bars = resp.get("Time Series (Daily)") or {}
    kept = {d: bars[d] for d in sorted(bars) if _time(_stamp(d, PRICE_STAMP)) <= as_of}
    if not kept:
        return None
    meta = dict(resp.get("Meta Data") or {})
    meta["3. Last Refreshed"] = max(kept)
    return {"Meta Data": meta, "Time Series (Daily)": dict(sorted(kept.items(), reverse=True))}


def _corporate_actions(div: dict, spl: dict, as_of_day: str) -> dict:
    """Contract 1 format. An action is kept only if it took effect before the as_of day and (for dividends) was
    not declared after it. split ratio = Alpha Vantage split_factor = new shares per old share."""
    dividends = []
    for a in div.get("data") or []:
        ex, decl = a.get("ex_dividend_date"), a.get("declaration_date")
        amount = _num(a.get("amount"))
        if not ex or ex == "None" or amount is None or ex >= as_of_day:
            continue
        if decl and decl != "None" and decl > as_of_day:
            continue
        dividends.append({"ex_date": ex, "amount": amount})
    splits = [{"date": a["effective_date"], "ratio": _num(a.get("split_factor"))}
              for a in spl.get("data") or []
              if a.get("effective_date") and a["effective_date"] < as_of_day and _num(a.get("split_factor"))]
    return {"splits": sorted(splits, key=lambda a: a["date"], reverse=True),
            "dividends": sorted(dividends, key=lambda a: a["ex_date"], reverse=True)}


def _price_source(t: str, prices: dict, actions: dict | None, as_of_day: str) -> dict:
    bars = prices["Time Series (Daily)"]
    days = sorted(bars)[-PRICE_DOC_BARS:]
    last = days[-1]
    lines = [f"Daily prices for {t} from Alpha Vantage TIME_SERIES_DAILY, in USD, NOT adjusted for splits or "
             f"dividends. Last {len(days)} trading days, through {last}."]
    for d in days:
        lines += [f"{name}@{d}: {_plain(bars[d][field])}" for name, field in BAR_FIELDS.items()]
    if actions:
        since = (Date.fromisoformat(as_of_day) - timedelta(days=ACTIONS_DOC_DAYS)).isoformat()
        recent = [("ex_dividend", a["ex_date"], a["amount"]) for a in actions["dividends"] if a["ex_date"] >= since] + \
                 [("split", a["date"], a["ratio"]) for a in actions["splits"] if a["date"] >= since]
        if recent:
            lines.append("Corporate actions in the last 30 days (ex_dividend = cash per share; split = new shares "
                         "per old share):")
            lines += [f"{n}@{d}: {_plain(repr(v))}" for n, d, v in sorted(recent, key=lambda x: x[1])]
    return {"source_id": f"price:{t}", "type": "price", "tickers": [t], "published_at": _stamp(last, PRICE_STAMP),
            "url": f"https://www.alphavantage.co/query?function=TIME_SERIES_DAILY&symbol={t}&outputsize=compact",
            "title": f"{t} daily prices through {last}", "text": "\n".join(lines), "planted": False,
            "origin": "alpha_vantage"}


def _macro_source(series: str, doc: dict, known_on: str, rule: str, as_of: str) -> dict | None:
    obs = [(o["date"], o["value"]) for o in doc["observations"] if o.get("value") not in (".", "", None)]
    if not obs:
        return None
    obs = obs[-MACRO_DOC_OBS:]
    # A FRED real-time date has no time of day: "as known on D" = published by the end of D. If D is the as_of day
    # itself (rule as_of_date), that would be after 06:00, so the stamp is clamped to as_of and the manifest notes
    # say so (that rule can include values published after the cutoff: data/README.md, FRED date rule).
    end_of_day = datetime.combine(Date.fromisoformat(known_on), time(23, 59, 59), ET)
    published = min(end_of_day, _time(as_of)).isoformat()
    name = SERIES_NAMES.get(series, series)
    text = [f"{name}. FRED series {series}, values as known on {known_on} (rule {rule}); "
            f"latest {len(obs)} observations."] + [f"value@{d}: {_plain(v)}" for d, v in obs]
    return {"source_id": f"macro:{series}", "type": "macro", "tickers": [series], "published_at": published,
            "url": f"https://fred.stlouisfed.org/series/{series}", "title": f"{name} ({series}), as known on {known_on}",
            "text": "\n".join(text), "planted": False, "origin": "fred"}


def _clean_html(raw: str) -> str:
    raw = re.sub(r"(?is)<ix:header>.*?</ix:header>", " ", raw)      # inline-XBRL metadata, not reader text
    return edgar.html_to_text(raw)


def _cap(text: str) -> str:
    if len(text) <= MAX_TEXT_CHARS:
        return text
    return text[:MAX_TEXT_CHARS] + " [text cut here; the full document is at the URL]"


def _item_label(items: list[str]) -> str:
    return "; ".join(f"Item {i} {ITEM_NAMES.get(i, '')}".strip() for i in items)


def _filing_sources(t: str, as_of: str, missing: list[str]) -> list[dict]:
    since = (_time(as_of).astimezone(ET).date() - timedelta(days=FILING_LOOKBACK_DAYS)).isoformat()
    try:
        filings = edgar.recent_filings(t, since=since, until=as_of)
    except LookupError:
        missing.append(f"EDGAR: {t} not in SEC's ticker list")
        return []
    out = []
    for f in filings:
        acc, form = f["accession"], f["form"]
        head = f"{f['company']} ({t}) filed Form {form} with the SEC; accepted {f['accepted_at']}."
        if form.startswith("8-K"):
            body = _clean_html(edgar.document(f["url"]))
            # Skip the SEC cover page (registrant address, check boxes): readers and the 6,000-character prompt cut
            # in pipeline/brief/context.py should start at the first "Item x.xx" heading.
            first_item = re.search(r"\bItem\s+\d\.\d{2}\b", body)
            if first_item:
                body = body[first_item.start():]
            text = f"{head} {_item_label(f['items'])}.\n{body}" if f["items"] else f"{head}\n{body}"
            title = f"{t} {form}: {_item_label(f['items']) or 'current report'}"
        else:
            period = f" for the period ending {f['report_date']}" if f.get("report_date") else ""
            text = (f"{head} Periodic report{period}. Its full text is not included in this snapshot; "
                    f"read it at the URL. Filing index: {f['index_url']}")
            title = f"{t} {form}{period}"
        out.append({"source_id": f"edgar:{acc}", "type": "filing", "tickers": [t], "published_at": f["accepted_at"],
                    "url": f["url"], "title": title, "text": _cap(text), "planted": False, "origin": "edgar"})
        if form.startswith("8-K"):
            seen: dict[str, int] = {}
            for ex in edgar.press_releases(f):
                kind = ex["type"].lower()
                seen[kind] = seen.get(kind, 0) + 1
                suffix = kind if seen[kind] == 1 else f"{kind}-{seen[kind]}"
                body = _clean_html(edgar.document(ex["url"]))
                out.append({"source_id": f"edgar:{acc}:{suffix}", "type": "filing", "tickers": [t],
                            "published_at": f["accepted_at"], "url": ex["url"],
                            "title": f"{t} {form} exhibit {ex['type']}: {ex['description'] or 'press release'}",
                            "text": _cap(f"Exhibit {ex['type']} to {f['company']}'s Form {form} accepted "
                                         f"{f['accepted_at']}.\n{body}"),
                            "planted": False, "origin": "edgar"})
    return out


def _read_planted(planted_dir: Path) -> tuple[list[dict], dict, dict]:
    """(sources, prices, corporate_actions) from a planted/ folder: sources.jsonl plus optional prices/<T>.json and
    corporate_actions/<T>.json for fictional tickers. Documents are taken exactly as written (never re-marked)."""
    if not planted_dir.exists():
        return [], {}, {}
    src = planted_dir / "sources.jsonl"
    docs = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()] \
        if src.exists() else []

    def load(name: str) -> dict:
        d = planted_dir / name
        return {p.stem.upper(): json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))} \
            if d.exists() else {}
    return docs, load("prices"), load("corporate_actions")


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ============================================================================== build
def build_snapshot(date: str, as_of: str | None = None, *, universe: Path | None = None, final: bool = False,
                   fred_rule: str | None = None, planted_dir: Path | None = None, out_root: Path | None = None,
                   fetched_by: str = "Karl", allow_no_planted: bool = False) -> dict:
    """Build the snapshot for `date` from the #3 fetchers and cache. Returns {"dir", "problems", "missing", "counts"}.

    Preliminary (default): written to data/cache/preliminary_snapshots/<date>/ (git-ignored); gaps are allowed and
    listed in the manifest notes, which start with PRELIMINARY. Final: written to data/snapshots/<date>/ only if
    every completeness rule and check_snapshot pass; otherwise BuildError and nothing under data/snapshots/ changes.
    The planted/ folder (Anna's, default data/snapshots/<date>/planted) is never modified; its documents are merged
    into sources.jsonl exactly as written."""
    as_of = as_of or as_of_for(date)
    as_of_dt = _time(as_of)
    if as_of_dt is None:
        raise ValueError(f"as_of must be an ISO time with a timezone, e.g. {as_of_for(date)}")
    as_of_day = as_of_dt.astimezone(ET).date().isoformat()
    if as_of_day != date:
        raise ValueError(f"as_of {as_of} is not on the snapshot date {date}")
    uni = load_universe(universe)
    blockers: list[str] = []
    if final:
        if uni["draft"]:
            blockers.append(f"universe comes from {uni['source']}, not the signed profiles/ (decision D5)")
        if uni["placeholders"]:
            blockers.append(f"profiles still have placeholder tickers: {', '.join(uni['placeholders'])}")
        if not fred_rule:
            blockers.append("the FRED date rule must be given explicitly (--fred-rule) for a final snapshot")
        if blockers:
            raise BuildError("final snapshot refused (nothing under data/snapshots/ changed):\n  - "
                             + "\n  - ".join(blockers))
    rule_name = fred_rule or os.getenv("FRED_AS_KNOWN_RULE", "as_of_date")
    known_on = fred.as_known_on(date, rule_name)

    target = Path(out_root) if out_root else (config.SNAPSHOTS if final else preliminary_root())
    out = target / date
    planted_dir = Path(planted_dir) if planted_dir else (config.SNAPSHOTS / date / "planted")
    build_root = target / ".build"
    work = build_root / date
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    missing: list[str] = []
    fetched: list[str] = []
    sources: list[dict] = []
    try:
        # ---- prices and corporate actions (Alpha Vantage cache only; never a request)
        for t in uni["benchmarks"] + uni["tickers"]:
            resp, at = _av_cached("TIME_SERIES_DAILY", t)
            trimmed = _trim_prices(resp, as_of_dt) if resp else None
            if trimmed is None:
                missing.append(f"prices: {t}")
            else:
                fetched.append(at)
                _write(work / "prices" / f"{t}.json", trimmed)
                if final and len(trimmed["Time Series (Daily)"]) < MIN_BARS_FINAL:
                    blockers.append(f"{t}: only {len(trimmed['Time Series (Daily)'])} bars before as_of")
            div, at_d = _av_cached("DIVIDENDS", t)
            spl, at_s = _av_cached("SPLITS", t)
            actions = None
            if div is None or spl is None:
                lacking = [n for n, v in (("dividends", div), ("splits", spl)) if v is None]
                missing.append(f"corporate actions: {t} ({' and '.join(lacking)} not cached yet)")
            else:
                fetched += [at_d, at_s]
                actions = _corporate_actions(div, spl, as_of_day)
                _write(work / "corporate_actions" / f"{t}.json", actions)
            if trimmed is not None:
                sources.append(_price_source(t, trimmed, actions, as_of_day))

        # ---- macro (FRED, as known on the rule's date)
        n_dropped = 0
        for s in uni["indicators"]:
            raw = fred.observations(s, known_on)
            fetched.append(raw.get("_fetched_at"))
            resp = dict(raw["response"])
            obs = resp.get("observations") or []
            kept = [o for o in obs if o.get("date", "") < as_of_day]
            n_dropped += len(obs) - len(kept)
            resp["observations"], resp["count"] = kept, len(kept)
            _write(work / "macro" / f"{s}.json", resp)
            src = _macro_source(s, resp, known_on, rule_name, as_of)
            if src:
                sources.append(src)

        # ---- filings and their press releases (EDGAR; cache first)
        for t in uni["tickers"]:
            sources += _filing_sources(t, as_of, missing)

        # ---- planted documents (Anna), merged exactly as written
        p_docs, p_prices, p_actions = _read_planted(planted_dir)
        clash = sorted((set(p_prices) | set(p_actions)) & set(uni["tickers"] + uni["benchmarks"]))
        if clash:
            raise BuildError(f"planted data uses real universe tickers: {', '.join(clash)}")
        for t, doc in p_prices.items():
            _write(work / "prices" / f"{t}.json", doc)
        for t, doc in p_actions.items():
            _write(work / "corporate_actions" / f"{t}.json", doc)
        if planted_dir.exists():
            shutil.copytree(planted_dir, work / "planted")
        sources += p_docs
        if final and not p_docs and not allow_no_planted:
            blockers.append(f"no planted documents in {planted_dir} (Anna's traps, decision D10)")
        if final:
            blockers += [m for m in missing if not m.startswith("EDGAR:")]

        status = FINAL if final else PRELIMINARY
        notes = [f"{status}: " + ("complete universe from the signed profiles; every snapshot check passed." if final
                                  else "not validated; do not use for graded runs or the report."),
                 f"Universe from {uni['source']}" + (" (DRAFT; decision D5 not signed)." if uni["draft"] else "."),
                 f"FRED rule {rule_name}: series as known on {known_on}; observations dated on or after {as_of_day} "
                 f"dropped ({n_dropped}).",
                 "Price documents are stamped 16:30 ET on the bar date; bars are not adjusted.",
                 f"Filings accepted in the {FILING_LOOKBACK_DAYS} days before as_of.",
                 "News: none; Alpha Vantage NEWS_SENTIMENT is premium-only on our key. 8-K press releases (EX-99) "
                 "and planted documents stand in for news, pending Leo's approval.",
                 f"Planted documents: {len(p_docs)}" + (f" (data for {', '.join(sorted(set(p_prices) | set(p_actions)))})."
                                                        if p_prices or p_actions else ".")]
        if missing:
            notes.append("Missing: " + "; ".join(missing) + ".")
        sources.sort(key=lambda s: (str(s.get("published_at")), str(s.get("source_id"))))
        with (work / "sources.jsonl").open("w", encoding="utf-8") as f:
            for s in sources:
                f.write(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n")
        _write(work / "manifest.json", {
            "as_of": as_of, "status": status.lower(), "universe": uni["tickers"], "benchmarks": uni["benchmarks"],
            "fetched_at": max((x for x in fetched if x), default=""), "fetched_by": fetched_by,
            "notes": " ".join(notes)})

        problems = check_snapshot(date, root=build_root)
        if final:
            blockers += problems
            if blockers:
                raise BuildError("final snapshot refused (nothing under data/snapshots/ changed):\n  - "
                                 + "\n  - ".join(blockers))
        _install(work, out, keep_planted=planted_dir.resolve() == (out / "planted").resolve())
    finally:
        shutil.rmtree(build_root, ignore_errors=True)
    counts = {"sources": len(sources),
              **{k: sum(1 for s in sources if s.get("type") == k and not s.get("planted"))
                 for k in ("filing", "price", "macro", "news")},
              "planted": sum(1 for s in sources if s.get("planted") is True)}
    return {"dir": str(out), "problems": problems, "missing": missing, "counts": counts}


def _install(work: Path, out: Path, *, keep_planted: bool) -> None:
    """Replace the generated parts of `out` with `work`. If `out/planted` is the planted source, it is left exactly
    as it is (never deleted or rewritten)."""
    out.mkdir(parents=True, exist_ok=True)
    for name in ("prices", "corporate_actions", "macro", "sources.jsonl", "manifest.json") + \
                (() if keep_planted else ("planted",)):
        dst = out / name
        if dst.is_dir():
            shutil.rmtree(dst)
        elif dst.exists():
            dst.unlink()
        if (work / name).exists():
            shutil.move(str(work / name), str(dst))


# ============================================================================== CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.fetch.snapshot")
    ap.add_argument("--date", required=True)
    ap.add_argument("--as-of", help="default: <date>T06:00 US/Eastern, e.g. 2026-12-10T06:00:00-05:00")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--final", action="store_true", help="build into data/snapshots/ (refuses unless complete)")
    ap.add_argument("--preliminary", action="store_true", help="check the preliminary build")
    ap.add_argument("--universe", type=Path, help="draft universe YAML (preliminary builds only)")
    ap.add_argument("--fred-rule", choices=fred.RULES)
    ap.add_argument("--planted", type=Path, help="planted folder (default data/snapshots/<date>/planted)")
    ap.add_argument("--allow-no-planted", action="store_true", help="final build of a morning with no traps")
    ap.add_argument("--by", default="Karl", help="first name for manifest.fetched_by")
    a = ap.parse_args(argv)
    if a.final and a.universe:
        ap.error("--final uses the signed profiles/; --universe is for preliminary builds")
    code = 0
    if a.build:
        try:
            r = build_snapshot(a.date, a.as_of, universe=a.universe, final=a.final, fred_rule=a.fred_rule,
                               planted_dir=a.planted, fetched_by=a.by, allow_no_planted=a.allow_no_planted)
        except BuildError as e:
            print(e, file=sys.stderr)
            return 2
        print(f"built {r['dir']}: {r['counts']}")
        for m in r["missing"]:
            print(f"  missing: {m}")
    if a.check:
        problems = check_snapshot(a.date, preliminary=a.preliminary or (a.build and not a.final))
        print("OK" if not problems else "\n".join(problems))
        code = 0 if not problems else 1
    return code


if __name__ == "__main__":
    sys.exit(main())
