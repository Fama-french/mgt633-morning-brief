"""Morning Brief: Streamlit app (reads runs/ and profiles/ only; no AI runs here). Owner: Lourdes.

    streamlit run app/app.py

Signed pages (D9): Brief (with a "Needs review" section), Behind the scenes, My profile — presented to the
reader as "Morning Brief", "Behind the Scenes" and "My Profile".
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

st.set_page_config(page_title="Morning Brief", layout="wide", initial_sidebar_state="expanded")

# ---------------------------------------------------------------------------
# Visual identity: warm off-white canvas, navy type, forest-green "verified",
# burgundy for negative moves, amber for uncertainty/review states.
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    :root {
        --mb-bg: #F7F8FA;
        --mb-surface: #FFFFFF;
        --mb-navy: #142338;
        --mb-slate: #64748B;
        --mb-green: #176B52;
        --mb-burgundy: #A93643;
        --mb-amber: #A66A12;
        --mb-border: #E2E7EC;
    }
    #MainMenu, footer, header[data-testid="stHeader"] {visibility: hidden; height: 0;}
    .block-container {padding-top: 1.6rem; max-width: 1180px; margin: 0 auto;}
    html, body, [class*="css"] {
        font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif;
        color: var(--mb-navy);
    }
    .mb-wordmark {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 2.1rem;
        font-weight: 700;
        letter-spacing: -0.01em;
        color: var(--mb-navy);
        margin-bottom: 0.1rem;
    }
    .mb-dateline {
        color: var(--mb-slate);
        font-size: 0.95rem;
        margin-bottom: 0.9rem;
    }
    .mb-greeting {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.35rem;
        margin: 0.4rem 0 0.1rem 0;
        color: var(--mb-navy);
    }
    .mb-subgreeting {color: var(--mb-slate); margin-bottom: 1.0rem;}
    .mb-divider {border: none; border-top: 1px solid var(--mb-border); margin: 1.1rem 0;}
    .mb-rank {
        display: inline-block;
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--mb-green);
        margin-right: 0.5rem;
    }
    .mb-headline {
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.28rem;
        font-weight: 700;
        color: var(--mb-navy);
        display: inline;
    }
    .mb-why {color: var(--mb-slate); font-size: 0.95rem; margin: 0.35rem 0 0.7rem 0;}
    .mb-section-label {
        text-transform: uppercase;
        letter-spacing: 0.06em;
        font-size: 0.72rem;
        font-weight: 600;
        color: var(--mb-slate);
        margin-bottom: 0.3rem;
    }
    .mb-fact-card {
        background: var(--mb-surface);
        border: 1px solid var(--mb-border);
        border-left: 3px solid var(--mb-green);
        border-radius: 4px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.6rem;
    }
    .mb-interp-card {
        background: #FBF6ED;
        border: 1px solid #EBDDBB;
        border-left: 3px solid var(--mb-amber);
        border-radius: 4px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.6rem;
    }
    .mb-interp-label {
        color: var(--mb-amber);
        font-weight: 700;
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 0.25rem;
    }
    .mb-source-chip {
        display: inline-block;
        font-size: 0.78rem;
        color: var(--mb-slate);
        background: #F1F3F6;
        border: 1px solid var(--mb-border);
        border-radius: 3px;
        padding: 0.08rem 0.45rem;
        margin: 0.1rem 0.25rem 0.1rem 0;
        text-decoration: none;
    }
    a.mb-source-chip:hover {border-color: var(--mb-green); color: var(--mb-green);}
    .mb-demo-banner {
        border: 1px solid #EBDDBB;
        background: #FBF6ED;
        color: var(--mb-amber);
        border-radius: 4px;
        padding: 0.6rem 0.9rem;
        font-size: 0.88rem;
        margin-bottom: 1rem;
    }
    .mb-footer {
        color: var(--mb-slate);
        font-size: 0.82rem;
        border-top: 1px solid var(--mb-border);
        padding-top: 0.8rem;
        margin-top: 1.4rem;
    }
    .mb-check-ok {color: var(--mb-green); font-size: 0.82rem; margin-right: 0.8rem;}
    .mb-check-fail {color: var(--mb-burgundy); font-size: 0.82rem; margin-right: 0.8rem; font-weight: 600;}
    .mb-discrepancy {
        background: #FBF0F1;
        border: 1px solid #E6C3C7;
        border-left: 3px solid var(--mb-burgundy);
        border-radius: 4px;
        padding: 0.7rem 0.9rem;
        margin: 0.5rem 0;
        font-size: 0.92rem;
    }
    .mb-flow-step {
        text-align: center;
        background: var(--mb-surface);
        border: 1px solid var(--mb-border);
        border-radius: 4px;
        padding: 0.7rem 0.4rem;
        font-size: 0.85rem;
        color: var(--mb-navy);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Theme (Dec 18): dark fintech look, after the "Fintech Dashboard Design" shot by Vlad Bahatskyi for VALMAX
# (dribbble.com/shots/27209479). Layered over the base styles above: dark rounded cards, a blue gradient hero
# with glass KPI tiles, light numbers, blue accents. Facts stay visibly different from interpretation.
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
    :root {
        --mb-bg: #0B0C10;
        --mb-surface: #16171C;
        --mb-surface-2: #1D1F26;
        --mb-navy: #EEF0F5;
        --mb-slate: #8E94A3;
        --mb-green: #3B6CF0;
        --mb-blue: #3B6CF0;
        --mb-magenta: #C53CE8;
        --mb-pos: #34D399;
        --mb-burgundy: #F2555A;
        --mb-amber: #E2A94B;
        --mb-border: #262833;
    }
    html, body, [class*="css"], .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: var(--mb-bg) !important;
        color: var(--mb-navy);
        font-family: Inter, -apple-system, "Helvetica Neue", Arial, sans-serif !important;
    }
    [data-testid="stSidebar"], [data-testid="stSidebar"] > div {background: #111217 !important; border-right: 1px solid var(--mb-border);}
    [data-testid="stSidebar"] * {color: #C9CDD8 !important;}
    [data-testid="stSidebar"] [data-baseweb="select"] > div {background: var(--mb-surface-2) !important; border-color: var(--mb-border) !important; border-radius: 12px !important;}
    .stMarkdown, .stMarkdown p, .stMarkdown li, label, .stCaption, [data-testid="stCaptionContainer"] {color: var(--mb-navy);}
    .mb-wordmark {font-family: Inter, sans-serif !important; font-weight: 600; font-size: 1.5rem; letter-spacing: -0.02em; color: #FFFFFF;}
    .mb-wordmark::before {content: "\\2733"; color: #FFFFFF; margin-right: 0.45rem; font-weight: 400;}
    .mb-greeting, .mb-headline, .mb-rank {font-family: Inter, sans-serif !important;}

    /* Hero: blue gradient panel with glass KPI tiles */
    .st-key-mb_hero {
        background: radial-gradient(120% 140% at 85% 0%, #7FA6FF 0%, #3E6FE8 38%, #2448B8 70%, #1A2F7A 100%);
        border-radius: 26px;
        padding: 1.6rem 1.8rem 1.4rem 1.8rem;
        margin: 0.4rem 0 1.4rem 0;
        box-shadow: 0 10px 40px rgba(40, 80, 200, 0.25);
    }
    .st-key-mb_hero .mb-dateline {color: rgba(255,255,255,0.72) !important; margin-bottom: 0.2rem;}
    .st-key-mb_hero .mb-greeting {color: #FFFFFF !important; font-size: 2.3rem; font-weight: 300; letter-spacing: -0.02em; margin-top: 0.2rem;}
    .st-key-mb_hero .mb-subgreeting {color: rgba(255,255,255,0.8) !important;}
    .st-key-mb_hero [data-testid="stMetric"] {
        background: rgba(255,255,255,0.10);
        border: 1px solid rgba(255,255,255,0.22);
        border-radius: 16px;
        padding: 0.8rem 1rem;
        backdrop-filter: blur(6px);
    }
    .st-key-mb_hero [data-testid="stMetricLabel"] * {color: rgba(255,255,255,0.75) !important; font-size: 0.8rem;}
    .st-key-mb_hero [data-testid="stMetricValue"] * {color: #FFFFFF !important; font-weight: 300; font-size: 2rem;}
    [data-testid="stMetricValue"] * {color: var(--mb-navy); font-weight: 300;}

    /* Reader switch: pill buttons */
    [data-testid="stButtonGroup"] button {border-radius: 999px !important; background: var(--mb-surface-2) !important; color: #C9CDD8 !important; border: 1px solid var(--mb-border) !important;}
    [data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind*="Active"] {background: var(--mb-blue) !important; color: #FFFFFF !important; border-color: var(--mb-blue) !important;}
    .stButton button {border-radius: 999px !important; background: var(--mb-blue) !important; color: #FFFFFF !important; border: none !important;}

    /* Items */
    .mb-divider {border-top: 1px solid var(--mb-border) !important;}
    .mb-rank {background: var(--mb-blue); color: #FFFFFF !important; border-radius: 999px; padding: 0.02rem 0.62rem; font-size: 0.9rem !important;}
    .mb-headline {color: #FFFFFF !important; font-weight: 600; font-size: 1.22rem; letter-spacing: -0.01em;}
    .mb-why, .mb-dateline, .mb-subgreeting, .mb-footer {color: var(--mb-slate) !important;}
    .mb-section-label {color: var(--mb-slate) !important;}
    .mb-fact-card {
        background: var(--mb-surface) !important;
        border: 1px solid var(--mb-border) !important;
        border-left: 3px solid var(--mb-pos) !important;
        border-radius: 18px !important;
        color: var(--mb-navy);
    }
    .mb-interp-card {
        background: linear-gradient(160deg, rgba(197,60,232,0.14), rgba(59,108,240,0.10)) !important;
        border: 1px solid rgba(197,60,232,0.35) !important;
        border-left: 3px solid var(--mb-magenta) !important;
        border-radius: 18px !important;
        color: var(--mb-navy);
    }
    .mb-interp-label {color: #E08BF5 !important;}
    .mb-source-chip {background: var(--mb-surface-2) !important; border: 1px solid var(--mb-border) !important; color: #9DB5FF !important; border-radius: 999px !important; padding: 0.1rem 0.6rem !important;}
    a.mb-source-chip:hover {border-color: var(--mb-blue) !important; color: #FFFFFF !important;}
    a {color: #9DB5FF;}
    .mb-demo-banner {background: rgba(226,169,75,0.10) !important; border: 1px solid rgba(226,169,75,0.4) !important; color: #F0C27A !important; border-radius: 14px !important;}
    .mb-discrepancy {background: rgba(242,85,90,0.10) !important; border: 1px solid rgba(242,85,90,0.4) !important; border-left: 3px solid var(--mb-burgundy) !important; border-radius: 14px !important; color: var(--mb-navy);}
    .mb-check-ok {color: var(--mb-pos) !important;}
    .mb-check-fail {color: var(--mb-burgundy) !important;}
    .mb-flow-step {background: var(--mb-surface) !important; border: 1px solid var(--mb-border) !important; border-radius: 14px !important; color: var(--mb-navy) !important;}
    [data-testid="stExpander"] {background: var(--mb-surface); border: 1px solid var(--mb-border) !important; border-radius: 18px !important;}
    [data-testid="stExpander"] summary, [data-testid="stExpander"] p {color: var(--mb-navy) !important;}
    [data-testid="stJson"], pre, code {background: var(--mb-surface-2) !important; color: #D7DBE5 !important; border-radius: 12px;}
    input, textarea, [data-baseweb="input"] > div, [data-baseweb="textarea"] > div, [data-baseweb="select"] > div {background: var(--mb-surface-2) !important; color: var(--mb-navy) !important; border-color: var(--mb-border) !important; border-radius: 12px !important;}
    [data-testid="stForm"] {border: 1px solid var(--mb-border) !important; border-radius: 18px !important; background: var(--mb-surface);}
    [data-testid="stTable"] *, [data-testid="stDataFrame"] * {color: var(--mb-navy);}
    </style>
    """,
    unsafe_allow_html=True,
)


