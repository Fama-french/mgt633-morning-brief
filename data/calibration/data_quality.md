# Data-quality findings (Issue #1) — evidence for the report

Each finding names the file that proves it. Cache paths are under `data/cache/` (git-ignored; re-creatable with the
scripts in this folder). Files under `data/calibration/results/` are meant to be committed.
Found 2026-12-12 while building the draft universe. Candidate uses: report §2 (It works), §4 (What it costs: data tiers), §7 (Limits).

## Timeliness and point-in-time

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| 1 | **FRED commodity prices arrive late.** For WTI, Brent and Henry Hub (Jul 8 – Dec 11, 2026), the first-publication lag was 1–8 calendar days (median 5). **0%** of daily values were published on their own observation day. At **06:00 ET on both Dec 10 and Dec 11**, the latest value FRED had published was **Dec 8**. | `results/fred_publication_lag.json` (from FRED vintages, `cache/fred/*__vintages_*`) | Using FRED, a brief can never report "yesterday's" commodity move. A commodity drop can appear only 2+ days later, and the brief must say so. Affects the commodity half of D3 |
| 2 | **Alpha Vantage commodity prices are not faster.** Its docs say WTI, Brent and Natural Gas are "retrieved from FRED". It offers no vintage history, so we cannot show when a value became available. | alphavantage.co/documentation (Commodities section, read 2026-12-12) | No timeliness gain, and weaker point-in-time proof than FRED. FRED stays preferred |
| 3 | **Free price history is short.** `TIME_SERIES_DAILY` compact returns the latest 100 bars (here 2026-07-23 … 2026-12-11, 98 up to Dec 9). Full history and adjusted prices are premium. | `results/av_endpoint_probe.json`; docs | The equity calibration window is about 5 months. Splits and dividends must be adjusted by us |
| 4 | **News is premium.** `NEWS_SENTIMENT` answered "This is a premium endpoint." | `results/av_endpoint_probe.json` | The architecture's Alpha Vantage news source is not available on the free tier (for Leo; options in README) |
| 5 | **Listing transfer shortens history.** Texas Capital moved from Nasdaq to the Texas Stock Exchange (8-K Item 3.01, 2026-09-14). Alpha Vantage has only 22 bars under the new ticker TXCP (from 2026-11-11). | `cache/alpha_vantage/TIME_SERIES_DAILY/TXCP.json`; [8-K](https://www.sec.gov/Archives/edgar/data/1077428/000107742826000061/tcbi-20260914.htm) | Too short to calibrate on. The EDGAR exchange list now includes `TXSE` (14 tickers) |

## Filing data (SEC XBRL) inconsistencies

| # | Finding | Evidence | How handled |
|---|---|---|---|
| 6 | **Mistyped date.** REPX's 10-K/A filed 2024-04-03 tags its share count (20,400,032) with date **2029-04-03**, so a naive "latest date" rule picks a 2024 number as newest. | `companyconcept/CIK0001001614/dei/EntityCommonStockSharesOutstanding.json`, accn 0001140361-24-017654 | Screener ignores values dated after their own filing date and takes the most recently *filed* value (REPX now 22.12M shares, 10-Q 2026-11-04) |
| 7 | **Scaling error.** WTTR public float jumps from $1.0B (2024) to **$837.4B** (FY2025 10-K, filed 2026-02-18). | WTTR `dei/EntityPublicFloat` rows | Public float used only as an ordering aid, never as market cap |
| 8 | **Multi-class companies report no share count.** INR, RNGR, LBRT have no undimensioned `EntityCommonStockSharesOutstanding` rows. | companyconcept responses (0 rows) | Market cap not computed. These names were excluded rather than estimated |
| 9 | **Public float is stale.** Most values are as of 2025-06-30 (measured at end of the prior Q2). | `results/screen_*.csv` `public_float_asof` | Market cap = Dec 9 close × latest 10-Q cover shares instead |
| 10 | **"8-K 3.01" is ambiguous.** It covers both delisting notices and voluntary listing transfers (see #5). | 8-K text | Flags are read, not auto-excluded |

## Classification judgments

| # | Finding | Evidence | How handled |
|---|---|---|---|
| 11 | **Oil vs gas depends on the measure.** WTI: about 50% gas by volume but 65% oil by revenue. SD: about 49% gas by volume, 49% oil by revenue (FY2025; our arithmetic from 10-K tables, 6 Mcf = 1 Boe). | `universe_sources.md` | Labeled "mixed", not "gas-weighted" |
| 12 | **Pre-deal mix may be outdated.** DEC reported 72% gas (Q3 2026 10-Q), then closed a **$1.8B Midland Basin (oil) acquisition on 2026-11-19**. No combined mix was filed by Dec 9. | DEC [10-Q](https://www.sec.gov/Archives/edgar/data/1922446/000192244626000108/dec-20260930.htm) · [8-K 2026-11-20](https://www.sec.gov/Archives/edgar/data/1922446/000114036126045091/ef20085978_8k.htm) | Shown as "gas-weighted as of Q3 2026; mix shifting toward oil after Nov 19" |
| 13 | **Distressed sub-$1 stock.** ABR fell from $5.02 (2026-07-23) to $0.7713 (2026-12-09) on heavy volume. | `cache/alpha_vantage/TIME_SERIES_DAILY/ABR.json` | Excluded from the universe and from all core deliverables (the optional stress test was dropped 2026-12-12); no further ABR requests |

## Provider limits we could not fully verify
- The free per-minute limit is not documented, so requests are spaced 15 s apart.
- The Alpha Vantage terms of service (PDF) could not be read as text, so we use one key and never pool keys.
- "Unlimited requests for verified educational projects" appears on the support page, but no application process is described.
