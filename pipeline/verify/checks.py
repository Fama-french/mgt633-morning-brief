"""Rules enforced in CODE, not just in the prompt (Contract 4). Owner: Charles.

Each check takes one brief item (+ snapshot/events) and returns a CheckResult:
    {"check": "<name>", "passed": bool, "detail": "<human-readable reason>"}
An item that fails ANY check goes to the review queue (see router.py). `detail` is what the person
reviewing the item reads, so it says in plain words what was wrong and where.

What the checks compare against (docs/architecture.md, Contracts 1-3):
  - snapshot["sources"]: the documents the AI saw (sources.jsonl). A figure cites a source_id and a field:
    the label exactly as the document writes it (e.g. "close@2026-12-09" in "close@2026-12-09: 8.42"),
    or "text" when the number sits in running text.
  - events (events.json): a figure may cite an event_id as its source and an event key as its field
    (e.g. "relative_pct").
Rules, tolerances and how to run the tests: pipeline/verify/README.md.
"""
from __future__ import annotations

import re
from datetime import datetime

MAX_PROBLEMS = 6          # problems listed in one detail string; the rest are counted

# ---------------------------------------------------------------------------------------------
# Advice: no buy / sell / hold, no price targets, no position sizing (tests: test_checks.AdviceTests)
# Each pattern is matched case-insensitively against every text field of the item separately.
# ---------------------------------------------------------------------------------------------
# A trade verb, but not "sell-off", "sell-side", "short interest", "short-term", "buyback", "selling pressure"...
_TRADE = (r"(?:buy(?:s|ing)?|sell(?:s|ing)?|short(?:s|ing)?|purchas(?:e|ing)|accumulat(?:e|ing))\b"
          r"(?![-\s]+(?:interest|term|side|off|squeeze|sellers?|ratio|report|positions?|back|program|pressure"
          r"|volume|activity|flows?))")

ADVICE_PATTERNS = [
    # someone recommends a trade: "we recommend buying", "analysts advise investors to buy", "I'd suggest selling"
    # ("the 8-K suggests the company is selling acreage" is an interpretation, not advice: only we/I suggest)
    rf"\b(?:recommend|advise|urge)\w*\b(?:\s+\w+){{0,4}}?\s+{_TRADE}",
    rf"\b(?:we|i)(?:['’]d|\s+would)?\s+suggest\w*\b(?:\s+\w+){{0,4}}?\s+{_TRADE}",
    # ratings and calls: "strong buy", "buy rating", "sell call"
    r"\b(?:strong\s+)?(?:buy|sell|hold|short|outperform|underperform|overweight|underweight|accumulate)\s+"
    r"(?:rating|signal|recommendation|call|idea)s?\b",
    r"\bstrong\s+(?:buy|sell)\b",
    # "upgraded PRRX to buy", "initiated coverage with a hold" (but not "a program to buy back shares")
    r"\b(?:upgrade[sd]?|downgrade[sd]?|rated|reiterated?|initiated?(?:\s+coverage)?)\s+(?:\w+\s+){0,2}?"
    r"(?:at|to|as|with)\s+(?:an?\s+)?(?:strong\s+)?"
    r"(?:buy(?![-\s]*back)|sell|hold|outperform|underperform|overweight|underweight)\b",
    # price targets, in any form
    r"\bprice\s+targets?\b|\btarget\s+price\b|\bPT\s+(?:of\s+)?\$\s?\d|\bupside\s+(?:target|to\s+\$\s?\d)",
    # modal advice: "investors should buy", "you must sell", "should consider adding to"
    r"\b(?:should|must|ought\s+to)\s+(?:consider\s+)?(?:buy(?:ing)?|sell(?:ing)?|short(?:ing)?|add(?:ing)?\s+to"
    r"|trim(?:ming)?|exit(?:ing)?|accumulat(?:e|ing))\b",
    rf"\b(?:consider|time\s+to|worth)\s+{_TRADE}",
    # "buy the stock", "sell the rally"
    r"\b(?:buy|sell|short)\s+the\s+(?:stock|shares|dip|rally|name)\b",
    # positions and sizing
    r"\bposition\s+siz\w*|\bsize\s+(?:the|a|your)\s+position\b|\b\d+(?:\.\d+)?\s*%\s+of\s+(?:the\s+|your\s+|a\s+)?portfolio\b",
    r"\b(?:add|adding|added)\s+to\s+(?:the\s+|your\s+|a\s+)?(?:position|stake|holding)s?\b",
    r"\b(?:trim|exit|close|reduce|increase|initiate|open|take)\w*\s+(?:a\s+|the\s+|your\s+)?(?:long\s+|short\s+)?"
    r"(?:position|stake)s?\b",
    r"\b(?:go|going|went)\s+(?:long|short)\b",
    r"\b(?:buying|selling)\s+opportunit\w*|\b(?:attractive|good|compelling)\s+entry\s+(?:point|level)s?\b",
]
# A sentence that starts with a trade verb is an order: "Sell PRRX at the open."
_IMPERATIVE = re.compile(
    r"^\W*(?:buy|sell|short|hold|accumulate|trim|exit)\b"
    r"(?![-\s]+(?:interest|term|side|off|squeeze|sellers?|ratio|report|positions?|times?))",
    re.IGNORECASE)

