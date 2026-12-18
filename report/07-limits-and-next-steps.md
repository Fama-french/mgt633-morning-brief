# 7. Limits and next steps

> Owner: Leo. Filled 2026-12-18 (Lourdes, with Claude Code) from the real runs (#12/#28) and the test results
> (#14/#15). Every number links to a file. Target ≈ 200 words.

**What doesn't work yet.**
- **Not live.** Two frozen mornings, daily closing prices: can't tell if a story came before or after the drop *within* the day.
- **Thin real news.** Alpha Vantage's news feed isn't free, so real news is mostly 8-K press releases; rumors and conflicts are mostly our planted documents.
- **Long filings are cut** at 6,000 characters ([`context.py`](../pipeline/brief/context.py)): 26 of 75 documents sent to Maya were cut in the real run, 8 of 25 for Daniel ([`run_log.json`](../runs/2026-12-10/maya_oil_gas/run_log.json)).
- **Checks can be too strict.** The number checker stopped Maya's top item and two of Daniel's — not a wrong fact, but "what to check next" cited SEC item numbers ("2.06", "7.01", "8.01") read as bare figures (§2/§3, T19). The timeline-check false alarm expected from hand-made data didn't recur (0 of 8 items).
- **Overhead in token counts.** Claude Code's subscription estimate runs ~36% above list price ($0.667 vs. $0.489, [`cost_per_brief.md`](../costs/tables/cost_per_brief.md)).
- **Commodity prices arrive late.** FRED publishes oil/gas prices a median 5 days late ([lag](../data/calibration/results/fred_publication_lag.json)).
- **Daniel rarely gets a price alert:** 8 in 97 trading days at his threshold ([grid](../data/calibration/results/equity_grid.csv)); his brief rests on filings and rates instead.
- **Narrow by design:** two readers, price drops only, US sources, English.

**Next month.**
1. Run live at 06:00 on trading days and email the brief.
2. Read filings by section instead of cutting them; add intraday prices.
3. More event types: guidance cuts, reserve builds, rating changes.
4. Use analysts' approve/reject decisions in "Needs review" to tune the checks and the ranking.
5. What our analyst asked for: ranking by portfolio exposure, competitor news, consensus changes ([notes](../docs/research/analyst-interviews.md)).
