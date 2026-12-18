"""Morning Brief: Streamlit app (reads runs/ and profiles/ only; no AI runs here). Owner: Lourdes.

    streamlit run app/app.py

Signed pages (D9): Brief (with a "Needs review" section), Behind the scenes, My profile.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
PROFILES = ROOT / "profiles"
SNAPSHOTS = ROOT / "data" / "snapshots"

st.set_page_config(page_title="Morning Brief", layout="wide")
st.title("Morning Brief")

dates = sorted([p.name for p in RUNS.iterdir() if p.is_dir()], reverse=True)
date = st.sidebar.selectbox("Morning", dates)
profiles_with_runs = sorted([p.name for p in (RUNS / date).iterdir() if p.is_dir()])
profile = st.sidebar.selectbox("Reader", profiles_with_runs)
page = st.sidebar.radio("Page", ["Brief", "Behind the scenes", "My profile"])


def source_urls(as_of_date: str) -> dict[str, str]:
    """source_id -> url. Prefers the dated snapshot (Contract 1); falls back to the flat
    pre-#4 data/snapshots/sources.jsonl so this keeps working against today's repo state."""
    for path in (SNAPSHOTS / as_of_date / "sources.jsonl", SNAPSHOTS / "sources.jsonl"):
        if not path.exists():
            continue
        urls: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                urls[row["source_id"]] = row.get("url", "")
        return urls
    return {}


def source_refs(source_ids: list[str], urls: dict[str, str]) -> str:
    """Render source ids as clickable links where we know the url, plain code otherwise."""
    parts = [f"[`{sid}`]({urls[sid]})" if urls.get(sid) else f"`{sid}`" for sid in source_ids]
    return ", ".join(parts)


if page == "Brief":
    run_dir = RUNS / date / profile
    verified = json.loads((run_dir / "verified.json").read_text(encoding="utf-8"))
    urls = source_urls(date)

    st.caption(f"As of {verified.get('as_of')} · Not investment advice. Decisions stay with the analyst.")
    for item in [i for i in verified.get("items", []) if i.get("status") == "published"]:
        st.subheader(f"{item['rank']}. {item['headline']}")
        st.write(f"*Why it matters to you:* {item.get('why_it_matters', '')}")
        with st.container(border=True):
            st.caption("FACTS — every number checked against the snapshot")
            for f in item.get("facts", []):
                st.markdown(f"- {f['text']} ({source_refs(f['source_ids'], urls)})")
        if item.get("interpretation"):
            interp = item["interpretation"]
            st.info(
                f"**Interpretation, not fact** (confidence: {interp['confidence']}): {interp['text']} "
                f"({source_refs(interp.get('source_ids', []), urls)})"
            )
        if item.get("check_next"):
            st.markdown("**What I'd check next**")
            for c in item["check_next"]:
                st.markdown(f"- {c}")
        st.divider()

    queue = [i for i in verified.get("items", []) if i.get("status") == "needs_review"]
    decisions_path = run_dir / "review_decisions.json"
    decisions = json.loads(decisions_path.read_text(encoding="utf-8")) if decisions_path.exists() else {}

    with st.expander(f"Needs review ({len(queue)}): stopped by a check, a person decides", expanded=bool(queue)):
        for item in queue:
            item_key = item.get("event_id") or f"rank:{item['rank']}"
            st.markdown(f"**{item['headline']}**")
            for c in item.get("checks", []):
                if not c["passed"]:
                    st.error(f"{c['check']}: {c['detail']}")
            approve_col, reject_col, status_col = st.columns([1, 1, 4])
            if approve_col.button("Approve", key=f"approve_{item_key}"):
                decisions[item_key] = {"decision": "approved", "decided_at": datetime.now(timezone.utc).isoformat()}
                decisions_path.write_text(json.dumps(decisions, indent=2), encoding="utf-8")
            if reject_col.button("Reject", key=f"reject_{item_key}"):
                decisions[item_key] = {"decision": "rejected", "decided_at": datetime.now(timezone.utc).isoformat()}
                decisions_path.write_text(json.dumps(decisions, indent=2), encoding="utf-8")
            decision = decisions.get(item_key)
            if decision:
                status_col.caption(f"{decision['decision'].capitalize()} at {decision['decided_at']}")
            st.divider()

    with st.expander(f"Left out for you ({len(verified.get('left_out', []))})"):
        for lo in verified.get("left_out", []):
            st.write(f"`{lo['source_id']}`: {lo['reason']}")

    quiet = verified.get("quiet_tickers", [])
    with st.expander(f"Quiet tickers ({len(quiet)}): covered names with nothing to report"):
        st.write(", ".join(quiet) if quiet else "None.")

