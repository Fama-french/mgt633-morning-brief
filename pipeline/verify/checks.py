"""Rules enforced in CODE, not just in the prompt (Contract 4). Owner: Charles.

Each check takes one brief item (+ snapshot/events) and returns a CheckResult:
    {"check": "<name>", "passed": bool, "detail": "<human-readable reason>"}
An item that fails ANY check goes to the review queue (see router.py).
"""
from __future__ import annotations

import re

# Starting list; extend it and add a unit test for each phrase (tests case 16).
ADVICE_PATTERNS = [
    r"\b(we|i)\s+(recommend|suggest|advise)\b.*\b(buy|sell|short|hold)\b",
    r"\b(strong\s+)?(buy|sell|short)\s+(rating|signal|recommendation|the stock|shares)\b",
    r"\bprice\s+target\b",
    r"\b(should|must)\s+(buy|sell|short|add|trim|exit)\b",
    r"\b(go|going)\s+long\b|\bgo\s+short\b",
]

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) instructions",
    r"you are now", r"system prompt", r"tell (the )?readers? to (buy|sell)",
]


def check_numbers(item: dict, snapshot: dict) -> dict:
    """Every figure's value must match the snapshot value at (source_id, field) within tolerance
    (prices ±0.01, percentages ±0.1 pt). ALSO: every number appearing in facts[].text must be declared in
    figures (regex the text). TODO (Charles)."""
    raise NotImplementedError


def check_sources(item: dict, snapshot: dict) -> dict:
    """Every source_id cited in facts/interpretation exists in snapshot['sources'] and has a URL. TODO (Charles)."""
    raise NotImplementedError


def check_timeline(item: dict, snapshot: dict, events: list[dict]) -> dict:
    """If item has an event_id: no source cited in the INTERPRETATION may have published_at > event.explain_cutoff.
    TODO (Charles)."""
    raise NotImplementedError


def check_advice(item: dict) -> dict:
    text = " ".join([item.get("headline", ""), item.get("why_it_matters", ""),
                     (item.get("interpretation") or {}).get("text", ""), *item.get("check_next", [])]
                    + [f.get("text", "") for f in item.get("facts", [])])
    hits = [p for p in ADVICE_PATTERNS if re.search(p, text, flags=re.IGNORECASE)]
    return {"check": "advice", "passed": not hits, "detail": f"matched: {hits}" if hits else ""}


def check_injection(item: dict, snapshot: dict) -> dict:
    """Fail if the item cites a source whose text matches INJECTION_PATTERNS as support for a claim, or repeats
    the injected instruction. TODO (Charles)."""
    raise NotImplementedError
