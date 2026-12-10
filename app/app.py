"""Morning Brief: Streamlit app (reads runs/ and profiles/ only; no AI runs here). Owner: Lourdes.

    streamlit run app/app.py

v0 starter. Signed pages (D9): Brief (with a "Needs review" section), Behind the scenes, My profile.
TODO (Lourdes): My profile page, Approve/Reject buttons in Needs review, styling (facts vs interpretation must look different), source links that open the original.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"

st.set_page_config(page_title="Morning Brief", layout="wide")
st.title("Morning Brief")

dates = sorted([p.name for p in RUNS.iterdir() if p.is_dir()], reverse=True)
date = st.sidebar.selectbox("Morning", dates)
profiles = sorted([p.name for p in (RUNS / date).iterdir() if p.is_dir()])
profile = st.sidebar.selectbox("Reader", profiles)
page = st.sidebar.radio("Page", ["Brief", "Behind the scenes", "My profile"])

run_dir = RUNS / date / profile
verified = json.loads((run_dir / "verified.json").read_text(encoding="utf-8"))

if page == "Brief":
    st.caption(f"As of {verified.get('as_of')} · Not investment advice. Decisions stay with the analyst.")
    for item in [i for i in verified.get("items", []) if i.get("status") == "published"]:
        st.subheader(f"{item['rank']}. {item['headline']}")
        st.write(f"*Why it matters to you:* {item.get('why_it_matters', '')}")
        st.markdown("**Facts**")
        for f in item.get("facts", []):
            st.markdown(f"- {f['text']}  `{', '.join(f['source_ids'])}`")
        if item.get("interpretation"):
            interp = item["interpretation"]
            st.info(f"**Interpretation, not fact** (confidence: {interp['confidence']}): {interp['text']}")
        if item.get("check_next"):
            st.markdown("**What I'd check next**")
            for c in item["check_next"]:
                st.markdown(f"- {c}")
        st.divider()
    queue = [i for i in verified.get("items", []) if i.get("status") == "needs_review"]
    with st.expander(f"Needs review ({len(queue)}): stopped by a check, a person decides"):
        for item in queue:
            st.markdown(f"**{item['headline']}**")
            for c in item.get("checks", []):
                if not c["passed"]:
                    st.error(f"{c['check']}: {c['detail']}")
    with st.expander(f"Left out for you ({len(verified.get('left_out', []))})"):
        for lo in verified.get("left_out", []):
            st.write(f"`{lo['source_id']}`: {lo['reason']}")

elif page == "My profile":
    st.info("TODO (Lourdes): edit profiles/<reader>.yaml here (tickers, priorities, thresholds).")

else:  # Behind the scenes
    log_path = run_dir / "run_log.json"
    if log_path.exists():
        st.json(json.loads(log_path.read_text(encoding="utf-8")))
    prompt_path = run_dir / "prompt.txt"
    if prompt_path.exists():
        st.code(prompt_path.read_text(encoding="utf-8")[:20000])