elif page == "My profile":
    profile_files = sorted(PROFILES.glob("*.yaml"))
    chosen = st.selectbox("Edit which reader?", [p.stem for p in profile_files])
    profile_path = PROFILES / f"{chosen}.yaml"
    profile_data = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    universe = profile_data.get("universe", {})
    thresholds = profile_data.get("thresholds", {})

    st.caption(
        f"Editing `{profile_path.relative_to(ROOT)}`. Saving overwrites the file (and its comments) with your "
        "changes below — commit the change yourself once you're happy with it."
    )
    with st.form("edit_profile"):
        name = st.text_input("Name", profile_data.get("name", ""))
        role = st.text_area("Role", profile_data.get("role", "").strip(), height=90)
        morning = st.text_area("Morning", profile_data.get("morning", "").strip(), height=90)
        tickers = st.text_input("Tickers (comma-separated)", ", ".join(universe.get("tickers", [])))
        benchmarks = st.text_input("Benchmarks (comma-separated)", ", ".join(universe.get("benchmarks", [])))
        commodities = st.text_input("Commodities (comma-separated, optional)", ", ".join(universe.get("commodities", [])))
        priorities = st.text_area(
            "Priorities, ordered — one per line, first = top-3 first", "\n".join(profile_data.get("priorities", [])), height=130
        )
        ignore = st.text_area("Ignore — one per line", "\n".join(profile_data.get("ignore", [])), height=80)
        indicators = st.text_input("Indicators / FRED series (comma-separated)", ", ".join(profile_data.get("indicators", [])))
        # A threshold can be null in the YAML (not applied by detection); the form shows the default then.
        daily_drop_pct = st.number_input(
            "Threshold: daily drop %", value=float(thresholds.get("daily_drop_pct") or -5.0), step=0.5
        )
        relative_pct = st.number_input(
            "Threshold: relative to benchmark %",
            value=float(thresholds.get("relative_to_benchmark_pct") or -3.0), step=0.5
        )
        language = st.text_input("Language", profile_data.get("language", "en"))
        submitted = st.form_submit_button("Save")

    if submitted:
        profile_data["name"] = name
        profile_data["role"] = role.strip() + "\n"
        profile_data["morning"] = morning.strip() + "\n"
        # Keep universe keys the form doesn't edit (e.g. test_tickers: Anna's planted traps).
        profile_data["universe"] = {
            **{k: v for k, v in universe.items() if k != "commodities"},
            "tickers": [t.strip() for t in tickers.split(",") if t.strip()],
            "benchmarks": [t.strip() for t in benchmarks.split(",") if t.strip()],
        }
        if commodities.strip():
            profile_data["universe"]["commodities"] = [t.strip() for t in commodities.split(",") if t.strip()]
        profile_data["priorities"] = [p.strip() for p in priorities.splitlines() if p.strip()]
        profile_data["ignore"] = [p.strip() for p in ignore.splitlines() if p.strip()]
        profile_data["indicators"] = [t.strip() for t in indicators.split(",") if t.strip()]
        profile_data["thresholds"] = {**thresholds, "daily_drop_pct": daily_drop_pct,
                                      "relative_to_benchmark_pct": relative_pct}
        profile_data["language"] = language
        profile_path.write_text(yaml.safe_dump(profile_data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        st.success(f"Saved {profile_path.name}")

else:  # Behind the scenes
    run_dir = RUNS / date / profile
    log_path = run_dir / "run_log.json"
    if log_path.exists():
        st.json(json.loads(log_path.read_text(encoding="utf-8")))
    prompt_path = run_dir / "prompt.txt"
    if prompt_path.exists():
        st.code(prompt_path.read_text(encoding="utf-8")[:20000])