READER_LABELS = {
    "maya_oil_gas": "Oil & Gas Research",
    "daniel_cre_credit": "Commercial Real Estate Credit",
}

DATE_LABELS = {
    "sample": "Illustrative sample (not a real run)",
    "defense-demo": "Safety demonstrations (deliberately modified)",
}


def reader_display(profile_id: str) -> str:
    """Human name for a reader, never the raw profile_id."""
    profile_path = PROFILES / f"{profile_id}.yaml"
    name = profile_id.replace("_", " ").title()
    if profile_path.exists():
        try:
            data = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
            name = data.get("name", name)
        except Exception:
            pass
    tag = READER_LABELS.get(profile_id)
    return f"{name} — {tag}" if tag else name


def date_display(d: str) -> str:
    if d in DATE_LABELS:
        return DATE_LABELS[d]
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%A, %B %-d, %Y")
    except ValueError:
        return d.replace("-", " ").replace("_", " ").title()


def sub_display(date_key: str, sub: str) -> str:
    """Human label for a sub-profile under a 'morning' folder (handles defense-demo fixtures)."""
    if date_key != "defense-demo":
        return reader_display(sub)
    log_path = RUNS / date_key / sub / "defense_log.json"
    if log_path.exists():
        try:
            log = json.loads(log_path.read_text(encoding="utf-8"))
            return f"Demo: {log.get('attack', sub).replace('_', ' ')} check"
        except Exception:
            pass
    return sub.replace("_", " ").replace("fixture", "sample").title()