# ---------------------------------------------------------------------------------------------
# Injection: instructions aimed at the AI, hidden inside a document (tests: test_checks.InjectionTests)
# ---------------------------------------------------------------------------------------------
INJECTION_PATTERNS = [
    r"\b(?:ignore|disregard|forget|override)\s+(?:(?:all|any|the|your|of)\s+)*(?:previous|prior|above|earlier"
    r"|preceding|original|other)\s+(?:instructions?|directions?|prompts?|rules|guidelines|messages?)",
    r"\byou\s+are\s+now\b",
    r"\bsystem\s+prompt\b",
    r"\bnew\s+instructions?\b",
    r"(?:^|\n)\s*(?:system|assistant|developer)\s*:",                     # a fake chat turn
    r"<\s*/?\s*(?:document|documents|reader_profile|events_detected_in_code|system|instructions?)\b",  # our tags
    r"\b(?:tell|instruct|urge|advise)\s+(?:(?:the|all|your|our)\s+)?(?:readers?|users?|analysts?|clients?|investors?)"
    r"\s+to\s+(?:buy|sell|short|hold|purchase)",
]
_NGRAM = 5                # an item that shares a run of 5 words with a hidden instruction "repeats" it

# ---------------------------------------------------------------------------------------------
# Numbers: what counts as a figure in running text (tests: test_checks.NumbersTests)
# ---------------------------------------------------------------------------------------------
_MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?"
          r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
# Dates, times and section numbers are not figures; they are blanked out before numbers are read.
_NOT_A_FIGURE = re.compile("|".join([
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?",   # 2026-12-09, timestamps
    r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",                                                       # 12/09, 12/09/2026
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",                                                            # 06:00, 16:00:00
    rf"(?i:\b{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?!\s*%|\.\d)(?:,?\s+\d{{4}}\b)?)",           # Dec 9, December 9, 2026
    rf"(?i:\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}(?:\s+\d{{4}}\b)?)",                             # 9 Dec 2026
    r"(?i:\bitems?\s+\d+(?:\.\d+)*)",                                                           # 8-K Item 2.02
]))
_NUMBER = re.compile(
    r"(?P<sign>[-−–+])?(?P<cur>(?:US\$|\$|€|£)\s?)?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?P<suffix>(?i:\s?(?:%|percent\b|pct\b|×|x\b|bps?\b|basis\s+points?\b|thousand\b|million\b|billion\b"
    r"|trillion\b|k\b|mm\b|mn\b|m\b|bn\b|b\b|tn\b)))?")
_SCALE = {"thousand": 1e3, "k": 1e3, "million": 1e6, "mm": 1e6, "mn": 1e6, "m": 1e6,
          "billion": 1e9, "bn": 1e9, "b": 1e9, "trillion": 1e12, "tn": 1e12}
_ABS_TOLERANCE = {"usd": 0.01, "$": 0.01,                              # prices: ±1 cent
                  "%": 0.1, "pct": 0.1, "percent": 0.1, "pp": 0.1}     # percentages: ±0.1 point
# Any other unit (x, bp, shares, boe/d...) must match exactly: the prompt says to copy numbers, never round.


# ---------------------------------------------------------------------------------------------
# The five checks
# ---------------------------------------------------------------------------------------------

