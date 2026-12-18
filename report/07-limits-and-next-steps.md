# 7. Limits and next steps

> Owner: Leo. **Draft, Dec 18.** **TO FILL** items need the real runs (#12) and the test results (#14, #15).
> Every number links to a file. Target ≈ 200 words.

**What doesn't work yet.**
- **Not live.** Two frozen mornings, daily closing prices: it can't tell whether a story came out before or after the drop *within* the day.
- **Thin real news.** Alpha Vantage's news feed isn't free, so real news is limited to press releases filed with 8-Ks; rumors and conflicting reports are mostly our planted documents.
- **Long filings are cut** at 6,000 characters ([`context.py`](../pipeline/brief/context.py)) to control cost, so something deep in a 10-Q can be missed. **TO FILL:** documents cut in the real run (`run_log.json`).
- **Checks can be too strict.** On hand-made test data, the model cited a late filing only to rule it out, and the timeline check stopped the item. **TO FILL** from the real runs and prompt v2 (§3), or cut.
- **Overhead in token counts.** Claude Code adds its own context to each call. **TO FILL:** the measured gap vs a direct API call ([costs/tables/](../costs/README.md)).
- **Commodity prices arrive late.** FRED publishes oil and gas prices a median 5 days after the date they describe, so at 06:00 on Dec 10 the newest known price was Dec 8 ([lag](../data/calibration/results/fred_publication_lag.json)). A commodity alert can be days old.
- **Daniel rarely gets a price alert.** CRE names seldom fall 3% in a day: 8 alerts in 97 trading days at his threshold ([grid](../data/calibration/results/equity_grid.csv)). His brief rests on filings and rates.
- **Narrow by design:** two readers, price drops only, US sources, English.

**Next month.**
1. Run live at 06:00 on trading days and email the brief.
2. Read filings by section instead of cutting them; add intraday prices.
3. More event types: guidance cuts, reserve builds, rating changes.
4. Use analysts' approve/reject decisions in "Needs review" to tune the checks and the ranking.
5. What the analyst we interviewed asked for: ranking by portfolio exposure, competitor news, changes versus consensus ([notes](../docs/research/analyst-interviews.md)).
