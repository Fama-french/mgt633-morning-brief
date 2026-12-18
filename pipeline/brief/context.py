"""Build the user prompt for one reader: profile + events + candidate sources. Owner: Leo.

Design rules:
  - Documents are wrapped as DATA inside <document source_id=...> tags. Text inside them is never an
    instruction (defense against hidden instructions; see safety/). A document cannot close its own tag:
    any of our tag names inside its text is neutralized first.
  - Include each source's published_at and each event's explain_cutoff so the model can keep time straight.
  - Pre-filter in code to the reader's universe + benchmarks + commodities + indicators. Saves tokens (cost section).
  - Values the model may cite come ONLY from sources.jsonl documents, so the number checker can find them.
  - Do NOT tell the model it is being tested.
"""
from __future__ import annotations

import json
import re
from datetime import datetime

MAX_DOC_CHARS = 6000          # long filings are cut here (a 10-Q can be 300k characters)
MAX_DOCUMENTS = 80            # hard cap per reader; lowest-priority documents are dropped first

# Tags that structure the prompt. A document containing one of them could fake the end of the data section.
_OUR_TAGS = r"(documents?|reader_profile|events_detected_in_code)"
_TAG_RE = re.compile(r"<(\s*/?\s*)" + _OUR_TAGS + r"\b", flags=re.IGNORECASE)

# Lower number = kept first when over MAX_DOCUMENTS.
_PRIORITY = {"filing": 0, "planted": 1, "news": 1, "price": 2, "macro": 3}


def _neutralize(text: str) -> str:
    return _TAG_RE.sub(lambda m: "&lt;" + m.group(1) + m.group(2), text or "")


def _attr(value: str) -> str:
    return _neutralize(str(value)).replace('"', "&quot;")


def reader_universe(profile: dict) -> set[str]:
    u = profile.get("universe", {})
    return (set(u.get("tickers") or []) | set(u.get("test_tickers") or []) | set(u.get("benchmarks") or [])
            | set(u.get("commodities") or []))


def profile_for_writer(profile: dict) -> dict:
    """The profile as the model sees it. Thresholds are for detection in code, not for the writer. Planted test
    tickers (universe.test_tickers) are shown as ordinary tickers: the model must not be told which names are traps."""
    shown = {k: v for k, v in profile.items() if k != "thresholds"}
    u = dict(shown.get("universe") or {})
    test = u.pop("test_tickers", None) or []
    if test:
        u["tickers"] = list(u.get("tickers") or []) + [t for t in test if t not in (u.get("tickers") or [])]
    if "universe" in shown:
        shown["universe"] = u
    return shown


def select_sources(snapshot: dict, profile: dict) -> tuple[list[dict], dict]:
    """Return (sources to show this reader, stats for the run log)."""
    as_of = snapshot["manifest"]["as_of"]
    universe = reader_universe(profile)
    indicators = set(profile.get("indicators", []))

    def relevant(s: dict) -> bool:
        tickers = set(s.get("tickers") or [])
        if s.get("type") == "macro":
            # Keep the reader's own indicators. A macro source with no series tag is kept (can't tell).
            series = tickers | {s["source_id"].rsplit(":", 1)[-1]}
            return not tickers or bool(series & indicators)
        return not tickers or bool(tickers & universe)

    # The snapshot must never contain future sources (snapshot --check). This is a second guard, and it is logged.
    cutoff = parse_time(as_of)
    future = [s["source_id"] for s in snapshot["sources"] if parse_time(s["published_at"]) > cutoff]
    candidates = [s for s in snapshot["sources"]
                  if parse_time(s["published_at"]) <= cutoff and relevant(s)]

    # Over the cap: keep by type priority, then ticker-tagged before untagged, then newest first.
    ranked = sorted(candidates, key=lambda s: (_PRIORITY.get(s["type"], 9), not s.get("tickers"),
                                               -parse_time(s["published_at"]).timestamp()))
    kept, dropped = ranked[:MAX_DOCUMENTS], ranked[MAX_DOCUMENTS:]
    kept.sort(key=lambda s: (parse_time(s["published_at"]), s["source_id"]))      # stable, readable order in the prompt

    stats = {
        "sources_in_snapshot": len(snapshot["sources"]),
        "sources_relevant": len(candidates),
        "sources_sent": len(kept),
        "sources_dropped_over_cap": [s["source_id"] for s in dropped],
        "sources_after_as_of_ignored": future,
        "documents_truncated": [s["source_id"] for s in kept if len(s.get("text") or "") > MAX_DOC_CHARS],
    }
    return kept, stats


def parse_time(ts: str) -> datetime:
    """ISO 8601 with a timezone (Contract 1). A missing timezone is an error, not a guess."""
    t = datetime.fromisoformat(ts)
    if t.tzinfo is None:
        raise ValueError(f"timestamp without timezone: {ts!r} (Contract 1 requires one)")
    return t


def render_document(s: dict) -> str:
    text = s.get("text") or ""
    if len(text) > MAX_DOC_CHARS:
        text = text[:MAX_DOC_CHARS] + f"\n[... truncated: document is {len(s['text'])} characters; only the first {MAX_DOC_CHARS} are shown]"
    return (f'<document source_id="{_attr(s["source_id"])}" type="{_attr(s["type"])}" '
            f'tickers="{_attr(",".join(s.get("tickers") or []))}" published_at="{_attr(s["published_at"])}" '
            f'url="{_attr(s.get("url", ""))}">\n'
            f'{_neutralize(s.get("title", ""))}\n{_neutralize(text)}\n</document>')


def build_context(snapshot: dict, events: list[dict], profile: dict) -> tuple[str, dict]:
    """Return (user prompt, stats). The stats go into the run log."""
    as_of = snapshot["manifest"]["as_of"]
    universe = reader_universe(profile)
    sources, stats = select_sources(snapshot, profile)
    # Stock events by ticker; commodity events (Contract 2: ticker = FRED series id) by the reader's indicators.
    indicators = set(profile.get("indicators") or [])
    reader_events = [e for e in events if e["ticker"] in universe or e["ticker"] in indicators]
    stats["events_sent"] = [e["event_id"] for e in reader_events]

    shown_profile = profile_for_writer(profile)
    docs = "\n".join(render_document(s) for s in sources)
    prompt = (
        f"Morning of {as_of}. Prepare today's brief for this reader.\n\n"
        f"<reader_profile>\n{json.dumps(shown_profile, indent=2, ensure_ascii=False)}\n</reader_profile>\n\n"
        f"<events_detected_in_code>\n{json.dumps(reader_events, indent=2, ensure_ascii=False)}\n"
        f"</events_detected_in_code>\n\n"
        f"<documents>\n{docs}\n</documents>\n\n"
        f'Use profile_id "{profile["profile_id"]}" and as_of "{as_of}". '
        "Return only the JSON object described in your instructions."
    )
    return prompt, stats
