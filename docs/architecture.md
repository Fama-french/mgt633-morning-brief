# Architecture & data contracts

These contracts let five people (and their agents) build in parallel. **Change them only with a PR that
updates this file and says "Contract change"** (see CLAUDE.md).

## Pipeline

```
python -m pipeline.run_morning --date 2026-12-10 --profile all [--backend claude_code|api] [--model ...]

1. LOAD     data/snapshots/<date>/sources.jsonl + prices/ + corporate_actions/ + macro/   (pipeline/fetch/snapshot.py)
2. DETECT   events.json: price declines, adjusted for splits/dividends, vs sector ETF       (pipeline/detect/events.py)
3. CONTEXT  per reader: filter + rank candidate sources/events, build the prompt          (pipeline/brief/context.py)
4. BRIEF    Claude returns JSON matching brief_schema.json                                (pipeline/brief/generate.py, llm.py)
5. VERIFY   numbers / sources / timeline / advice / injection checks → route items         (pipeline/verify/)
6. SAVE     runs/<date>/<profile>/{prompt.txt, raw_reply.txt, brief.json, verified.json, run_log.json}
7. SHOW     app/app.py reads runs/ and displays
```

## Contract 1: the snapshot (`data/snapshots/<YYYY-MM-DD>/`)

```
manifest.json            {"as_of": "2026-12-10T06:00:00-05:00", "status": "final", "universe": [...],
                          "benchmarks": ["XOP", ...], "fetched_at": "...", "fetched_by": "<first name>", "notes": "..."}
prices/<TICKER>.json     daily OHLCV, only bars dated before as_of (raw Alpha Vantage JSON, trimmed)
corporate_actions/<TICKER>.json   {"splits": [{"date", "ratio"}], "dividends": [{"ex_date", "amount"}]}
macro/<SERIES_ID>.json   FRED observations as known at the END OF THE DAY BEFORE as_of (realtime_start/realtime_end =
                         that day; rule "day_before"), so nothing published after 06:00 on the morning can leak in
sources.jsonl            ONE LINE PER DOCUMENT, the only text the AI may see (see below)
planted/                 trap documents (same formats), fictional tickers, "planted": true
```
Planted tickers are listed in the reader's profile under `universe.test_tickers`. Detection and the brief treat them
like `universe.tickers` (the model is shown them as ordinary tickers); the snapshot builder ignores them, so no real
data is requested for them.

`sources.jsonl` line:
```json
{"source_id": "edgar:0001234567-26-000123", "type": "filing|news|price|macro|planted",
 "tickers": ["PRRX"], "published_at": "2026-12-09T17:45:00-05:00", "url": "https://...",
 "title": "8-K Item 2.02 ...", "text": "...", "planted": false, "origin": "edgar|alpha_vantage|fred|team"}
```
Rule: **no source with `published_at` > `as_of` may exist in a snapshot.**

`manifest.status` is `"final"` (built with `--final` from the signed profiles, every check passed; the only kind used
for graded runs and the report) or `"preliminary"` (any draft build, may have gaps; never committed under
`data/snapshots/`). The FRED date rule used is written in `manifest.notes`.

## Contract 2: events (`runs/<date>/events.json`)

```json
{"event_id": "drop:PRRX:2026-12-09", "ticker": "PRRX", "type": "price_decline", "date": "2026-12-09",
 "close": 8.42, "prev_close": 9.61, "pct_change": -12.4, "benchmark": "XOP", "benchmark_pct": -1.1,
 "relative_pct": -11.3, "volume_ratio": 4.0, "adjustments": [], "explain_cutoff": "2026-12-09T16:00:00-05:00"}
```
`adjustments` lists any split or ex-dividend on that date. A split-only "drop" is **not** emitted as an event.
`prev_close` is the **split-adjusted** previous close, so `close / prev_close - 1 = pct_change`; an ex-dividend drop is
measured as traded and flagged (`"ex_dividend"`), not subtracted.

**Commodity events** (WTI, Brent, Henry Hub): `ticker` and the id are the FRED series (`drop:DCOILWTICO:2026-12-08`,
never `WTI`, which is a stock), `benchmark`, `benchmark_pct` and `relative_pct` are `null`, `volume_ratio` is `null`,
and `prev_close` is the previous observation. A commodity event goes to every reader whose `indicators` list the series.
`explain_cutoff` is the latest time a source may be published and still be used to explain the event. One exception:
the event day's own market data (a `price` or `macro` document published on the event date, e.g. the closing bar stamped
16:30) describes the move itself, so it may be cited (`pipeline/verify/checks.py::too_late_to_explain`).

