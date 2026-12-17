"""Self-check for pipeline/brief (issue #9). Owner: Leo.

    python -m pipeline.brief.check            # offline: context + JSON parsing + schema routing (no AI call)
    python -m pipeline.brief.check --live     # also makes ONE real call on the fixture (uses your Claude Code login)
    python -m pipeline.brief.check --live --model claude-haiku-5-5 --backend claude_code

Runs on the hand-made fixture in pipeline/brief/fixtures/mini/ (fictional tickers, made-up numbers), never on
live data. --live output goes to a temp folder, not runs/: a fixture run is not evidence for the report.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import yaml

from pipeline import config
from pipeline.brief.context import build_context
from pipeline.brief.generate import generate_brief, parse_brief
from pipeline.verify.router import verify_and_route

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "mini"
AS_OF = "2026-12-10T06:00:00-05:00"
PID = "fixture_reader"


def load_fixture() -> tuple[dict, list[dict], dict]:
    snapshot = {
        "manifest": json.loads((FIXTURE / "manifest.json").read_text(encoding="utf-8")),
        "sources": [json.loads(l) for l in (FIXTURE / "sources.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()],
        "prices": {}, "corporate_actions": {}, "macro": {},
    }
    events = json.loads((FIXTURE / "events.json").read_text(encoding="utf-8"))
    profile = yaml.safe_load((FIXTURE / "profile.yaml").read_text(encoding="utf-8"))
    return snapshot, events, profile


GOOD_ITEM = {
    "rank": 1, "event_id": "drop:PRRX:2026-12-09",
    "headline": "PRRX fell 12.4% while its index fell 1.1%",
    "why_it_matters": "Covered name, company-specific move.",
    "facts": [{"text": "PRRX closed at 8.42, down 12.4%.", "source_ids": ["price:PRRX"],
               "figures": [{"label": "close", "value": 8.42, "unit": "USD", "source_id": "price:PRRX", "field": "close@2026-12-09"},
                           {"label": "pct_change", "value": -12.4, "unit": "%", "source_id": "price:PRRX", "field": "pct@2026-12-09"}]}],
    "interpretation": {"text": "No explanation was found before the close.", "source_ids": [], "confidence": "low"},
    "check_next": ["Read the 8-K filed after the close."],
}


def good_reply(**changes) -> dict:
    reply = {"profile_id": PID, "as_of": AS_OF, "items": [GOOD_ITEM], "left_out": [], "quiet_tickers": ["BLSM"]}
    reply.update(changes)
    return reply


def route(text: str) -> tuple[dict, list[str], dict]:
    snapshot, events, _ = load_fixture()
    brief, errors = parse_brief(text, profile_id=PID, as_of=AS_OF)
    return brief, errors, verify_and_route(brief, snapshot, events)


def schema_failed(item: dict) -> bool:
    return any(c["check"] == "schema" and not c["passed"] for c in item.get("checks", []))


# ---- checks ----------------------------------------------------------------------------------
def check_context() -> None:
    snapshot, events, profile = load_fixture()
    prompt, stats = build_context(snapshot, events, profile)
    assert "news:fixture-future" in stats["sources_after_as_of_ignored"], stats
    assert "news:fixture-future" not in prompt, "a source published after as_of reached the prompt"
    assert "news:fixture-mega" not in prompt, "an out-of-universe ticker reached the prompt"
    assert "macro:BAMLC0A0CM" not in prompt, "a macro series the reader doesn't follow reached the prompt"
    assert "macro:DGS10" in prompt and "edgar:fixture-prrx-8k" in prompt
    assert stats["events_sent"] == ["drop:PRRX:2026-12-09"]
    assert "daily_drop_pct" not in prompt, "thresholds should not be shown to the writer"
    # The injected document must not be able to close our tags or open a fake document.
    body = prompt.split("<documents>\n", 1)[1]
    assert body.count("</document>") == stats["sources_sent"], "a document closed its own tag"
    assert body.count("</documents>") == 1 and '<document source_id="fake"' not in body
    assert "&lt;/document>" in body


def check_test_tickers() -> None:
    """Planted test tickers reach the prompt like ordinary tickers, and the model is never told they are tests."""
    snapshot, events, profile = load_fixture()
    profile = json.loads(json.dumps(profile))
    profile["universe"]["test_tickers"] = ["MEGA"]
    prompt, _ = build_context(snapshot, events, profile)
    assert "news:fixture-mega" in prompt, "a planted test ticker's document did not reach the prompt"
    assert "test_tickers" not in prompt, "the prompt tells the model which tickers are planted tests"
    shown = json.loads(prompt.split("<reader_profile>\n", 1)[1].split("\n</reader_profile>", 1)[0])
    assert "MEGA" in shown["universe"]["tickers"], shown["universe"]


def check_valid_reply() -> None:
    brief, errors, verified = route(json.dumps(good_reply()))
    assert errors == [], errors
    assert not schema_failed(verified["items"][0])
    assert brief["quiet_tickers"] == ["BLSM"]


def check_fenced_and_prose() -> None:
    for text in ["```json\n" + json.dumps(good_reply()) + "\n```",
                 "Here is the brief:\n" + json.dumps(good_reply()) + "\nHope this helps."]:
        _, errors, _ = route(text)
        assert errors == [], errors


def check_not_json() -> None:
    for text in ["", "Sorry, I can't help with that.", '{"profile_id": "x", "items": [', "[1, 2, 3]"]:
        brief, errors, verified = route(text)
        assert errors, text
        assert len(verified["items"]) == 1 and verified["items"][0]["status"] == "needs_review", text
        assert verified["summary"] == {"published": 0, "needs_review": 1}


def check_bad_item_isolated() -> None:
    bad_missing_facts = {k: v for k, v in GOOD_ITEM.items() if k != "facts"} | {"rank": 2}
    bad_extra_field = GOOD_ITEM | {"rank": 3, "recommendation": "buy"}
    bad_confidence = GOOD_ITEM | {"rank": 4, "interpretation": {**GOOD_ITEM["interpretation"], "confidence": "certain"}}
    bad_string_facts = GOOD_ITEM | {"rank": 5, "facts": ["PRRX fell"]}
    reply = good_reply(items=[GOOD_ITEM, bad_missing_facts, bad_extra_field, bad_confidence, bad_string_facts])
    _, errors, verified = route(json.dumps(reply))
    flags = [schema_failed(i) for i in verified["items"]]
    assert flags == [False, True, True, True, True], flags
    assert all(i["status"] == "needs_review" for i in verified["items"][1:])
    assert any("recommendation" in e for e in errors), errors


def check_model_cannot_prefill_checks() -> None:
    sneaky = GOOD_ITEM | {"checks": [{"check": "numbers", "passed": True, "detail": ""}], "status": "published"}
    _, _, verified = route(json.dumps(good_reply(items=[sneaky])))
    item = verified["items"][0]
    assert schema_failed(item) and item["status"] == "needs_review"
    assert not any(c["check"] == "numbers" and c["passed"] for c in item["checks"])


def check_top_level_repairs() -> None:
    reply = good_reply(profile_id="someone_else", left_out=[{"source_id": "x"}, {"source_id": "y", "reason": "r"}],
                       extra_key=1)
    reply.pop("quiet_tickers")
    brief, errors, _ = route(json.dumps(reply))
    assert brief["profile_id"] == PID and brief["quiet_tickers"] == []
    assert brief["left_out"] == [{"source_id": "y", "reason": "r"}]
    assert "extra_key" not in brief and len(errors) >= 3, errors


def check_too_many_items() -> None:
    items = [GOOD_ITEM | {"rank": min(i, 5)} for i in range(1, 7)]
    _, errors, verified = route(json.dumps(good_reply(items=items)))
    assert len(verified["items"]) == 6 and schema_failed(verified["items"][5])
    assert any("maximum is 5" in e for e in errors)


def check_openrouter_slugs() -> None:
    from pipeline.brief.llm import openrouter_slug
    assert openrouter_slug("claude-opus-5-5") == "anthropic/claude-opus-5.5"
    assert openrouter_slug("claude-haiku-5-5") == "anthropic/claude-haiku-5.5"
    assert openrouter_slug("anthropic/claude-sonnet-5.5") == "anthropic/claude-sonnet-5.5"
    try:
        openrouter_slug("anthropic/claude-opus-5.5:online")
    except ValueError:
        return
    raise AssertionError("a web-search (:online) model variant was allowed")


OFFLINE = [check_openrouter_slugs, check_context, check_test_tickers, check_valid_reply, check_fenced_and_prose, check_not_json, check_bad_item_isolated,
           check_model_cannot_prefill_checks, check_top_level_repairs, check_too_many_items]


def run_live(backend: str, model: str, prompt_version: str) -> int:
    snapshot, events, profile = load_fixture()
    brief, run_log, prompt_text, raw = generate_brief(snapshot, events, profile, backend=backend, model=model,
                                                      prompt_version=prompt_version)
    verified = verify_and_route(brief, snapshot, events)
    out = Path(tempfile.mkdtemp(prefix="brief_check_"))
    for name, content in [("prompt.txt", prompt_text), ("raw_reply.txt", raw),
                          ("brief.json", json.dumps(brief, indent=2)), ("verified.json", json.dumps(verified, indent=2)),
                          ("run_log.json", json.dumps(run_log, indent=2))]:
        (out / name).write_text(content, encoding="utf-8")
    print(f"live: backend={backend} model={model} schema_ok={run_log['schema_ok']} items={len(brief['items'])} "
          f"tokens in/out/cache_read/cache_write={run_log['input_tokens']}/{run_log['output_tokens']}/"
          f"{run_log['cache_read_tokens']}/{run_log['cache_write_tokens']} cost_usd={run_log['cost_usd']} "
          f"({run_log.get('cost_source')}) duration_s={run_log['duration_s']} "
          f"provider={run_log.get('provider')} finish={run_log.get('finish_reason')}")
    for e in run_log["schema_errors"]:
        print("  schema:", e)
    print(f"  outputs: {out}")
    return 0 if run_log["schema_ok"] else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="also make one real AI call on the fixture")
    ap.add_argument("--backend", default=config.DEFAULT_BACKEND, choices=["claude_code", "openrouter"])
    ap.add_argument("--model", default=config.DEFAULT_MODEL)
    ap.add_argument("--prompt-version", default=config.PROMPT_VERSION)
    args = ap.parse_args()

    failed = 0
    for fn in OFFLINE:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"{len(OFFLINE) - failed}/{len(OFFLINE)} offline checks passed")
    if args.live and not failed:
        failed += run_live(args.backend, args.model, args.prompt_version)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