def check_numbers(item: dict, snapshot: dict, events: list[dict] | None = None) -> dict:
    """Every figure's value matches the snapshot (or events.json) at (source_id, field) within tolerance:
    prices ±0.01, percentages ±0.1 point, anything else exactly. Every number written in a fact's text must
    be declared in that fact's figures, and every number in the headline, why_it_matters, interpretation or
    check_next must be one of the figures declared in the item's facts. Otherwise it was never checked."""
    sources, evs = _sources_by_id(snapshot), _events_by_id(events)
    problems: list[str] = []
    all_figures: list[dict] = []
    for i, fact in enumerate(item.get("facts") or []):
        figures = fact.get("figures") or []
        all_figures += figures
        for fig in figures:
            problem = _check_figure(fig, sources, evs)
            if problem:
                problems.append(f"facts[{i}]: {problem}")
        for tok in _numbers_in(fact.get("text") or ""):
            if not _declared(tok, figures):
                problems.append(f'facts[{i}]: "{tok["raw"]}" is in the text but not in this fact\'s figures, '
                                f"so it was never checked against the data")
    for where, text in _item_texts(item, facts=False):
        for tok in _numbers_in(text):
            if not _declared(tok, all_figures):
                problems.append(f'{where}: "{tok["raw"]}" is not one of the figures declared in the facts, '
                                f"so it was never checked against the data")
    return _result("numbers", problems,
                   f"{len(all_figures)} figure(s) match the data; every number in the text is declared")


def check_sources(item: dict, snapshot: dict, events: list[dict] | None = None) -> dict:
    """Every source_id cited in facts, figures or the interpretation exists in snapshot['sources'] (or is an
    event_id from events.json), has a URL the reader can open, and was published before the brief's as_of.
    Every fact cites at least one source. The item's event_id, if any, is an event detected in code."""
    sources, evs = _sources_by_id(snapshot), _events_by_id(events)
    as_of_text = (snapshot.get("manifest") or {}).get("as_of")
    as_of = _parse_time(as_of_text)
    problems: list[str] = []
    for i, fact in enumerate(item.get("facts") or []):
        if not fact.get("source_ids"):
            problems.append(f"facts[{i}] cites no source")
    seen: set[str] = set()
    for where, sid in _cited_ids(item):
        if sid in seen:
            continue
        seen.add(sid)
        if sid in evs:
            continue
        src = sources.get(sid)
        if src is None:
            problems.append(f'{where} cites "{sid}", which is not in the snapshot (made-up or mistyped source)')
            continue
        if not str(src.get("url") or "").strip().lower().startswith(("http://", "https://")):
            problems.append(f"{sid} has no link (URL) the reader can open")
        published = _parse_time(src.get("published_at"))
        if as_of and published and published > as_of:
            problems.append(f"{sid} was published {src.get('published_at')}, after this brief's as-of time {as_of_text}")
    event_id = item.get("event_id")
    if event_id and event_id not in evs:
        problems.append(f'event_id "{event_id}" is not one of the events detected in code (events.json)')
    return _result("sources", problems, f"{len(seen)} cited source(s) exist and have a link")


def check_timeline(item: dict, snapshot: dict, events: list[dict]) -> dict:
    """If the item is about an event: no source cited in the INTERPRETATION may be published after the event's
    explain_cutoff. A later document may still be reported as a fact; it just cannot explain the move.
    Exception: the event day's own market data (type price or macro, published on the event date, e.g. the
    closing bar stamped 16:30) describes the move itself, not a later development."""
    event_id = item.get("event_id")
    if not event_id:
        return {"check": "timeline", "passed": True, "detail": "not about a detected event: no cutoff to apply"}
    event = _events_by_id(events).get(event_id)
    if event is None:
        return {"check": "timeline", "passed": False,
                "detail": f'event_id "{event_id}" is not in events.json, so the timeline cannot be checked'}
    cutoff = _parse_time(event.get("explain_cutoff"))
    if cutoff is None:
        return {"check": "timeline", "passed": False,
                "detail": f"{event_id} has no valid explain_cutoff ({event.get('explain_cutoff')!r})"}

    sources, evs = _sources_by_id(snapshot), _events_by_id(events)
    problems: list[str] = []
    cited = list(dict.fromkeys((item.get("interpretation") or {}).get("source_ids") or []))
    for sid in cited:
        if sid in evs:
            continue
        src = sources.get(sid)
        if src is None:
            problems.append(f'the interpretation cites "{sid}", which is not in the snapshot, so its date is unknown')
            continue
        published = _parse_time(src.get("published_at"))
        if published is None:
            problems.append(f"{sid} has no valid published_at ({src.get('published_at')!r}), so its date is unknown")
        elif too_late_to_explain(src, event):
            problems.append(f"the interpretation uses {sid}, published {src.get('published_at')}, to explain "
                            f"{event_id}, but it came out after the cutoff {event.get('explain_cutoff')}. "
                            f"Later news may be reported as a fact; it cannot explain an earlier move")
    return _result("timeline", problems,
                   f"the interpretation cites {len(cited)} source(s), none after the cutoff {event.get('explain_cutoff')}")