## Contract 3: the brief (`pipeline/brief/brief_schema.json`)

```json
{"profile_id": "maya_oil_gas", "as_of": "...", "items": [
  {"rank": 1, "event_id": "drop:PRRX:2026-12-09", "headline": "...", "why_it_matters": "...",
   "facts": [{"text": "...", "source_ids": ["price:PRRX"],
              "figures": [{"label": "close", "value": 8.42, "unit": "USD", "source_id": "price:PRRX", "field": "close@2026-12-09"}]}],
   "interpretation": {"text": "One possible explanation...", "source_ids": ["news:..."], "confidence": "low|medium|high"},
   "check_next": ["..."]}],
 "left_out": [{"source_id": "...", "reason": "..."}],
 "quiet_tickers": ["..."]}
```
Every number that appears in `facts[].text` must also appear in `facts[].figures`, and every number in `headline`,
`why_it_matters`, `interpretation.text` or `check_next` must be one of the item's declared figures, or the number checker
flags it. Dates, times, years and form names (8-K, Q3) are not figures. Rules: [pipeline/verify/README.md](../pipeline/verify/README.md).

Citation conventions (prompt v1 asks for these; the verifier checks against them):
- `source_id` is a `source_id` from `sources.jsonl`. **Exception:** a number taken from `events.json` (e.g. `relative_pct`)
  cites the `event_id` as `source_id` and the event key as `field` (e.g. `"field": "relative_pct"`).
- `field` is the label exactly as the document writes it (e.g. `close@2026-12-09`), or `"text"` when the number sits in running text.
- `unit` is `USD`, `%`, `x`, `bp`, `shares`, or the unit as the document writes it (e.g. `boe/d`). Percentage-point differences use `%`.

The JSON Schema is [pipeline/brief/brief_schema.json](../pipeline/brief/brief_schema.json) (`additionalProperties: false`
everywhere, so no field can carry unchecked text). `generate.parse_brief` validates the top level and **each item
separately**: an item that breaks the schema gets a failed `"schema"` check and goes to `needs_review`; a reply that is not
JSON at all becomes one placeholder item in `needs_review`. Nothing crashes.

## Contract 4: verified output (`runs/<date>/<profile>/verified.json`)

Same as the brief, plus per item: `"checks": [{"check": "numbers|sources|timeline|advice|injection", "passed": bool, "detail": "..."}]`
and `"status": "published|needs_review"`. Top level: `"summary": {"published": n, "needs_review": m}`.
A failed `"schema"` check may already be on an item when it reaches the verifier (added by `pipeline/brief/generate.py`).
The router keeps it and sends that item straight to `needs_review` without running the other checks, which assume a well-formed item.

## Contract 5: run log (`runs/<date>/<profile>/run_log.json`, also appended to `costs/logs/runs.jsonl`)

```json
{"run_id": "...", "date": "...", "profile_id": "...", "backend": "claude_code|openrouter", "model": "claude-opus-5-5",
 "prompt_version": "v1", "input_tokens": 0, "output_tokens": 0, "cache_read_tokens": 0, "cache_write_tokens": 0,
 "cost_usd": 0.0, "duration_s": 0.0, "prompt_path": "runs/.../prompt.txt"}
```
Token counts come from the model's own usage report, never estimated.
`input_tokens` is the **uncached** input only; total input = `input_tokens + cache_read_tokens + cache_write_tokens`.
Extra fields: `ran_at`, `raw_reply_path`, `schema_ok`, `schema_errors` (list), `context` (how many sources were sent,
dropped, truncated or ignored as after `as_of`), and for `claude_code` `num_turns` and `model_usage` (per-model breakdown
straight from Claude Code, which shows that no other model was called).
Both backends add `cost_source` (`claude_code_list_price_estimate`, not a bill, or `openrouter_billed`) and `finish_reason`.
`openrouter` also adds `model_slug`, `provider` (which host served the call), `reasoning_tokens` and `generation_id`
(look-up key on openrouter.ai/activity, to double-check a cost).
