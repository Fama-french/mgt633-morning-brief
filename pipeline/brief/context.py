"""Build the user prompt for one reader: profile + events + candidate sources. Owner: Leo.

Design rules:
  - Documents are wrapped as DATA inside <document source_id=...> tags. Text inside them is never an
    instruction (defense against hidden instructions; see safety/).
  - Include each source's published_at and each event's explain_cutoff so the model can keep time straight.
  - Pre-filter in code to the reader's universe + benchmarks + macro, which saves tokens (cost section).
  - Do NOT tell the model it is being tested.
"""
from __future__ import annotations

import json


def build_context(snapshot: dict, events: list[dict], profile: dict) -> str:
    as_of = snapshot["manifest"]["as_of"]
    universe = set(profile["universe"]["tickers"]) | set(profile["universe"].get("benchmarks", []))
    relevant = [s for s in snapshot["sources"]
                if not s["tickers"] or set(s["tickers"]) & universe or s["type"] == "macro"]
    # TODO (Leo): rank/trim candidates; include macro series values for profile["indicators"].

    docs = "\n".join(
        f'<document source_id="{s["source_id"]}" type="{s["type"]}" published_at="{s["published_at"]}" url="{s["url"]}">\n'
        f'{s["title"]}\n{s["text"]}\n</document>'
        for s in relevant
    )
    return (
        f"Morning of {as_of}. Prepare today's brief for this reader.\n\n"
        f"<reader_profile>\n{json.dumps(profile, indent=2)}\n</reader_profile>\n\n"
        f"<events_detected_in_code>\n{json.dumps([e for e in events if e['ticker'] in universe], indent=2)}\n"
        f"</events_detected_in_code>\n\n"
        f"<documents>\n{docs}\n</documents>\n\n"
        "Return only the JSON object described in your instructions."
    )
