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

## Design notes
- Facts and interpretation must *look* different (e.g., interpretation in an outlined box labeled "Interpretation, not fact").
- A small footer on every brief: "Not investment advice. Decisions stay with the analyst."
- Readable in 5 minutes: 3 items above the fold.

## Done when
- [ ] Works with the sample file in `runs/sample/` before the real pipeline is ready
- [ ] All 3 pages work on real `runs/2026-12-10/` output
- [ ] A classmate who has never used Claude opens it and understands the brief without help
