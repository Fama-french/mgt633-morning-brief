# app/ — what a non-Claude user opens

`streamlit run app/app.py`. It only **reads** `runs/` and `profiles/`. No AI runs inside the app
(behind-the-scenes design, decision D1).

**Owner:** Lodes. **Feeds:** report §2 (it works) and the video.

## Pages
1. **Brief**: choose morning + reader. Show the top items: headline, facts with clickable source links,
   interpretation (visibly labeled, with confidence), "check next". Collapsed: "left out for you" and "quiet tickers".
2. **My profile**: edit tickers, priorities, thresholds, language; saves YAML to `profiles/`.
3. **Review queue**: items with `status: needs_review`, showing the failed check and its detail, plus Approve/Reject
   buttons (decisions saved to `runs/<date>/<profile>/review_decisions.json`).
4. **Behind the scenes**: exact prompt sent, model, tokens in/out, cost, verifier report.

## Design notes
- Facts and interpretation must *look* different (e.g., interpretation in an outlined box labeled "Interpretation, not fact").
- A small footer on every brief: "Not investment advice. Decisions stay with the analyst."
- Readable in 5 minutes: 3 items above the fold.

## Done when
- [ ] Works with the sample file in `runs/sample/` before the real pipeline is ready
- [ ] All 4 pages work on real `runs/2026-12-10/` output
- [ ] A classmate who has never used Claude opens it and understands the brief without help