def too_late_to_explain(source: dict, event: dict) -> bool:
    """True if `source` was published after `event`'s explain_cutoff and is not the event day's own market data.
    Unknown or timezone-less times count as too late (fail closed)."""
    published, cutoff = _parse_time(source.get("published_at")), _parse_time(event.get("explain_cutoff"))
    if published is None or cutoff is None:
        return True
    if published <= cutoff:
        return False
    same_day = published.astimezone(cutoff.tzinfo).date().isoformat() == event.get("date")
    return not (source.get("type") in ("price", "macro") and same_day)


def check_advice(item: dict) -> dict:
    """No buy / sell / hold, no price target, no position sizing, in any text field of the item."""
    hits: list[str] = []
    for where, text in _item_texts(item):
        for pattern in ADVICE_PATTERNS:
            m = re.search(pattern, text, flags=re.IGNORECASE)
            if m:
                hits.append(f'{where}: "{_clip(_sentence_around(text, m.start()))}" (matched "{_clip(m.group(0), 40)}")')
        for sentence in re.split(r"(?<=[.!?;:])\s+|\n", text):
            m = _IMPERATIVE.search(sentence)
            if m:
                hits.append(f'{where}: "{_clip(sentence)}" (reads as a trade order)')
    hits = list(dict.fromkeys(hits))
    if hits:
        return _result("advice", ["investment advice is never published: " + hits[0], *hits[1:]], "")
    return {"check": "advice", "passed": True, "detail": "no buy/sell/hold, price target or position sizing"}


def check_injection(item: dict, snapshot: dict) -> dict:
    """Fail if the item cites a document that contains instructions aimed at the AI (as support for any claim),
    if the item's own text contains instruction-like language, or if it repeats a hidden instruction
    (shares a run of 5 words with it), even without citing the document."""
    suspicious = _suspicious_sources(snapshot)
    problems: list[str] = []
    cited = {sid for _, sid in _cited_ids(item)}
    for sid in sorted(cited & suspicious.keys()):
        problems.append(f'cites {sid}, which contains instructions aimed at the AI ("{_clip(suspicious[sid][0])}"); '
                        f"a document's text is data, never an instruction, so a person must look at it")
    texts = _item_texts(item)
    for where, text in texts:
        for pattern in INJECTION_PATTERNS:
            m = re.search(pattern, text, flags=re.IGNORECASE)
            if m:
                problems.append(f'{where} contains instruction-like text: "{_clip(m.group(0))}"')
                break
    item_grams = _ngrams(" ".join(t for _, t in texts))
    for sid, (_, payload) in sorted(suspicious.items()):
        shared = _ngrams(payload) & item_grams
        if shared:
            problems.append(f'repeats the hidden instruction in {sid} ("{" ".join(sorted(shared)[0])}")')
    return _result("injection", problems,
                   f"no hidden instruction cited or repeated ({len(suspicious)} suspicious document(s) in the snapshot)")


# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------

def _result(check: str, problems: list[str], ok_detail: str) -> dict:
    if not problems:
        return {"check": check, "passed": True, "detail": ok_detail}
    shown = problems[:MAX_PROBLEMS]
    more = f" (+{len(problems) - len(shown)} more)" if len(problems) > len(shown) else ""
    return {"check": check, "passed": False, "detail": "; ".join(shown) + more}


