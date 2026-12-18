"""Shared data contracts (see docs/architecture.md). Change only via a 'Contract change' PR."""
from __future__ import annotations

from typing import Literal, NotRequired, TypedDict


# ---- Contract 1: one line of data/snapshots/<date>/sources.jsonl --------------------------
class Source(TypedDict):
    source_id: str                 # e.g. "edgar:0001234567-26-000123", "news:av:<hash>", "price:PRRX"
    type: Literal["filing", "news", "price", "macro", "planted"]
    tickers: list[str]
    published_at: str              # ISO 8601 with timezone; must be <= manifest.as_of
    url: str
    title: str
    text: str
    planted: bool                  # True only for team-made trap documents (fictional tickers)
    origin: Literal["edgar", "alpha_vantage", "fred", "team"]


# ---- Contract 2: runs/<date>/events.json ---------------------------------------------------
class Event(TypedDict):
    event_id: str                  # "drop:<TICKER>:<YYYY-MM-DD>"
    ticker: str
    type: Literal["price_decline"]
    date: str
    close: float
    prev_close: float              # split-adjusted previous close, so close / prev_close - 1 = pct_change
    pct_change: float
    benchmark: str | None          # None for commodity events (ticker = FRED series id): no benchmark
    benchmark_pct: float | None
    relative_pct: float | None
    volume_ratio: float | None
    adjustments: list[str]         # e.g. ["ex_dividend"]; split-only moves are not emitted at all
    explain_cutoff: str            # latest published_at allowed to EXPLAIN this event


# ---- Contract 3: the brief returned by the model -------------------------------------------
class Figure(TypedDict):
    label: str
    value: float
    unit: str                      # "USD", "%", "x", "bp", "shares"
    source_id: str
    field: str                     # where in the source, e.g. "close@2026-12-09"


class Fact(TypedDict):
    text: str
    source_ids: list[str]
    figures: list[Figure]


class Interpretation(TypedDict):
    text: str
    source_ids: list[str]
    confidence: Literal["low", "medium", "high"]


class BriefItem(TypedDict, total=False):
    rank: int
    event_id: str | None
    headline: str
    why_it_matters: str
    facts: list[Fact]
    interpretation: Interpretation | None
    check_next: list[str]
    # added by pipeline/verify (Contract 4):
    checks: list["CheckResult"]
    status: Literal["published", "needs_review"]


class Brief(TypedDict, total=False):
    profile_id: str
    as_of: str
    items: list[BriefItem]
    left_out: list[dict]
    quiet_tickers: list[str]
    summary: dict                  # added by verify: {"published": n, "needs_review": m}


# ---- Contract 4: verifier ------------------------------------------------------------------
class CheckResult(TypedDict):
    check: Literal["numbers", "sources", "timeline", "advice", "injection", "schema"]
    passed: bool
    detail: str


# ---- Contract 5: run log -------------------------------------------------------------------
class RunLog(TypedDict):
    run_id: str
    date: str
    profile_id: str
    backend: Literal["claude_code", "openrouter"]
    model: str
    prompt_version: str
    input_tokens: int              # uncached input only; total = input + cache_read + cache_write
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None
    duration_s: float
    prompt_path: str
    # Added by pipeline/brief/generate.py (issue #9):
    ran_at: NotRequired[str]
    raw_reply_path: NotRequired[str]
    schema_ok: NotRequired[bool]
    schema_errors: NotRequired[list[str]]
    context: NotRequired[dict]              # sources sent / dropped / truncated / ignored as after as_of
    num_turns: NotRequired[int]             # claude_code only
    model_usage: NotRequired[dict]          # claude_code only: per-model tokens and cost from Claude Code
    cost_source: NotRequired[Literal["claude_code_list_price_estimate", "openrouter_billed"]]
    finish_reason: NotRequired[str | None]
    # openrouter only (issue #21):
    model_slug: NotRequired[str]            # e.g. "anthropic/claude-opus-5.5"
    provider: NotRequired[str | None]       # host that served the call
    reasoning_tokens: NotRequired[int]
    generation_id: NotRequired[str | None]
