# app/ — what a non-Claude user opens

`streamlit run app/app.py`. It only **reads** `runs/` and `profiles/`. No AI runs inside the app
(behind-the-scenes design, decision D1).

**Owner:** Lourdes. **Feeds:** report §2 (it works) and the video.

## Pages (signed: 3 pages)
1. **Brief**: choose morning + reader. Top items: headline, facts with clickable source links, interpretation
   (visibly labeled, with confidence), "check next". Then collapsed sections: **"Needs review"** (items the checks stopped,
   with the failed check and reason, plus Approve/Reject saved to `runs/<date>/<profile>/review_decisions.json`),
   "Left out for you" and "Quiet tickers".
2. **Behind the scenes**: exact prompt sent, model, tokens in/out, cost, check report.
3. **My profile**: edit tickers, priorities and thresholds; saves YAML to `profiles/`.

## Visual identity (2026-12-18 redesign)
Institutional-research look: warm off-white canvas (`#F7F8FA`), navy type (`#142338`), an editorial
serif (Georgia) for the wordmark/headlines paired with system sans for body text, forest green for
verified facts, amber for AI interpretation and demo banners, burgundy for flagged discrepancies.
Theme lives in `.streamlit/config.toml`; the rest is CSS injected once at the top of `app.py`.

- **Header**: "Morning Brief" wordmark + a big `st.segmented_control` to switch analysts (Maya/Daniel
  shown by name and beat, never the raw `profile_id`) — this is the core personalization demo moment.
- **Sources**: resolved to the document's real `title`, with the raw `source_id` + publish date only in
  the hover tooltip. `price:`/`drop:` ids (no document) get a plain, non-link label — never a fake URL.
- **Needs review**: shows a green/red checklist per rule (numbers/sources/timeline/advice/injection).
  A failed `advice` or `injection` check (non-overridable) disables the Approve button outright. The
  video's number-checker demo (`runs/defense-demo/*/defense_log.json`, if present for that run) renders
  as an explicit Reported value / Source value / Reason panel, captioned as a deliberate demonstration.
- **Demo-mode labeling**: a `verified.json` `_note` field (hand-made fixtures) or a sibling
  `defense_log.json` renders an amber banner so sample/safety-demo data is never mistaken for a real run.
- QA: `video/production/screenshot.js` (Playwright + Node, `npm install` in that folder first) captures
  every page at 1440×900 / 1920×1080 / 1280×720 into `app/screenshots/` for design review.

## Design notes
- Facts and interpretation must *look* different (e.g., interpretation in an outlined box labeled "Interpretation, not fact").
- A small footer on every brief: "Not investment advice. Decisions stay with the analyst."
- Readable in 5 minutes: 3 items above the fold.
- Source links: resolved from `data/snapshots/<date>/sources.jsonl` (falls back to the flat
  `data/snapshots/sources.jsonl` used before #4 lands). A `source_id` with no match in either file renders as
  plain `` `code` `` instead of a dead link.
- "My profile" saves by overwriting the YAML with `yaml.safe_dump` — this **loses the file's comments**
  (e.g. the "pending Karl's calibration" notes). Acceptable trade-off for a simple editor; re-add any comment
  worth keeping by hand after a save, or tell Lourdes if that's a problem.
- Approve/Reject decisions key off `event_id`, falling back to `rank:<n>` for the synthetic "advice filter" demo
  item that has no `event_id` (see `runs/sample/maya_oil_gas/verified.json`).

## Put it on the web (class demo, Streamlit Community Cloud, free)
The app needs no API key: it only shows briefs that `run_morning` already wrote to `runs/` and that are pushed to `main`.
1. Sign in at share.streamlit.io with the GitHub account that owns the repo, and let Streamlit read private repos.
2. **Create app** → repo `Fama-french/mgt633-morning-brief`, branch `main`, main file `app/app.py`. In advanced
   settings, pick Python 3.12. Add **no** secrets.
3. Settings → Sharing: keep the app **private** and invite viewers by email (team, instructor). The free tier allows one private app.
4. Each push to `main` (e.g. new `runs/`) updates the app. Put the URL in report §2.

On the hosted app, anything the app writes (Approve/Reject in "Needs review", profile edits) is lost when the app
restarts, because the server's disk is temporary. That's fine for the demo. To keep a decision, run the app locally and commit the file.

## Done when
- [x] Works with the sample file in `runs/sample/` before the real pipeline is ready
- [ ] All 3 pages work on real `runs/2026-12-10/` output (blocked on #12 — no real run exists yet)
- [ ] A classmate who has never used Claude opens it and understands the brief without help (not yet tested with a classmate)