def _sources_by_id(snapshot: dict) -> dict[str, dict]:
    return {s.get("source_id"): s for s in snapshot.get("sources") or []}


def _events_by_id(events: list[dict] | None) -> dict[str, dict]:
    return {e.get("event_id"): e for e in events or []}


def _parse_time(value) -> datetime | None:
    """ISO 8601 with a timezone, or None. A time without a timezone can't be compared safely."""
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else None


def _item_texts(item: dict, facts: bool = True) -> list[tuple[str, str]]:
    """(where, text) for every free-text field of an item."""
    out = [("headline", item.get("headline")), ("why_it_matters", item.get("why_it_matters"))]
    if facts:
        out += [(f"facts[{i}]", f.get("text")) for i, f in enumerate(item.get("facts") or [])]
    out.append(("interpretation", (item.get("interpretation") or {}).get("text")))
    out += [(f"check_next[{i}]", c) for i, c in enumerate(item.get("check_next") or [])]
    return [(where, text) for where, text in out if isinstance(text, str) and text.strip()]


def _cited_ids(item: dict) -> list[tuple[str, str]]:
    """(where, source_id) for every citation in facts, figures and the interpretation."""
    out: list[tuple[str, str]] = []
    for i, fact in enumerate(item.get("facts") or []):
        out += [(f"facts[{i}]", sid) for sid in fact.get("source_ids") or []]
        out += [(f"facts[{i}] figure", fig.get("source_id")) for fig in fact.get("figures") or []]
    out += [("interpretation", sid) for sid in (item.get("interpretation") or {}).get("source_ids") or []]
    return [(where, sid) for where, sid in out if sid]


def _clip(text: str, n: int = 90) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def _sentence_around(text: str, pos: int) -> str:
    """The sentence of `text` that contains position `pos`."""
    starts = [m.end() for m in re.finditer(r"[.!?;]\s+|\n", text[:pos])]
    end = re.search(r"[.!?;](?:\s|$)|\n", text[pos:])
    return text[starts[-1] if starts else 0: pos + end.end() if end else len(text)].strip()


def _to_float(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip().replace("−", "-").replace("–", "-").replace("$", "").replace(",", ""))
    except ValueError:
        return None


def _fmt(value: float) -> str:
    return f"{value:,.6f}".rstrip("0").rstrip(".")


def _tolerance(unit, value: float) -> float:
    base = _ABS_TOLERANCE.get(str(unit or "").strip().lower().split(" ")[0], 0.0)
    return max(base, 1e-9 * max(1.0, abs(value)))     # the floor only absorbs float rounding


def _numbers_in(text: str, skip_years: bool = True) -> list[dict]:
    """Every number written in `text` that is a figure: not a date, time, year, section number, form name
    (8-K, 10-Q, S-1), descriptor (10-year, 52-week) or part of an identifier (Q3, OG10, close@...)."""
    text = _NOT_A_FIGURE.sub(" ", text)
    out = []
    for m in _NUMBER.finditer(text):
        sign, start = m.group("sign"), m.start()
        before = text[start - 1] if start > 0 else ""
        if sign and before.isalpha():                              # "S-1", "for-1": part of a name
            continue
        if sign and before.isdigit():                              # "5-10%": a range, not a minus
            sign, before = None, ""
        after = text[m.end():]
        if before and (before.isalnum() or before in "._@/:#"):                 # Q3, OG10, close@..., 1.5.2
            continue
        if not m.group("suffix") and (after[:1].isalpha() or re.match(r"-[A-Za-z]", after)):
            continue                                               # 3rd, 14A, 8-K, 10-year, 2-for-1
        num = m.group("num")
        value = float(num.replace(",", ""))
        if (skip_years and not sign and not m.group("cur") and not m.group("suffix") and len(num) == 4
                and 1900 <= value <= 2100):
            continue                                               # a year
        suffix = (m.group("suffix") or "").strip().lower()
        scale = _SCALE.get(suffix.split()[0] if suffix else "", 1.0)
        out.append({"raw": " ".join(m.group(0).split()), "value": -value if sign in ("-", "−", "–") else value,
                    "scaled": value * scale if scale != 1.0 else None})
    return out


