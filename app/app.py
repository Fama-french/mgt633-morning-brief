"""Morning Brief: Streamlit app (reads runs/ and profiles/ only; no AI runs here). Owner: Lourdes.

    streamlit run app/app.py

Signed pages (D9): Brief (with a "Needs review" section), Behind the scenes, My profile — presented to the
reader as "Morning Brief", "Behind the Scenes" and "My Profile".
"""
from __future__ import annotations

import html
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
# Dec 18 (v2): product-grade pass: logo + top bar, hero KPI tiles, one card per item with the item's own checked
# figures, numbered source citations, interpretation confidence meter, action-list 'check next', styled review queue.
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');
    :root {
        --mb-bg: #0A0B0F;
        --mb-surface: #15161C;
        --mb-surface-2: #1C1E26;
        --mb-navy: #EEF0F5;
        --mb-slate: #8E94A3;
        --mb-green: #3B6CF0;
        --mb-blue: #3B6CF0;
        --mb-magenta: #C53CE8;
        --mb-pos: #34D399;
        --mb-burgundy: #F2555A;
        --mb-amber: #E2A94B;
        --mb-border: #23252F;
    }
    html, body, [class*="css"], .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: var(--mb-bg) !important;
        color: var(--mb-navy);
        font-family: Inter, -apple-system, "Helvetica Neue", Arial, sans-serif !important;
        font-feature-settings: "cv11", "ss01";
        -webkit-font-smoothing: antialiased;
    }
    .stApp {background: radial-gradient(1100px 520px at 78% -12%, rgba(59,108,240,0.13), transparent 62%), var(--mb-bg) !important;}
    [data-testid="stMain"] {background: transparent !important;}
    header[data-testid="stHeader"] {background: transparent !important;}
    [data-testid="stDecoration"], [data-testid="stMainMenu"], [data-testid="stToolbarActions"], [data-testid="manage-app-button"] {display: none !important;}
    .block-container {padding-top: 1.1rem !important; padding-bottom: 3rem !important; max-width: 1240px !important;}
    .stMarkdown, .stMarkdown p, .stMarkdown li, label, .stCaption, [data-testid="stCaptionContainer"] {color: var(--mb-navy);}
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color: var(--mb-slate) !important;}

    /* ---------- Sidebar ---------- */
    [data-testid="stSidebar"], [data-testid="stSidebar"] > div {background: #0D0E13 !important; border-right: 1px solid var(--mb-border);}
    [data-testid="stSidebar"] * {color: #C9CDD8 !important;}
    [data-testid="stSidebarContent"] {padding-top: 0.4rem;}
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {font-size: 0.66rem !important; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; color: #5F6574 !important;}
    [data-testid="stSidebar"] [data-baseweb="select"] {font-size: 0.86rem;}
    [data-testid="stSidebar"] [data-baseweb="select"] > div {background: #15161C !important; border: 1px solid var(--mb-border) !important; border-radius: 12px !important;}
    [data-testid="stSidebar"] [role="radiogroup"] {gap: 2px !important; width: 100%; display: flex; flex-direction: column; align-items: stretch;}
    [data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]), [data-testid="stSidebar"] [data-testid="stRadio"], [data-testid="stSidebar"] [data-testid="stRadioGroup"], [data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {width: 100% !important;}
    [data-testid="stSidebar"] [role="radiogroup"] label {width: 100% !important; box-sizing: border-box; display: flex !important; margin: 0 !important; padding: 0.6rem 0.8rem !important; border-radius: 11px; transition: background .15s ease;}
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {background: #15171E;}
    [data-testid="stSidebar"] [role="radiogroup"] label > div > div:first-child:not([data-testid]) {display: none !important;}
    [data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] {background: linear-gradient(90deg, rgba(59,108,240,0.24), rgba(59,108,240,0.04)); box-shadow: inset 2px 0 0 #5B86FF;}
    [data-testid="stSidebar"] [role="radiogroup"] label[data-selected="true"] p {color: #FFFFFF !important; font-weight: 600;}
    [data-testid="stSidebar"] [role="radiogroup"] p {font-size: 0.92rem !important;}
    .mbx-brand {display: flex; align-items: center; gap: 0.7rem; padding: 0.2rem 0 1.1rem 0; margin-bottom: 0.6rem; border-bottom: 1px solid var(--mb-border);}
    .mbx-brand svg {flex: none; filter: drop-shadow(0 6px 14px rgba(59,108,240,0.45));}
    .mbx-brand-name {font-weight: 700; font-size: 1.05rem; letter-spacing: -0.02em; color: #FFFFFF !important; line-height: 1.1;}
    .mbx-brand-sub {font-size: 0.72rem; color: #6B7180 !important; letter-spacing: 0.02em;}
    .mbx-trust {margin-top: 1.4rem; background: linear-gradient(180deg, #14161D, #111218); border: 1px solid var(--mb-border); border-radius: 16px; padding: 0.95rem 1rem;}
    .mbx-trust-h {font-size: 0.66rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; color: #5F6574 !important; margin-bottom: 0.6rem;}
    .mbx-trust-row {display: flex; gap: 0.55rem; align-items: flex-start; font-size: 0.8rem; line-height: 1.4; color: #AEB4C2 !important; margin: 0.45rem 0;}
    .mbx-trust-row b {flex: none; width: 1.05rem; height: 1.05rem; border-radius: 50%; background: rgba(52,211,153,0.14); color: #5EE3B1 !important; font-size: 0.62rem; display: inline-flex; align-items: center; justify-content: center; margin-top: 0.05rem;}

    /* ---------- Top bar ---------- */
    .mbx-topbar {display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; margin: 0 0 1.1rem 0;}
    .mbx-crumbs {display: flex; align-items: center; gap: 0.6rem; font-size: 0.9rem; color: #8E94A3;}
    .mbx-crumbs b {color: #FFFFFF; font-weight: 600; letter-spacing: -0.01em;}
    .mbx-crumbs i {font-style: normal; color: #3A3E4C;}
    .mbx-pills {display: flex; gap: 0.45rem; flex-wrap: wrap;}
    .mbx-pill {display: inline-flex; align-items: center; gap: 0.45rem; font-size: 0.74rem; font-weight: 500; color: #B4BAC7; background: rgba(255,255,255,0.03); border: 1px solid var(--mb-border); border-radius: 999px; padding: 0.3rem 0.75rem;}
    .mbx-dot {width: 7px; height: 7px; border-radius: 50%; background: #34D399; box-shadow: 0 0 0 3px rgba(52,211,153,0.18);}

    /* ---------- Hero ---------- */
    .st-key-mb_hero {
        position: relative; overflow: hidden;
        background:
            radial-gradient(60% 90% at 100% 0%, rgba(160,190,255,0.55) 0%, transparent 60%),
            radial-gradient(80% 120% at 0% 100%, rgba(20,30,90,0.9) 0%, transparent 60%),
            linear-gradient(135deg, #2A54D6 0%, #3D6EF0 45%, #2142B0 100%);
        border: 1px solid rgba(255,255,255,0.14);
        border-radius: 28px;
        padding: 1.7rem 1.9rem 1.6rem 1.9rem;
        margin: 0.5rem 0 1.8rem 0;
        box-shadow: 0 24px 60px -20px rgba(45,90,230,0.55), inset 0 1px 0 rgba(255,255,255,0.18);
    }
    .st-key-mb_hero::after {content: ""; position: absolute; inset: 0; pointer-events: none;
        background-image: linear-gradient(rgba(255,255,255,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.06) 1px, transparent 1px);
        background-size: 44px 44px; mask-image: radial-gradient(70% 90% at 85% 10%, #000 0%, transparent 70%); -webkit-mask-image: radial-gradient(70% 90% at 85% 10%, #000 0%, transparent 70%);}
    .mbx-eyebrow {display: inline-flex; align-items: center; gap: 0.5rem; font-size: 0.74rem; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: rgba(255,255,255,0.85); background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22); border-radius: 999px; padding: 0.3rem 0.8rem;}
    .mbx-eyebrow .mbx-dot {background: #7CF5C4;}
    .st-key-mb_hero .mb-greeting {color: #FFFFFF !important; font-size: 2.6rem !important; font-weight: 600 !important; letter-spacing: -0.035em; line-height: 1.1; margin: 0.9rem 0 0.35rem 0 !important;}
    .st-key-mb_hero .mb-subgreeting {color: rgba(255,255,255,0.82) !important; font-size: 1.02rem; margin-bottom: 1.3rem;}
    .mbx-kpis {display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 0.8rem; position: relative; z-index: 1;}
    @media (max-width: 900px) {.mbx-kpis {grid-template-columns: repeat(2, minmax(0,1fr));}}
    .mbx-kpi {background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.20); border-radius: 18px; padding: 0.95rem 1.1rem; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);}
    .mbx-kpi-l {font-size: 0.76rem; font-weight: 500; color: rgba(255,255,255,0.78);}
    .mbx-kpi-v {font-size: 2.3rem; font-weight: 600; letter-spacing: -0.03em; color: #FFFFFF; line-height: 1.15; margin-top: 0.2rem; font-variant-numeric: tabular-nums;}
    .mbx-kpi-s {font-size: 0.72rem; color: rgba(255,255,255,0.62);}
    .mbx-kpi.alert {background: rgba(255,196,92,0.16); border-color: rgba(255,210,130,0.45);}

    /* ---------- Reader switch (segmented) ---------- */
    [data-testid="stButtonGroup"] {background: #111218; border: 1px solid var(--mb-border); border-radius: 14px; padding: 4px; display: inline-flex; width: auto;}
    [data-testid="stButtonGroup"] button {border-radius: 10px !important; background: transparent !important; color: #9AA0AE !important; border: none !important; font-weight: 500 !important; padding: 0.45rem 1rem !important;}
    [data-testid="stButtonGroup"] button:hover {color: #FFFFFF !important; background: #1A1C24 !important;}
    [data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind*="Active"] {background: #FFFFFF !important; color: #0B0C10 !important; box-shadow: 0 4px 14px rgba(0,0,0,0.35);}
    [data-testid="stButtonGroup"] button[aria-checked="true"] *, [data-testid="stButtonGroup"] button[kind*="Active"] * {color: #0B0C10 !important;}
    .stButton button, [data-testid="stFormSubmitButton"] button {border-radius: 11px !important; background: #3B6CF0 !important; color: #FFFFFF !important; border: none !important; font-weight: 600 !important; box-shadow: 0 6px 18px -6px rgba(59,108,240,0.7);}
    .stButton button:disabled {background: #23252F !important; box-shadow: none; color: #6B7180 !important;}

    /* ---------- Section heading ---------- */
    .mbx-section {display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; margin: 0.2rem 0 0.9rem 0;}
    .mbx-section .mbx-h {font-size: 1.25rem; font-weight: 650; letter-spacing: -0.02em; color: #FFFFFF;}
    .mbx-section span {font-size: 0.8rem; color: #6B7180;}

    /* ---------- Item card ---------- */
    .mbx-card {background: linear-gradient(180deg, #16171D 0%, #121318 100%); border: 1px solid var(--mb-border); border-radius: 24px; padding: 1.5rem 1.65rem 1.15rem 1.65rem; margin: 0 0 1.15rem 0; box-shadow: inset 0 1px 0 rgba(255,255,255,0.04), 0 18px 40px -24px rgba(0,0,0,0.8); transition: border-color .2s ease, transform .2s ease;}
    .mbx-card:hover {border-color: #343849; transform: translateY(-1px);}
    .mbx-card-head {display: flex; gap: 1.05rem; align-items: flex-start;}
    .mbx-rank {flex: none; font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.82rem; font-weight: 600; color: #A9BEFF; background: rgba(59,108,240,0.13); border: 1px solid rgba(91,134,255,0.38); border-radius: 11px; padding: 0.45rem 0.55rem; line-height: 1;}
    .mbx-head-main {min-width: 0;}
    .mbx-tags {display: flex; flex-wrap: wrap; gap: 0.4rem; margin-bottom: 0.6rem;}
    .mbx-tag {font-family: "JetBrains Mono", ui-monospace, monospace; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.02em; padding: 0.2rem 0.5rem; border-radius: 7px; background: #1E2130; color: #C9D3F5; border: 1px solid #2D3145;}
    .mbx-badge {font-size: 0.7rem; font-weight: 600; padding: 0.2rem 0.62rem; border-radius: 999px; border: 1px solid transparent;}
    .mbx-ok {background: rgba(52,211,153,0.11); color: #5EE3B1; border-color: rgba(52,211,153,0.28);}
    .mbx-muted {background: rgba(255,255,255,0.03); color: #8E94A3; border-color: var(--mb-border);}
    .mbx-title {font-size: 1.32rem; font-weight: 650; color: #FFFFFF; letter-spacing: -0.02em; line-height: 1.32;}
    .mbx-why {color: #A1A7B5; font-size: 0.95rem; line-height: 1.62; margin-top: 0.5rem;}
    .mbx-figs {display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 0.6rem; margin: 1.15rem 0 1.25rem 0;}
    .mbx-fig {background: #0E0F14; border: 1px solid var(--mb-border); border-radius: 14px; padding: 0.75rem 0.9rem;}
    .mbx-fig-v {font-size: 1.4rem; font-weight: 600; color: #FFFFFF; letter-spacing: -0.02em; font-variant-numeric: tabular-nums; line-height: 1.2;}
    .mbx-fig-v small {font-size: 0.72rem; font-weight: 500; color: #8E94A3; margin-left: 0.3rem; letter-spacing: 0;}
    .mbx-fig-v.neg {color: #FF7A7F;}
    .mbx-fig-v.pos {color: #4ADE9F;}
    .mbx-fig-l {font-size: 0.72rem; color: #767C8C; margin-top: 0.2rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
    .mbx-grid {display: grid; grid-template-columns: 1.1fr 1fr; gap: 1.6rem;}
    @media (max-width: 960px) {.mbx-grid {grid-template-columns: 1fr;}}
    .mbx-label {display: flex; align-items: center; gap: 0.5rem; font-size: 0.66rem; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase; color: #6B7180; margin: 0 0 0.7rem 0;}
    .mbx-label.mbx-gap {margin-top: 1.2rem;}
    .mbx-label .d {width: 7px; height: 7px; border-radius: 50%;}
    .mbx-label .d.g {background: #34D399; box-shadow: 0 0 0 3px rgba(52,211,153,0.16);}
    .mbx-label .d.m {background: #D266F0; box-shadow: 0 0 0 3px rgba(197,60,232,0.18);}
    .mbx-label .d.b {background: #5B86FF; box-shadow: 0 0 0 3px rgba(59,108,240,0.18);}
    .mbx-conf {margin-left: auto; display: inline-flex; align-items: center; gap: 3px; letter-spacing: 0.06em; color: #8E94A3;}
    .mbx-conf i {width: 4px; height: 10px; border-radius: 2px; background: #2C2F3B; display: inline-block;}
    .mbx-conf i.on {background: #D266F0;}
    .mbx-conf i:last-of-type {margin-right: 0.35rem;}
    .mbx-fact {color: #DCE0E9; font-size: 0.93rem; line-height: 1.62; padding: 0.1rem 0 0.1rem 0.95rem; margin: 0 0 0.8rem 0; border-left: 2px solid rgba(52,211,153,0.45);}
    .mbx-interp {background: linear-gradient(160deg, rgba(197,60,232,0.11), rgba(59,108,240,0.07)); border: 1px solid rgba(197,60,232,0.26); border-radius: 16px; padding: 0.9rem 1.05rem; color: #E6E2F0; font-size: 0.93rem; line-height: 1.62;}
    .mbx-cite {display: inline-block; min-width: 1.05rem; text-align: center; font-size: 0.64rem; font-weight: 700; line-height: 1.45; color: #A9BEFF !important; background: rgba(59,108,240,0.14); border: 1px solid rgba(91,134,255,0.32); border-radius: 5px; padding: 0 0.25rem; margin-left: 0.3rem; vertical-align: 2px; text-decoration: none !important; cursor: pointer;}
    a.mbx-cite:hover {background: #3B6CF0; color: #FFFFFF !important; border-color: #3B6CF0;}
    .mbx-next {list-style: none; padding: 0 !important; margin: 0 !important;}
    .mbx-next li {display: flex; gap: 0.7rem; align-items: flex-start; padding: 0.65rem 0.8rem; margin: 0 0 0.45rem 0 !important; background: #101116; border: 1px solid var(--mb-border); border-radius: 12px; color: #D3D7E1; font-size: 0.89rem; line-height: 1.5;}
    .mbx-next li::before {content: "\\2192"; flex: none; color: #5B86FF; font-weight: 700;}
    .mbx-sources {display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.35rem 1.2rem; margin-top: 1.15rem; padding-top: 0.85rem; border-top: 1px solid var(--mb-border); font-size: 0.76rem; color: #6B7180;}
    .mbx-src-h {font-size: 0.64rem; font-weight: 700; letter-spacing: 0.13em; text-transform: uppercase; color: #565B69;}
    .mbx-src {color: #6B7180;}
    .mbx-src b {display: inline-block; min-width: 1rem; text-align: center; color: #A9BEFF; background: rgba(59,108,240,0.12); border-radius: 4px; font-size: 0.64rem; margin-right: 0.4rem; padding: 0 0.2rem;}
    .mbx-src a, .mbx-src .s {color: #9AA3B5 !important; text-decoration: none !important;}
    .mbx-src a:hover {color: #FFFFFF !important;}
    .mbx-q-title {font-size: 1.05rem; font-weight: 650; color: #FFFFFF; letter-spacing: -0.01em; line-height: 1.4; margin: 0.4rem 0 0.7rem 0;}
    .mbx-q-title .mbx-badge {margin-right: 0.6rem; vertical-align: 2px;}
    .mbx-warn {background: rgba(226,169,75,0.12); color: #F0C27A; border-color: rgba(226,169,75,0.35);}
    [class*="st-key-reject_"] button {background: transparent !important; color: #FF8A8E !important; border: 1px solid rgba(242,85,90,0.45) !important; box-shadow: none !important;}
    [class*="st-key-reject_"] button:hover {background: rgba(242,85,90,0.10) !important;}
    [class*="st-key-approve_"] button {background: #E9ECF3 !important; color: #0B0C10 !important; box-shadow: none !important;}
    [class*="st-key-approve_"] button p {color: #0B0C10 !important; font-weight: 600;}
    [class*="st-key-approve_"] button:disabled {background: #23252F !important;} [class*="st-key-approve_"] button:disabled p {color: #6B7180 !important;}
    .mbx-demo-note {font-size: 0.8rem; color: #F0C27A; background: rgba(226,169,75,0.08); border: 1px solid rgba(226,169,75,0.3); border-radius: 12px; padding: 0.55rem 0.8rem; margin: -0.5rem 0 1.15rem 0;}

    /* ---------- Shared pieces (review queue, other pages) ---------- */
    .mb-divider {border: none !important; border-top: 1px solid var(--mb-border) !important; margin: 1.2rem 0 !important;}
    .mb-greeting {font-family: Inter, sans-serif !important; color: #FFFFFF; font-weight: 600; letter-spacing: -0.03em;}
    .mb-wordmark {display: none;}
    .mb-why, .mb-dateline, .mb-subgreeting {color: var(--mb-slate) !important;}
    .mb-footer {color: #5F6574 !important; text-align: center; font-size: 0.78rem; margin-top: 2rem; letter-spacing: 0.02em;}
    .mb-source-chip {background: var(--mb-surface-2) !important; border: 1px solid var(--mb-border) !important; color: #9DB5FF !important; border-radius: 999px !important; padding: 0.1rem 0.6rem !important;}
    a {color: #9DB5FF;}
    .mb-demo-banner {background: rgba(255,196,92,0.16) !important; border: 1px solid rgba(255,210,130,0.45) !important; color: #FFE2A8 !important; border-radius: 14px !important; position: relative; z-index: 1;}
    .mb-discrepancy {background: rgba(242,85,90,0.08) !important; border: 1px solid rgba(242,85,90,0.35) !important; border-left: 3px solid var(--mb-burgundy) !important; border-radius: 14px !important; color: var(--mb-navy);}
    .mb-check-ok {color: #5EE3B1 !important; background: rgba(52,211,153,0.10); border: 1px solid rgba(52,211,153,0.25); border-radius: 999px; padding: 0.1rem 0.55rem; font-size: 0.75rem; font-weight: 600;}
    .mb-check-fail {color: #FF8A8E !important; background: rgba(242,85,90,0.10); border: 1px solid rgba(242,85,90,0.3); border-radius: 999px; padding: 0.1rem 0.55rem; font-size: 0.75rem; font-weight: 600;}
    .mb-flow-step {background: linear-gradient(180deg, #16171D, #121318) !important; border: 1px solid var(--mb-border) !important; border-radius: 16px !important; color: #FFFFFF !important; font-weight: 600; padding: 0.9rem 1rem !important; text-align: left !important;}
    .mb-flow-step span {display: block; font-family: "JetBrains Mono", monospace; font-size: 0.7rem; color: #5B86FF; margin-bottom: 0.25rem; font-weight: 600;}
    [data-testid="stExpander"] {background: #121318; border: 1px solid var(--mb-border) !important; border-radius: 18px !important; overflow: hidden;}
    [data-testid="stExpander"] summary {padding: 0.95rem 1.1rem !important;}
    [data-testid="stExpander"] summary, [data-testid="stExpander"] summary p {color: #FFFFFF !important; font-weight: 600 !important;}
    [data-testid="stExpander"] summary:hover {background: #16171D;}
    [data-testid="stExpander"] p, [data-testid="stExpander"] li {color: #CDD1DB !important;}
    [data-testid="stMetric"] {background: linear-gradient(180deg, #16171D, #121318); border: 1px solid var(--mb-border); border-radius: 18px; padding: 0.95rem 1.15rem;}
    [data-testid="stMetricLabel"] * {color: #8E94A3 !important;}
    [data-testid="stMetricValue"] * {color: #FFFFFF !important; font-weight: 600; letter-spacing: -0.02em;}
    [data-testid="stJson"], pre, code {background: #0E0F14 !important; color: #D7DBE5 !important; border-radius: 12px;}
    input, textarea, [data-baseweb="input"] > div, [data-baseweb="textarea"] > div, [data-baseweb="select"] > div {background: #111218 !important; color: var(--mb-navy) !important; border-color: var(--mb-border) !important; border-radius: 12px !important;}
    [data-testid="stForm"] {border: 1px solid var(--mb-border) !important; border-radius: 22px !important; background: linear-gradient(180deg, #15161C, #121318); padding: 1.4rem !important;}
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
# Item card (Dec 18 redesign): one card per published item, research-note style. Numbered citations,
# a strip of the item's own checked figures (values shown exactly as the verifier saw them, never
# recomputed), facts on the left, interpretation + "check next" on the right.
# ---------------------------------------------------------------------------
LOGO_SVG = (
    '<svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="mbg" x1="0" y1="0" '
    'x2="1" y2="1"><stop offset="0" stop-color="#8FB0FF"/><stop offset="1" stop-color="#2448B8"/></linearGradient></defs>'
    '<rect width="32" height="32" rx="9" fill="url(#mbg)"/>'
    '<path d="M8.5 21.5a7.5 7.5 0 0 1 15 0" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>'
    '<path d="M6.5 25h19" stroke="#fff" stroke-width="2.4" stroke-linecap="round" opacity=".55"/>'
    '<path d="M16 7.5v3M9.8 10.3l1.9 1.9M22.2 10.3l-1.9 1.9" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></svg>'
)


def esc(value) -> str:
    """HTML-escape model/snapshot text; '$' too, so Streamlit never reads it as LaTeX."""
    return html.escape(str(value if value is not None else ""), quote=True).replace("$", "&#36;")


def item_source_order(item: dict) -> list[str]:
    order: list[str] = []
    for sid in [s for f in item.get("facts", []) for s in f.get("source_ids", [])] + (
        (item.get("interpretation") or {}).get("source_ids", [])
    ):
        if sid not in order:
            order.append(sid)
    return order


def item_tags(item: dict, idx: dict[str, dict]) -> list[str]:
    """Tickers / series an item is about, read from its event id and cited sources."""
    tags: list[str] = []
    ids = ([item["event_id"]] if item.get("event_id") else []) + item_source_order(item)
    for sid in ids:
        if sid.split(":", 1)[0] in ("drop", "price", "macro") and ":" in sid:
            cands = [sid.split(":")[1]]
        else:
            cands = (idx.get(sid) or {}).get("tickers", []) or []
        for t in cands:
            if t and t not in tags:
                tags.append(t)
    return tags[:5]


def source_title(sid: str, idx: dict[str, dict]) -> tuple[str, str, str]:
    """(title, url, date) for a source id: same naming rules as source_chip."""
    row = idx.get(sid)
    if row:
        return row.get("title", sid), row.get("url", ""), (row.get("published_at") or "")[:10]
    parts = sid.split(":")
    if parts[0] == "price" and len(parts) > 1:
        return f"Price data — {parts[1]}", "", ""
    if parts[0] == "drop" and len(parts) > 1:
        return f"Detected event — {parts[1]}", "", parts[2] if len(parts) > 2 else ""
    return sid, "", ""


def cite_html(sid: str, order: list[str], idx: dict[str, dict]) -> str:
    n = order.index(sid) + 1
    title, url, when = source_title(sid, idx)
    tip = esc(f"{title} ({sid}{', ' + when if when else ''})")
    if url:
        return f'<a class="mbx-cite" href="{esc(url)}" target="_blank" title="{tip}">{n}</a>'
    return f'<span class="mbx-cite" title="{tip}">{n}</span>'


def figure_html(fig: dict) -> str:
    """One checked figure, value printed exactly as stored (no rounding)."""
    v, unit = fig.get("value"), (fig.get("unit") or "").strip()
    num = f"{v:,}" if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) >= 10000 else str(v)
    short = {"USD per barrel": "$/bbl", "USD per million BTU": "$/MMBtu", "USD per share": "$/sh"}.get(unit, unit)
    if unit == "%":
        shown = f"{num}%"
    elif unit.lower() == "x":
        shown = f"{num}x"
    elif unit == "USD":
        shown = f"&#36;{esc(num)}"
    else:
        shown = f'{esc(num)}<small>{esc(short)}</small>' if short else esc(num)
    tone = ""
    if isinstance(v, (int, float)) and "pct" in str(fig.get("field", "")):
        tone = " neg" if v < 0 else (" pos" if v > 0 else "")
    return (f'<div class="mbx-fig"><div class="mbx-fig-v{tone}">{shown}</div>'
            f'<div class="mbx-fig-l" title="{esc(fig.get("label", ""))}">{esc(fig.get("label", ""))}</div></div>')


def item_card_html(item: dict, idx: dict[str, dict]) -> str:
    order = item_source_order(item)
    facts = item.get("facts", [])
    all_figs = [g for f in facts for g in f.get("figures", [])]
    # Key figures: the latest-dated figure of each fact (date read from the figure's "value@YYYY-MM-DD"
    # field; otherwise the fact's last figure), then the rest, up to four.
    def latest(figs: list[dict]) -> dict:
        dated = [g for g in figs if "@" in str(g.get("field", ""))]
        return max(dated, key=lambda g: str(g["field"]).split("@", 1)[1]) if dated else figs[-1]
    lasts = [latest(f["figures"]) for f in facts if f.get("figures")]
    key_figs = (lasts + [g for g in all_figs if g not in lasts])[:4]

    badges = "".join(f'<span class="mbx-tag">{esc(t)}</span>' for t in item_tags(item, idx))
    checks = item.get("checks", [])
    if checks and all(c.get("passed") for c in checks):
        badges += f'<span class="mbx-badge mbx-ok">&#10003; Verified · {len(checks)}/{len(checks)} checks</span>'
    if all_figs:
        badges += f'<span class="mbx-badge mbx-muted">{len(all_figs)} figures matched to source data</span>'

    facts_html = "".join(
        f'<div class="mbx-fact">{esc(f.get("text", ""))}'
        f'{"".join(cite_html(s, order, idx) for s in f.get("source_ids", []))}</div>'
        for f in facts
    )
    right = ""
    interp = item.get("interpretation")
    if interp:
        conf = str(interp.get("confidence") or "n/a").lower()
        level = {"low": 1, "medium": 2, "high": 3}.get(conf, 0)
        bars = "".join(f'<i class="{"on" if k < level else ""}"></i>' for k in range(3))
        right += (
            f'<div class="mbx-label"><span class="d m"></span>AI interpretation · not a fact'
            f'<span class="mbx-conf" title="Model confidence: {esc(conf)}">{bars}{esc(conf)}</span></div>'
            f'<div class="mbx-interp">{esc(interp.get("text", ""))}'
            f'{"".join(cite_html(s, order, idx) for s in interp.get("source_ids", []))}</div>'
        )
    if item.get("check_next"):
        right += ('<div class="mbx-label mbx-gap"><span class="d b"></span>What I&#39;d check next</div><ol class="mbx-next">'
                  + "".join(f"<li>{esc(c)}</li>" for c in item["check_next"]) + "</ol>")

    sources = ""
    for n, sid in enumerate(order, 1):
        title, url, when = source_title(sid, idx)
        label = esc(title if len(title) <= 70 else title[:67] + "...")
        link = f'<a href="{esc(url)}" target="_blank">{label}</a>' if url else f'<span class="s">{label}</span>'
        sources += f'<div class="mbx-src"><b>{n}</b>{link}{f" · {esc(when)}" if when else ""}</div>'

    why = f'<div class="mbx-why">{esc(item["why_it_matters"])}</div>' if item.get("why_it_matters") else ""
    figs = f'<div class="mbx-figs">{"".join(figure_html(g) for g in key_figs)}</div>' if key_figs else ""
    return (
        f'<div class="mbx-card"><div class="mbx-card-head"><div class="mbx-rank">{int(item.get("rank", 0)):02d}</div>'
        f'<div class="mbx-head-main"><div class="mbx-tags">{badges}</div>'
        f'<div class="mbx-title">{esc(item.get("headline", ""))}</div>{why}</div></div>{figs}'
        f'<div class="mbx-grid"><div><div class="mbx-label"><span class="d g"></span>Verified facts</div>{facts_html}</div>'
        f'<div>{right}</div></div>'
        f'<div class="mbx-sources"><div class="mbx-src-h">Sources</div>{sources}</div></div>'
    )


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

st.sidebar.markdown(
    f'<div class="mbx-brand">{LOGO_SVG}<div><div class="mbx-brand-name">Morning Brief</div>'
    '<div class="mbx-brand-sub">Pre-market intelligence for analysts</div></div></div>',
    unsafe_allow_html=True,
)
date = st.sidebar.selectbox("Morning", dates, format_func=date_display)
profile_dir = RUNS / date
profiles_with_runs = sorted([p.name for p in profile_dir.iterdir() if p.is_dir()]) if profile_dir.exists() else []

if not profiles_with_runs:
    st.error(f"No reader output under `runs/{date}/`.")
    st.stop()

page_labels = {"brief": "Morning Brief", "profile": "My Profile", "scenes": "Behind the Scenes"}
page_key = st.sidebar.radio("Section", list(page_labels.keys()), format_func=lambda k: page_labels[k])

st.sidebar.markdown(
    '<div class="mbx-trust"><div class="mbx-trust-h">Built-in safeguards</div>'
    '<div class="mbx-trust-row"><b>&#10003;</b>Every number checked in code against the source data</div>'
    '<div class="mbx-trust-row"><b>&#10003;</b>Facts kept apart from AI interpretation</div>'
    '<div class="mbx-trust-row"><b>&#10003;</b>No hindsight: later sources never explain earlier events</div>'
    '<div class="mbx-trust-row"><b>&#10003;</b>Never gives buy / sell advice</div></div>',
    unsafe_allow_html=True,
)

CRUMBS = {"brief": "Today's brief", "profile": "Profile &amp; preferences", "scenes": "Behind the scenes"}
st.markdown(
    f'<div class="mbx-topbar"><div class="mbx-crumbs">{LOGO_SVG}<b>Morning Brief</b><i>/</i>{CRUMBS[page_key]}</div>'
    f'<div class="mbx-pills"><span class="mbx-pill"><span class="mbx-dot"></span>{esc(date_display(date))}</span>'
    '<span class="mbx-pill">Frozen data snapshot · no live browsing</span></div></div>',
    unsafe_allow_html=True,
)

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
        st.markdown(f'<div class="mbx-eyebrow"><span class="mbx-dot"></span>Pre-market brief · as of {esc(when)}</div>',
                    unsafe_allow_html=True)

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

        figures_checked = sum(len(f.get("figures", [])) for i in verified.get("items", []) for f in i.get("facts", []))
        kpis = [
            ("Published", len(published), "cleared every check", ""),
            ("Needs your review", len(queue), "stopped by a check · you decide", " alert" if queue else ""),
            ("Figures checked", figures_checked, "matched in code to the snapshot", ""),
            ("Quiet tickers", len(quiet), "covered, nothing to report", ""),
        ]
        st.markdown(
            '<div class="mbx-kpis">' + "".join(
                f'<div class="mbx-kpi{cls}"><div class="mbx-kpi-l">{label}</div><div class="mbx-kpi-v">{value}</div>'
                f'<div class="mbx-kpi-s">{sub}</div></div>' for label, value, sub, cls in kpis
            ) + "</div>",
            unsafe_allow_html=True,
        )

    if published:
        st.markdown(
            f'<div class="mbx-section"><div class="mbx-h">Today\'s top developments</div>'
            f'<span>{len(published)} published · ranked by your priorities · click a number to open its source</span></div>',
            unsafe_allow_html=True,
        )
    for item in published:
        changed_here = bool(defense_log and defense_log.get("item_rank") == item.get("rank"))
        st.markdown(item_card_html(item, idx), unsafe_allow_html=True)
        if changed_here:
            st.markdown(
                f'<div class="mbx-demo-note">Demonstration only: the figure {esc(defense_log["change"]["figure"])} was changed '
                f'from {esc(defense_log["change"]["before"])} to {esc(defense_log["change"]["after"])} on purpose, '
                "elsewhere in this run.</div>",
                unsafe_allow_html=True,
            )

    if not published:
        st.caption("Nothing cleared review this morning — see Needs review below.")

    decisions_path = run_dir / "review_decisions.json"
    decisions = json.loads(decisions_path.read_text(encoding="utf-8")) if decisions_path.exists() else {}
    NON_OVERRIDABLE = {"advice", "injection"}

    with st.expander(f"Needs review ({len(queue)}) — stopped by a check, a person decides", expanded=bool(queue)):
        for item in queue:
            item_key = item.get("event_id") or f"rank:{item['rank']}"
            st.markdown(f'<div class="mbx-q-title"><span class="mbx-badge mbx-warn">Held for review</span>{esc(item["headline"])}</div>',
                        unsafe_allow_html=True)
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
    for n, (c, step) in enumerate(zip(cols, steps), 1):
        c.markdown(f'<div class="mb-flow-step"><span>0{n}</span>{step}</div>', unsafe_allow_html=True)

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