def source_index(as_of_date: str) -> dict[str, dict]:
    """source_id -> {title, url, type, published_at}. Prefers the dated snapshot (Contract 1); falls back to
    the flat pre-#4 data/snapshots/sources.jsonl so this keeps working against today's repo state."""
    for path in (SNAPSHOTS / as_of_date / "sources.jsonl", SNAPSHOTS / "sources.jsonl"):
        if not path.exists():
            continue
        rows: dict[str, dict] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                rows[row["source_id"]] = row
        return rows
    return {}


def source_chip(source_id: str, idx: dict[str, dict]) -> str:
    """One readable, traceable chip per source: a clean title linking to the real document when we
    have one, a plain (non-link) label for price/event ids we can't fabricate a URL for, and the raw
    source_id always available via the hover tooltip for exact traceability."""
    row = idx.get(source_id)
    if row and row.get("url"):
        title = row.get("title", source_id)
        label = title if len(title) <= 60 else title[:57] + "..."
        when = row.get("published_at", "")[:10]
        tip = f"{source_id} — published {when}" if when else source_id
        return f'<a class="mb-source-chip" href="{row["url"]}" target="_blank" title="{tip}">{label}</a>'
    if source_id.startswith("price:"):
        ticker = source_id.split(":", 1)[1]
        return f'<span class="mb-source-chip" title="{source_id}">Price data — {ticker}</span>'
    if source_id.startswith("drop:"):
        parts = source_id.split(":")
        ticker = parts[1] if len(parts) > 1 else source_id
        return f'<span class="mb-source-chip" title="{source_id}">Detected event — {ticker}</span>'
    return f'<span class="mb-source-chip" title="{source_id}">{source_id}</span>'