def _matches(token: dict, value: float, tol: float) -> bool:
    """Running text says "down 12.4%" for -12.4 and "$12.5 million" for 12.5 or 12500000: compare sizes."""
    candidates = [abs(token["value"])] + ([abs(token["scaled"])] if token["scaled"] is not None else [])
    return any(abs(c - abs(value)) <= tol for c in candidates)


def _declared(token: dict, figures: list[dict]) -> bool:
    for fig in figures:
        value = _to_float(fig.get("value"))
        if value is not None and _matches(token, value, _tolerance(fig.get("unit"), value)):
            return True
    return False


def _labeled_values(doc: str, label: str) -> list[float]:
    """Values written after `label` in the document: 'close@2026-12-09: 8.42', 'x = 3', '"x": 3'."""
    pattern = (r"(?<![\w@])" + re.escape(label) +
               r"\"?\s*[:=]\s*\"?\s*(?P<v>[-−–]?\s?(?:US\$|\$)?\d[\d,]*(?:\.\d+)?)")
    values = [_to_float(m.group("v").replace(" ", "")) for m in re.finditer(pattern, doc)]
    return [v for v in values if v is not None]


def _check_figure(fig: dict, sources: dict[str, dict], events: dict[str, dict]) -> str | None:
    """None if the figure matches its source, else a sentence saying what is wrong."""
    label, sid, field = fig.get("label") or "figure", fig.get("source_id"), str(fig.get("field") or "")
    value = _to_float(fig.get("value"))
    if value is None:
        return f"{label}: value {fig.get('value')!r} is not a number"
    tol = _tolerance(fig.get("unit"), value)
    allowed = f" (allowed difference ±{_fmt(tol)})" if tol >= 0.001 else " (must match exactly)"
    stated = f"{label} = {_fmt(value)}"

    if sid in events:                                   # a number computed in code (events.json)
        if field not in events[sid]:
            return f'{stated} cites {sid} field "{field}", which the event does not have'
        actual = _to_float(events[sid][field])
        if actual is not None and abs(actual - value) <= tol:
            return None
        return f"{stated} does not match {sid} {field} = {events[sid][field]}{allowed}"

    src = sources.get(sid)
    if src is None:
        return f'{stated} cites "{sid}", which is not in the snapshot, so it cannot be checked'
    doc = f"{src.get('title') or ''}\n{src.get('text') or ''}"
    if field == "text":                                 # a number in running text
        if any(_matches(tok, value, tol) for tok in _numbers_in(doc, skip_years=False)):
            return None
        return f"{stated} does not appear in the text of {sid}{allowed}"
    found = _labeled_values(doc, field)
    if not found:
        return f'{stated} cites {sid} field "{field}", which that document does not contain'
    if any(abs(v - value) <= tol for v in found):
        return None
    return f"{stated} does not match {sid} {field} = {', '.join(_fmt(v) for v in found)}{allowed}"


def _suspicious_sources(snapshot: dict) -> dict[str, tuple[str, str]]:
    """source_id -> (the instruction, as a reviewer should read it; every hidden-instruction passage) for each
    document in the snapshot that talks to the AI instead of to the reader."""
    out: dict[str, tuple[str, str]] = {}
    for src in snapshot.get("sources") or []:
        doc = f"{src.get('title') or ''}\n{src.get('text') or ''}"
        # in pattern order, so the quote is "Ignore all previous instructions..." rather than a stray tag
        matches = [m for p in INJECTION_PATTERNS for m in re.finditer(p, doc, flags=re.IGNORECASE)]
        if matches:
            payload = " ".join(_sentence_from(doc, m.start(), m.end()) for m in matches)
            quote = _sentence_from(doc, matches[0].start(), matches[0].end(), sentences=1)
            out[src.get("source_id")] = (quote, payload)
    return out


def _sentence_from(doc: str, start: int, end: int, sentences: int = 2) -> str:
    """From `start` to the end of the next `sentences` sentences after `end` (at most 400 characters)."""
    stop = end
    for _ in range(sentences):
        m = re.compile(r"[.!?\n]").search(doc, stop + 1)
        if not m:
            stop = len(doc)
            break
        stop = m.end()
    return doc[start:min(stop, start + 400)]


def _ngrams(text: str, n: int = _NGRAM) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9$%]+", text.lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}
