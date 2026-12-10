"""Build the per-reader prompt, call Claude, parse the JSON brief (Contract 3). Owner: Leo."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from pipeline import config
from pipeline.brief.context import build_context
from pipeline.brief.llm import call_claude


def generate_brief(snapshot: dict, events: list[dict], profile: dict, *, backend: str, model: str,
                   prompt_version: str) -> tuple[dict, dict, str]:
    """Return (brief, run_log, full_prompt_text)."""
    system_prompt = (config.PROMPTS / f"system_{prompt_version}.md").read_text(encoding="utf-8")
    user_prompt = build_context(snapshot, events, profile)

    text, usage = call_claude(system_prompt, user_prompt, model=model, backend=backend)
    brief = parse_brief(text)

    run_log = {
        "run_id": f"{snapshot['manifest']['as_of'][:10]}-{profile['profile_id']}-{uuid.uuid4().hex[:6]}",
        "date": snapshot["manifest"]["as_of"][:10],
        "profile_id": profile["profile_id"],
        "backend": backend, "model": model, "prompt_version": prompt_version,
        "ran_at": datetime.now(timezone.utc).isoformat(),
        **usage,
        "prompt_path": f"runs/{snapshot['manifest']['as_of'][:10]}/{profile['profile_id']}/prompt.txt",
    }
    full_prompt = f"=== SYSTEM ===\n{system_prompt}\n\n=== USER ===\n{user_prompt}"
    return brief, run_log, full_prompt


def parse_brief(text: str) -> dict:
    """Extract the JSON object from the model's reply and validate it against brief_schema.json.
    TODO (Leo): jsonschema validation; on failure return {"items": [], "error": ...} so verify flags it."""
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])