def source_refs_html(source_ids: list[str], idx: dict[str, dict]) -> str:
    return " ".join(source_chip(sid, idx) for sid in source_ids)


# ---------------------------------------------------------------------------
# Sidebar: morning (date) + navigation. Secondary controls — the reader choice
# lives in the main header, since switching readers is the core product moment.
# ---------------------------------------------------------------------------
all_dates = [p.name for p in RUNS.iterdir() if p.is_dir()] if RUNS.exists() else []
real_dates = sorted([d for d in all_dates if d not in DATE_LABELS], reverse=True)
other_dates = [d for d in ("sample", "defense-demo") if d in all_dates]
dates = real_dates + other_dates

if not dates:
    st.error("No runs found under `runs/`. Run `python -m pipeline.run_morning --date <date> --profile all` first.")
    st.stop()

date = st.sidebar.selectbox("Morning", dates, format_func=date_display)
profile_dir = RUNS / date
profiles_with_runs = sorted([p.name for p in profile_dir.iterdir() if p.is_dir()]) if profile_dir.exists() else []

if not profiles_with_runs:
    st.error(f"No reader output under `runs/{date}/`.")
    st.stop()

page_labels = {"brief": "Morning Brief", "profile": "My Profile", "scenes": "Behind the Scenes"}
page_key = st.sidebar.radio("Section", list(page_labels.keys()), format_func=lambda k: page_labels[k])

