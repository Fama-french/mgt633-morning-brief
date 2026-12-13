"""Orchestrator: snapshot -> events -> per-reader brief -> verify -> runs/.  Owner: Leo.

Usage:
    python -m pipeline.run_morning --date 2026-12-10 --profile all
    python -m pipeline.run_morning --date 2026-12-10 --profile maya_oil_gas --model claude-sonnet-5-5
"""
from __future__ import annotations

import argparse
import json

import yaml

from pipeline import config
from pipeline.brief.generate import generate_brief
from pipeline.detect.events import detect_events
from pipeline.fetch.snapshot import load_snapshot
from pipeline.verify.router import verify_and_route


def load_profiles(which: str) -> list[dict]:
    files = sorted(config.PROFILES.glob("*.yaml"))
    profiles = [yaml.safe_load(f.read_text(encoding="utf-8")) for f in files]
    return profiles if which == "all" else [p for p in profiles if p["profile_id"] == which]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="snapshot date, e.g. 2026-12-10")
    ap.add_argument("--profile", default="all")
    ap.add_argument("--backend", default=config.DEFAULT_BACKEND, choices=["claude_code", "openrouter"])
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--prompt-version", default=config.PROMPT_VERSION)
    args = ap.parse_args()

    snapshot = load_snapshot(args.date)
    events = detect_events(snapshot)

    day_dir = config.RUNS / args.date
    day_dir.mkdir(parents=True, exist_ok=True)
    (day_dir / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")

    for profile in load_profiles(args.profile):
        out_dir = day_dir / profile["profile_id"]
        out_dir.mkdir(parents=True, exist_ok=True)

        brief, run_log, prompt_text, raw_reply = generate_brief(
            snapshot, events, profile,
            backend=args.backend, model=args.model, prompt_version=args.prompt_version,
        )
        verified = verify_and_route(brief, snapshot, events)

        (out_dir / "prompt.txt").write_text(prompt_text, encoding="utf-8")
        (out_dir / "raw_reply.txt").write_text(raw_reply, encoding="utf-8")
        (out_dir / "brief.json").write_text(json.dumps(brief, indent=2), encoding="utf-8")
        (out_dir / "verified.json").write_text(json.dumps(verified, indent=2), encoding="utf-8")
        (out_dir / "run_log.json").write_text(json.dumps(run_log, indent=2), encoding="utf-8")

        config.COST_LOGS.mkdir(parents=True, exist_ok=True)
        with open(config.COST_LOGS / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(run_log) + "\n")

        s = verified.get("summary", {})
        print(f"[{profile['profile_id']}] published={s.get('published')} needs_review={s.get('needs_review')} "
              f"tokens in/out={run_log['input_tokens']}/{run_log['output_tokens']} "
              f"schema_ok={run_log['schema_ok']}")


if __name__ == "__main__":
    main()
