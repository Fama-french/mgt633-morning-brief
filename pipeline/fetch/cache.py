"""Cached, rate-limited HTTP for the fetchers (Issue #3). Owner: Karl.

Shared by alpha_vantage.py, edgar.py and fred.py. Same layout as data/calibration/common.py (Issue #1), which
becomes a thin import of this module when #1 merges, so there is one implementation.

Rules (CLAUDE.md §3, §5; data/README.md):
  * Every successful response is saved under data/cache/<source>/ (git-ignored) and is NEVER fetched again.
    Re-running any fetch therefore makes 0 new API calls for what is already cached.
  * Alpha Vantage: a ledger (data/cache/alpha_vantage/_ledger.json) counts every request sent per US/Eastern
    calendar day. Sending stops at the daily budget (default and maximum 25, the documented free limit). One key
    only; no key pooling. A request is counted BEFORE it is sent, so a failed request still counts.
    The free per-minute limit is undocumented, so requests are spaced AV_SPACING_S apart.
    Replies that are messages instead of data (HTTP 200 with "Information", "Note" or "Error Message", e.g. the
    premium-endpoint notice or a rate-limit notice) are NOT cached, so they are never mistaken for data.
  * SEC EDGAR: User-Agent from .env (EDGAR_USER_AGENT); <= 5 requests/second (SEC's limit is 10).
  * FRED: key from .env.
  * Secrets come only from pipeline.config (which reads .env). They never appear in cache files, cache file names,
    printed output or exception messages: URLs with keys are never printed, and library exceptions (whose text can
    contain the URL) are replaced by their type name.
  * Files are written to a temporary name and then renamed, so an interrupted run never leaves a half-written cache file.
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

AV_URL = "https://www.alphavantage.co/query"
FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
AV_DAILY_LIMIT = 25           # documented free limit (alphavantage.co/support, read 2026-12-12)
AV_SPACING_S = 15.0           # free per-minute limit is undocumented: stay well under any plausible one
EDGAR_SPACING_S = 0.2         # <= 5 req/s (SEC fair-access limit is 10 req/s)
FRED_SPACING_S = 0.6
AV_MESSAGE_KEYS = ("Information", "Note", "Error Message")

_last_call: dict[str, float] = {}
network_calls = 0             # requests actually sent in this process (tests and the re-run check read it)


class FetchError(RuntimeError):
    """Raised with a message that never contains a URL with a key, or a secret."""


def _space(source: str, seconds: float) -> None:
    wait = _last_call.get(source, 0.0) + seconds - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_call[source] = time.monotonic()


def _safe_get(source: str, url: str, params: dict, headers: dict | None = None) -> requests.Response:
    global network_calls
    network_calls += 1
    try:
        return requests.get(url, params=params, headers=headers or {}, timeout=60)
    except requests.RequestException as e:  # message may contain the full URL (with key): drop it
        raise FetchError(f"{source}: network error ({type(e).__name__})") from None


def scrub(text: str) -> str:
    for secret in (config.ALPHA_VANTAGE_API_KEY, config.FRED_API_KEY, config.EDGAR_USER_AGENT):
        if secret:
            text = text.replace(secret, "[redacted]")
    return text


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    tmp.replace(path)


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- Alpha Vantage
def av_cache_path(function: str, symbol: str, extra: str = "") -> Path:
    name = symbol.upper() + (f"__{extra}" if extra else "")
    return CACHE / "alpha_vantage" / function / f"{name}.json"


def _ledger_path() -> Path:
    return CACHE / "alpha_vantage" / "_ledger.json"


def _ledger() -> dict:
    p = _ledger_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def av_requests_today() -> int:
    return _ledger().get(datetime.now(ET).date().isoformat(), 0)


def _ledger_add() -> None:
    ledger = _ledger()
    day = datetime.now(ET).date().isoformat()
    ledger[day] = ledger.get(day, 0) + 1
    write_json(_ledger_path(), ledger)


def av_get(function: str, symbol: str = "", *, extra_params: dict | None = None, cache_extra: str = "",
           budget: int = AV_DAILY_LIMIT) -> tuple[str, dict | None]:
    """Return (status, data). status: 'cached' | 'fetched' | 'av_message' | 'over_budget'.
    For cached/fetched, data = {"_fetched_at", "_request" (no key), "response"}.
    For 'av_message', data = {"message_key", "message"} (scrubbed; not cached)."""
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
        data = {"_raw_text": resp.text}
    if isinstance(data, dict):
        for k in AV_MESSAGE_KEYS:
            if k in data and len(data) <= 2:
                return "av_message", {"message_key": k, "message": scrub(str(data[k]))}
    write_json(path, {"_fetched_at": datetime.now(ET).isoformat(timespec="seconds"),
                      "_request": {k: v for k, v in params.items() if k != "apikey"}, "response": data})
    return "fetched", json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- SEC EDGAR
def edgar_cache_path(url: str, as_text: bool) -> Path:
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    return CACHE / "edgar" / (key + (".txt" if as_text else ".json"))


def edgar_get(url: str, *, as_text: bool = False):
    """GET an EDGAR URL with the .env User-Agent; cached by URL hash (index in data/cache/edgar/_index.jsonl).
    Returns parsed JSON or text; None on HTTP 404 (not cached)."""
    path = edgar_cache_path(url, as_text)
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
    data = resp.text
    if not as_text:
        try:  # validate BEFORE caching: an HTML error page served with 200 must never be cached as JSON
            data = json.loads(resp.text)
        except ValueError:
            raise FetchError(f"edgar: response for {url} is not valid JSON (not cached)") from None
    _write_text(path, resp.text)
    with (CACHE / "edgar" / "_index.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"file": path.name, "url": url,
                            "fetched_at": datetime.now(ET).isoformat(timespec="seconds")}) + "\n")
    return data


# ---------------------------------------------------------------- FRED
def fred_cache_path(series_id: str, tag: str) -> Path:
    return CACHE / "fred" / f"{series_id}__{tag}.json"


def fred_observations(series_id: str, *, observation_start: str, realtime_start: str, realtime_end: str,
                      tag: str) -> dict:
    """FRED observations for a fixed real-time window; cached as data/cache/fred/<SERIES>__<tag>.json."""
    path = fred_cache_path(series_id, tag)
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
    write_json(path, {"_fetched_at": datetime.now(ET).isoformat(timespec="seconds"),
                      "_request": {k: v for k, v in params.items() if k != "api_key"}, "response": data})
    return json.loads(path.read_text(encoding="utf-8"))
