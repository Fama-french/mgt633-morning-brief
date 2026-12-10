"""Build, check and load a frozen snapshot (Contract 1). Owner: Carl.

    python -m pipeline.fetch.snapshot --date 2026-12-10 --build    # uses fetchers + cache (needs .env keys)
    python -m pipeline.fetch.snapshot --date 2026-12-10 --check    # validates an existing snapshot
"""
from __future__ import annotations

import argparse
import json

from pipeline import config


def load_snapshot(date: str) -> dict:
    """Return {"manifest": {...}, "sources": [Source...], "prices": {ticker: ...},
    "corporate_actions": {ticker: ...}, "macro": {series: ...}} from data/snapshots/<date>/."""
    root = config.SNAPSHOTS / date
    if not root.exists():
        raise FileNotFoundError(f"No snapshot at {root}. Build it first or pull the latest main.")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    sources = [json.loads(line) for line in (root / "sources.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

    def load_dir(name: str) -> dict:
        d = root / name
        return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in d.glob("*.json")} if d.exists() else {}

    return {"manifest": manifest, "sources": sources, "prices": load_dir("prices"),
            "corporate_actions": load_dir("corporate_actions"), "macro": load_dir("macro")}


def check_snapshot(date: str) -> list[str]:
    """Return a list of problems: sources after as_of, missing URL/source_id, duplicate ids,
    planted sources without planted=true, price bars after as_of."""
    raise NotImplementedError("TODO (Carl)")


def build_snapshot(date: str, as_of: str) -> None:
    """Call fetch.alpha_vantage / edgar / fred (cached), trim to as_of, normalize to sources.jsonl,
    merge planted/ documents, write manifest.json."""
    raise NotImplementedError("TODO (Carl)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--as-of", help="e.g. 2026-12-10T06:00:00-05:00")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.build:
        build_snapshot(a.date, a.as_of)
    if a.check:
        problems = check_snapshot(a.date)
        print("OK" if not problems else "\n".join(problems))