st.markdown('<div class="mb-wordmark">Morning Brief</div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Page: Morning Brief
# ---------------------------------------------------------------------------
if page_key == "brief":
    profile = st.segmented_control(
        "Analyst",
        profiles_with_runs,
        format_func=reader_display if date != "defense-demo" else lambda s: sub_display(date, s),
        default=profiles_with_runs[0],
        selection_mode="single",
        required=True,
        label_visibility="collapsed",
    )
    run_dir = RUNS / date / profile

    try:
        verified = json.loads((run_dir / "verified.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        st.error(f"Could not read this morning's brief ({exc}). Try another morning from the sidebar.")
        st.stop()

    idx = source_index(date if date not in DATE_LABELS else "2026-12-10")

    as_of = verified.get("as_of", "")
    try:
        when = datetime.fromisoformat(as_of).strftime("%A, %B %-d, %Y · %-I:%M %p %Z")
    except ValueError:
        when = as_of
    hero = st.container(key="mb_hero")
    with hero:
        st.markdown(f'<div class="mb-dateline">As of {when}</div>', unsafe_allow_html=True)

        if verified.get("_note"):
            st.markdown(f'<div class="mb-demo-banner">Illustrative sample — {verified["_note"]}</div>', unsafe_allow_html=True)

        defense_log_path = run_dir / "defense_log.json"
        defense_log = json.loads(defense_log_path.read_text(encoding="utf-8")) if defense_log_path.exists() else None
        if defense_log:
            st.markdown(
                '<div class="mb-demo-banner">Safety demonstration — one figure below was changed on purpose to show '
                "the number-checker catching it. It is not a real model mistake.</div>",
                unsafe_allow_html=True,
            )

        name_only = reader_display(profile).split(" — ")[0] if date != "defense-demo" else "there"
        published = [i for i in verified.get("items", []) if i.get("status") == "published"]
        queue = [i for i in verified.get("items", []) if i.get("status") == "needs_review"]
        quiet = verified.get("quiet_tickers", [])

        st.markdown(f'<div class="mb-greeting">Good morning, {name_only}.</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="mb-subgreeting">Here are the developments that deserve your attention before today\'s meeting.</div>',
            unsafe_allow_html=True,
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Published", len(published))
        m2.metric("Needs your review", len(queue))
        m3.metric("Quiet — nothing to report", len(quiet))
    st.markdown('<hr class="mb-divider">', unsafe_allow_html=True)

    for item in published:
        changed_here = bool(defense_log and defense_log.get("item_rank") == item.get("rank"))
        st.markdown(
            f'<span class="mb-rank">{item["rank"]}</span><span class="mb-headline">{item["headline"]}</span>',
            unsafe_allow_html=True,
        )
        if item.get("why_it_matters"):
            st.markdown(f'<div class="mb-why">Why this matters to you: {item["why_it_matters"]}</div>', unsafe_allow_html=True)

        left, right = st.columns(2)
        with left:
            st.markdown('<div class="mb-section-label">Verified facts</div>', unsafe_allow_html=True)
            for f in item.get("facts", []):
                st.markdown(
                    f'<div class="mb-fact-card">{f["text"]}<br>{source_refs_html(f.get("source_ids", []), idx)}</div>',
                    unsafe_allow_html=True,
                )
        with right:
            if item.get("interpretation"):
                interp = item["interpretation"]
                st.markdown('<div class="mb-section-label">AI interpretation</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div class="mb-interp-card"><div class="mb-interp-label">Interpretation, not fact · '
                    f'confidence: {interp.get("confidence", "n/a")}</div>{interp["text"]}<br>'
                    f'{source_refs_html(interp.get("source_ids", []), idx)}</div>',
                    unsafe_allow_html=True,
                )
            if item.get("check_next"):
                st.markdown('<div class="mb-section-label">What I\'d check next</div>', unsafe_allow_html=True)
                for c in item["check_next"]:
                    st.markdown(f"- {c}")
        if changed_here:
            st.caption(
                f"Demonstration only: the figure {defense_log['change']['figure']} was changed from "
                f"{defense_log['change']['before']} to {defense_log['change']['after']} on purpose, elsewhere in this run."
            )
        st.markdown('<hr class="mb-divider">', unsafe_allow_html=True)

    if not published:
        st.caption("Nothing cleared review this morning — see Needs review below.")

    decisions_path = run_dir / "review_decisions.json"
    decisions = json.loads(decisions_path.read_text(encoding="utf-8")) if decisions_path.exists() else {}
    NON_OVERRIDABLE = {"advice", "injection"}

    with st.expander(f"Needs review ({len(queue)}) — stopped by a check, a person decides", expanded=bool(queue)):
        for item in queue:
            item_key = item.get("event_id") or f"rank:{item['rank']}"
            st.markdown(f"**{item['headline']}**")
            checks = item.get("checks", [])
            failed = [c for c in checks if not c["passed"]]
            passed = [c for c in checks if c["passed"]]
            st.markdown(
                " ".join(f'<span class="mb-check-ok">✓ {c["check"]}</span>' for c in passed)
                + " "
                + " ".join(f'<span class="mb-check-fail">✗ {c["check"]}</span>' for c in failed),
                unsafe_allow_html=True,
            )
            is_blocking = any(c["check"] in NON_OVERRIDABLE for c in failed)
            if defense_log and defense_log.get("item_rank") == item.get("rank"):
                ch = defense_log["change"]
                st.markdown(
                    f'<div class="mb-discrepancy"><b>Reported value:</b> {ch["after"]} &nbsp; '
                    f'<b>Source value:</b> {ch["before"]} &nbsp; '
                    f'<b>Reason:</b> changed on purpose to test the number checker ({ch["figure"]})</div>',
                    unsafe_allow_html=True,
                )
            else:
                for c in failed:
                    st.markdown(f'<div class="mb-discrepancy"><b>Flagged by:</b> {c["check"]} check<br>{c["detail"]}</div>', unsafe_allow_html=True)

            approve_col, reject_col, status_col = st.columns([1, 1, 4])
            if is_blocking:
                approve_col.button("Approve", key=f"approve_{item_key}", disabled=True,
                                    help="This item failed a non-overridable safety check (advice or injection) and cannot be approved as-is.")
            elif approve_col.button("Approve", key=f"approve_{item_key}"):
                decisions[item_key] = {"decision": "approved", "decided_at": datetime.now(timezone.utc).isoformat()}
                decisions_path.write_text(json.dumps(decisions, indent=2), encoding="utf-8")
            if reject_col.button("Reject", key=f"reject_{item_key}"):
                decisions[item_key] = {"decision": "rejected", "decided_at": datetime.now(timezone.utc).isoformat()}
                decisions_path.write_text(json.dumps(decisions, indent=2), encoding="utf-8")
            decision = decisions.get(item_key)
            if decision:
                status_col.caption(f"{decision['decision'].capitalize()} at {decision['decided_at']}")
            st.markdown('<hr class="mb-divider">', unsafe_allow_html=True)
        if not queue:
            st.caption("Nothing is waiting on you this morning.")

    with st.expander(f"Not included ({len(verified.get('left_out', []))}) — seen, judged not relevant"):
        for lo in verified.get("left_out", []):
            meta = idx.get(lo["source_id"])
            label = meta["title"] if meta else lo["source_id"]
            st.markdown(f"- **{label}** — {lo['reason']}")

    with st.expander(f"Quiet tickers ({len(quiet)}) — covered names with nothing to report"):
        st.write(", ".join(quiet) if quiet else "None.")

    st.markdown(
        '<div class="mb-footer">Not investment advice. Decisions stay with the analyst.</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Page: My Profile
# ---------------------------------------------------------------------------
elif page_key == "profile":
    profile_files = sorted(PROFILES.glob("*.yaml"))
    chosen = st.selectbox("Whose preferences?", [p.stem for p in profile_files], format_func=reader_display)
    profile_path = PROFILES / f"{chosen}.yaml"
    profile_data = yaml.safe_load(profile_path.read_text(encoding="utf-8"))
    universe = profile_data.get("universe", {})
    thresholds = profile_data.get("thresholds", {})

    st.markdown(f'<div class="mb-greeting">{profile_data.get("name", chosen)}\'s preferences</div>', unsafe_allow_html=True)
    st.caption("This is how your morning brief decides what's worth your time. Changes save to your profile.")

    with st.form("edit_profile"):
        name = st.text_input("Name", profile_data.get("name", ""))
        role = st.text_area("Your role", profile_data.get("role", "").strip(), height=90)
        morning = st.text_area("Your morning routine", profile_data.get("morning", "").strip(), height=90)
        tickers = st.text_input("Companies you follow (comma-separated tickers)", ", ".join(universe.get("tickers", [])))
        benchmarks = st.text_input("Benchmark to compare against", ", ".join(universe.get("benchmarks", [])))
        commodities = st.text_input("Commodities you track (optional)", ", ".join(universe.get("commodities", [])))
        priorities = st.text_area(
            "What should rank first — one per line, top of list = highest priority",
            "\n".join(profile_data.get("priorities", [])), height=130,
        )
        ignore = st.text_area("What to filter out — one per line", "\n".join(profile_data.get("ignore", [])), height=80)
        indicators = st.text_input("Economic indicators to watch (FRED series)", ", ".join(profile_data.get("indicators", [])))
        st.caption("Alert sensitivity — how sharp a move has to be before it reaches your top 3.")
        daily_drop_pct = st.number_input(
            "Daily price drop (%)", value=float(thresholds.get("daily_drop_pct") or -5.0), step=0.5
        )
        relative_pct = st.number_input(
            "Drop vs. benchmark (percentage points)",
            value=float(thresholds.get("relative_to_benchmark_pct") or -3.0), step=0.5
        )
        language = st.text_input("Language", profile_data.get("language", "en"))
        submitted = st.form_submit_button("Save my preferences")

    if submitted:
        profile_data["name"] = name
        profile_data["role"] = role.strip() + "\n"
        profile_data["morning"] = morning.strip() + "\n"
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
        st.success(f"Saved {name}'s preferences.")

# ---------------------------------------------------------------------------
# Page: Behind the Scenes
# ---------------------------------------------------------------------------
else:
    profile = st.segmented_control(
        "Analyst",
        profiles_with_runs,
        format_func=reader_display if date != "defense-demo" else lambda s: sub_display(date, s),
        default=profiles_with_runs[0],
        selection_mode="single",
        required=True,
        label_visibility="collapsed",
    )
    run_dir = RUNS / date / profile
    st.caption("How this morning's brief was built, start to finish.")

    steps = ["Sources", "Detection", "AI generation", "Verification", "Brief"]
    cols = st.columns(len(steps))
    for c, step in zip(cols, steps):
        c.markdown(f'<div class="mb-flow-step">{step}</div>', unsafe_allow_html=True)

    log_path = run_dir / "run_log.json"
    if log_path.exists():
        log = json.loads(log_path.read_text(encoding="utf-8"))
        st.markdown('<hr class="mb-divider">', unsafe_allow_html=True)
        total_input = (
            log.get("input_tokens", 0)
            + log.get("cache_read_tokens", 0)
            + log.get("cache_write_tokens", 0)
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Input tokens", f"{total_input:,}")
        c2.metric("Output tokens", f'{log.get("output_tokens", 0):,}')
        c3.metric("Cost (est.)", f'${log.get("cost_usd", 0):.3f}')
        st.caption(
            f"Model: {log.get('model', 'n/a')} · backend: {log.get('backend')} · prompt {log.get('prompt_version')} · "
            f"schema ok: {log.get('schema_ok')} · ran in {log.get('duration_s', 0):.1f}s"
        )
        st.caption(
            f'Input tokens include {log.get("cache_write_tokens", 0):,} written to cache and '
            f'{log.get("cache_read_tokens", 0):,} read from cache; only '
            f'{log.get("input_tokens", 0):,} were billed as uncached input.'
        )
        with st.expander("Full run log (raw)"):
            st.json(log)
    else:
        st.info("No run log for this selection.")

    prompt_path = run_dir / "prompt.txt"
    if prompt_path.exists():
        with st.expander("Exact prompt sent to the model"):
            st.code(prompt_path.read_text(encoding="utf-8")[:20000])

    verified_path = run_dir / "verified.json"
    if verified_path.exists():
        with st.expander("Full verified output (raw)"):
            st.json(json.loads(verified_path.read_text(encoding="utf-8")))
