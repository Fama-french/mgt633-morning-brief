"""Build the per-reader prompt, call Claude, parse and validate the JSON brief (Contract 3). Owner: Leo.

A bad reply never crashes the run:
  - reply is not JSON at all  -> one placeholder item explaining that, routed to needs_review
  - an item breaks the schema -> that item gets a failed "schema" check and goes to needs_review;
                                 the valid items still go through the verifier as normal
  - top-level problems        -> fixed to a safe default (e.g. left_out = []) and listed in run_log.schema_errors
The "schema" check is attached here, before pipeline/verify runs; the router keeps it (docs/architecture.md, Contract 4).

Offline self-check: python -m pipeline.brief.check   (see pipeline/README.md)
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from functools import lru_cache

from jsonschema import Draft202012Validator

from pipeline import config
from pipeline.brief.context import build_context
from pipeline.brief.llm import call_claude

SCHEMA_PATH = config.ROOT / "pipeline" / "brief" / "brief_schema.json"
MAX_ERRORS_PER_ITEM = 5


def generate_brief(snapshot: dict, events: list[dict], profile: dict, *, backend: str, model: str,
                   prompt_version: str) -> tuple[dict, dict, str, str]:
    """Return (brief, run_log, full_prompt_text, raw_reply)."""
    system_prompt = (config.PROMPTS / f"system_{prompt_version}.md").read_text(encoding="utf-8")
    user_prompt, context_stats = build_context(snapshot, events, profile)

    raw_reply, usage = call_claude(system_prompt, user_prompt, model=model, backend=backend)

    date = snapshot["manifest"]["as_of"][:10]
    brief, schema_errors = parse_brief(raw_reply, profile_id=profile["profile_id"],
                                       as_of=snapshot["manifest"]["as_of"])
    run_dir = f"runs/{date}/{profile['profile_id']}"
    run_log = {
        "run_id": f"{date}-{profile['profile_id']}-{uuid.uuid4().hex[:6]}",
        "date": date,
        "profile_id": profile["profile_id"],
        "backend": backend, "model": model, "prompt_version": prompt_version,
        "ran_at": datetime.now(timezone.utc).isoformat(),
        **usage,
        "prompt_path": f"{run_dir}/prompt.txt",
        "raw_reply_path": f"{run_dir}/raw_reply.txt",
        "schema_ok": not schema_errors,
        "schema_errors": schema_errors,
        "context": context_stats,
    }
    full_prompt = f"=== SYSTEM ===\n{system_prompt}\n\n=== USER ===\n{user_prompt}"
    return brief, run_log, full_prompt, raw_reply


# ---- parsing & validation ----------------------------------------------------------------------

@lru_cache(maxsize=1)
def _validators() -> tuple[Draft202012Validator, Draft202012Validator, Draft202012Validator]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    # Item and left_out validators keep the $defs so their $refs resolve.
    item = {"$defs": schema["$defs"], **schema["$defs"]["item"]}
    left_out = {"$defs": schema["$defs"], **schema["$defs"]["left_out"]}
    return Draft202012Validator(schema), Draft202012Validator(item), Draft202012Validator(left_out)


def _errors(validator: Draft202012Validator, obj) -> list[str]:
    out = []
    for e in sorted(validator.iter_errors(obj), key=lambda e: list(e.absolute_path)):
        where = "/".join(str(p) for p in e.absolute_path) or "(root)"
        out.append(f"{where}: {e.message[:200]}")
    return out


def extract_json(text: str):
    """Return the JSON object in the reply, or raise ValueError. Accepts a bare object or one ```json fence."""
    text = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("no JSON object found in the reply")
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError as e:
            raise ValueError(f"reply is not valid JSON: {e}") from None


def _schema_check(errors: list[str]) -> dict:
    shown = errors[:MAX_ERRORS_PER_ITEM]
    more = f" (+{len(errors) - len(shown)} more)" if len(errors) > len(shown) else ""
    return {"check": "schema", "passed": False, "detail": "; ".join(shown) + more}


def _placeholder_item(reason: str) -> dict:
    return {"rank": 1, "event_id": None, "headline": "The AI's reply could not be read",
            "why_it_matters": "The brief for this reader was not produced. A person should look at the raw reply "
                              "(Behind the scenes) or re-run.",
            "facts": [], "interpretation": None, "check_next": [],
            "checks": [_schema_check([reason])]}


def parse_brief(text: str, *, profile_id: str, as_of: str) -> tuple[dict, list[str]]:
    """Return (brief, schema_errors). Never raises on bad model output."""
    shell = {"profile_id": profile_id, "as_of": as_of, "items": [], "left_out": [], "quiet_tickers": []}
    try:
        data = extract_json(text)
    except ValueError as e:
        return {**shell, "items": [_placeholder_item(str(e))]}, [str(e)]
    if not isinstance(data, dict):
        reason = f"reply is JSON but not an object (got {type(data).__name__})"
        return {**shell, "items": [_placeholder_item(reason)]}, [reason]

    full_v, item_v, left_out_v = _validators()
    errors: list[str] = []

    # Top level, everything except the items (those are judged one by one below).
    # Unknown top-level keys are reported and dropped; bad left_out entries are reported and dropped.
    errors += _errors(full_v, {**data, "items": []})
    brief = dict(shell)
    for key in ("profile_id", "as_of"):
        if key in data and data[key] != shell[key]:
            errors.append(f"{key}: model wrote {data[key]!r}, expected {shell[key]!r}; kept the expected value")
    if isinstance(data.get("quiet_tickers"), list):
        brief["quiet_tickers"] = [t for t in data["quiet_tickers"] if isinstance(t, str)]
    if isinstance(data.get("left_out"), list):
        brief["left_out"] = [lo for lo in data["left_out"] if not _errors(left_out_v, lo)]

    items = data.get("items")
    if not isinstance(items, list):
        reason = "items: missing or not a list"
        errors.append(reason)
        brief["items"] = [_placeholder_item(reason)]
        return brief, errors

    if len(items) > 5:
        errors.append(f"items: {len(items)} items, the maximum is 5 (all kept; extra ones go to review)")
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            reason = f"items/{i}: not an object"
            errors.append(reason)
            brief["items"].append({**_placeholder_item(reason), "rank": i + 1})
            continue
        item_errors = _errors(item_v, item)
        if i >= 5:
            item_errors.append(f"over the 5-item limit (position {i + 1})")
        item = dict(item)
        item.pop("checks", None)        # the model may not pre-fill our checks
        item.pop("status", None)
        if item_errors:
            errors += [f"items/{i}/{e}" for e in item_errors]
            item.setdefault("headline", f"(item {i + 1} has no headline)")
            item["checks"] = [_schema_check(item_errors)]
        brief["items"].append(item)
    return brief, errors
