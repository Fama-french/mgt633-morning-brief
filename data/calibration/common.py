"""Cached, rate-limited HTTP helpers for Issue #1 calibration. Owner: Karl.

Design rules (CLAUDE.md §3, §5 and the Issue #1 review):
  * Every successful response is saved under data/cache/<source>/ (git-ignored) and never fetched again.
    The same files are meant to be reused by the #3 fetchers and the #4 snapshot builder.
  * Alpha Vantage: a local ledger counts every request sent per US/Eastern calendar day and refuses to go
    past the daily budget (default 25, the documented free limit). One key only; no key pooling.
    The free per-minute limit is not documented, so requests are spaced conservatively.
    Error / rate-limit / premium messages (HTTP 200 with "Information", "Note" or "Error Message") are
    NOT cached, so they can never be mistaken for data.
  * SEC EDGAR: User-Agent comes from .env (EDGAR_USER_AGENT); at most ~5 requests/second (SEC allows 10).
  * FRED: key from .env.
  * Secrets never appear in cache file names, logs, exceptions or output: request URLs are never printed,
    and library exceptions (whose text can contain the URL with the key) are replaced by their type name.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from pipeline import config

ET = ZoneInfo("America/New_York")
CACHE = config.ROOT / "data" / "cache"
CALIBRATION = config.ROOT / "data" / "calibration"
RESULTS = CALIBRATION / "results"

AV_URL = "https://www.alphavantage.co/query"
FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
AV_DAILY_LIMIT = 25           # documented free limit (alphavantage.co/support, read 2026-12-12)
AV_SPACING_S = 15.0           # free per-minute limit is undocumented; stay well under any plausible one
EDGAR_SPACING_S = 0.2         # <= 5 req/s (SEC fair-access limit is 10 req/s)
FRED_SPACING_S = 0.6
AV_ERROR_KEYS = ("Information", "Note", "Error Message")

_last_call: dict[str, float] = {}


class FetchError(RuntimeError):
    """Raised with a message that never contains a URL or a secret."""


def _space(source: str, seconds: float) -> None:
    wait = _last_call.get(source, 0.0) + seconds - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_call[source] = time.monotonic()


def _safe_get(source: str, url: str, params: dict, headers: dict | None = None) -> requests.Response:
    try:
        return requests.get(url, params=params, headers=headers or {}, timeout=60)
    except requests.RequestException as e:  # message may contain the full URL (with key): drop it
        raise FetchError(f"{source}: network error ({type(e).__name__})") from None


def _scrub(text: str) -> str:
    for secret in (config.ALPHA_VANTAGE_API_KEY, config.FRED_API_KEY, config.EDGAR_USER_AGENT):
        if secret:
            text = text.replace(secret, "[redacted]")
    return text


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- Alpha Vantage
def av_cache_path(function: str, symbol: str, extra: str = "") -> Path:
    name = symbol.upper() + (f"__{extra}" if extra else "")
    return CACHE / "alpha_vantage" / function / f"{name}.json"


def _ledger_path() -> Path:
    return CACHE / "alpha_vantage" / "_ledger.json"


def av_requests_today() -> int:
    p = _ledger_path()
    ledger = json.loads(p.read_text()) if p.exists() else {}
    return ledger.get(datetime.now(ET).date().isoformat(), 0)


def _ledger_add() -> None:
    p = _ledger_path()
    ledger = json.loads(p.read_text()) if p.exists() else {}
    day = datetime.now(ET).date().isoformat()
    ledger[day] = ledger.get(day, 0) + 1
    _write_json(p, ledger)


def av_get(function: str, symbol: str = "", *, extra_params: dict | None = None, cache_extra: str = "",
           budget: int = AV_DAILY_LIMIT) -> tuple[str, dict | None]:
    """Return (status, data). status: 'cached' | 'fetched' | 'av_message' | 'over_budget'.
    For 'av_message', data = {"message_key": ..., "message": ...} (scrubbed, not cached)."""
    path = av_cache_path(function, symbol or function, cache_extra)
    if path.exists():
        return "cached", json.loads(path.read_text(encoding="utf-8"))
    if not config.ALPHA_VANTAGE_API_KEY:
        raise FetchError("ALPHA_VANTAGE_API_KEY is not set in .env")
    if av_requests_today() >= min(budget, AV_DAILY_LIMIT):
        return "over_budget", None
    params = {"function": function, **({"symbol": symbol} if symbol else {}), **(extra_params or {}),
              "apikey": config.ALPHA_VANTAGE_API_KEY}
    _space("av", AV_SPACING_S)
    _ledger_add()            # counted before sending, so a failed request still counts (conservative)
    resp = _safe_get("alpha_vantage", AV_URL, params)
    if resp.status_code != 200:
        raise FetchError(f"alpha_vantage {function} {symbol}: HTTP {resp.status_code}")
    try:
        data = resp.json()
    except ValueError:
        # some endpoints may return CSV; keep the raw text
        data = {"_raw_text": resp.text}
    if isinstance(data, dict):
        for k in AV_ERROR_KEYS:
            if k in data and len(data) <= 2:
                return "av_message", {"message_key": k, "message": _scrub(str(data[k]))}
    _write_json(path, {"_fetched_at": datetime.now(ET).isoformat(timespec="seconds"),
                       "_request": {k: v for k, v in params.items() if k != "apikey"}, "response": data})
    return "fetched", json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- SEC EDGAR
def edgar_get(url: str, *, as_text: bool = False):
    """GET an EDGAR URL with the .env User-Agent; cached by URL hash. Returns parsed JSON or text."""
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    path = CACHE / "edgar" / (key + (".txt" if as_text else ".json"))
    if path.exists():
        raw = path.read_text(encoding="utf-8")
        return raw if as_text else json.loads(raw)
    if not config.EDGAR_USER_AGENT:
        raise FetchError("EDGAR_USER_AGENT is not set in .env")
    _space("edgar", EDGAR_SPACING_S)
    resp = _safe_get("edgar", url, {}, headers={"User-Agent": config.EDGAR_USER_AGENT,
                                                "Accept-Encoding": "gzip, deflate"})
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise FetchError(f"edgar: HTTP {resp.status_code} for {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(resp.text, encoding="utf-8")
    (CACHE / "edgar" / "_index.jsonl").open("a", encoding="utf-8").write(
        json.dumps({"file": path.name, "url": url, "fetched_at": datetime.now(ET).isoformat(timespec="seconds")}) + "\n")
    return resp.text if as_text else resp.json()


# ---------------------------------------------------------------- FRED
def fred_observations(series_id: str, *, observation_start: str, realtime_start: str, realtime_end: str,
                      tag: str) -> dict:
    """FRED observations for a fixed real-time window; cached as data/cache/fred/<SERIES>__<tag>.json."""
    path = CACHE / "fred" / f"{series_id}__{tag}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if not config.FRED_API_KEY:
        raise FetchError("FRED_API_KEY is not set in .env")
    params = {"series_id": series_id, "file_type": "json", "observation_start": observation_start,
              "realtime_start": realtime_start, "realtime_end": realtime_end, "api_key": config.FRED_API_KEY}
    _space("fred", FRED_SPACING_S)
    resp = _safe_get("fred", FRED_URL, params)
    if resp.status_code != 200:
        raise FetchError(f"fred {series_id}: HTTP {resp.status_code}")
    data = resp.json()
    _write_json(path, {"_fetched_at": datetime.now(ET).isoformat(timespec="seconds"),
                       "_request": {k: v for k, v in params.items() if k != "api_key"}, "response": data})
    return json.loads(path.read_text(encoding="utf-8"))
