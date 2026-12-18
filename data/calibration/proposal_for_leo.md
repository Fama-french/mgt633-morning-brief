# Issue #1 — preliminary ticker proposal (D5) for Leo

From: Karl · 2026-12-12 · Status: **preliminary, for approval**. Threshold (D6) follows after calibration.
Full evidence (10-K quotes and links for every name): [universe_sources.md](universe_sources.md) · data issues: [data_quality.md](data_quality.md)

## Proposed universe (16 price series, as signed in C5)

**Maya — oil & gas** (benchmark XOP; market cap $300M–$2B on Dec 9 close)
- Oil-weighted producers: **HPK** ($984M), **REPX** ($861M), **VTS** ($597M)
- Gas-weighted producers: **BKV** ($1,243M), **DEC** (price check pending; fallback GRNT)
- Mixed producers: **WTI** ($457M, offshore Gulf), **SD** ($456M)
- Oilfield services: **PUMP** ($784M), **ACDC** ($628M), **TTI** ($874M)
- Commodities: WTI, Brent, Henry Hub (FRED)

**Daniel — CRE credit** (benchmark XLRE)
- Equity REITs: **IVT** (retail; Houston = 9.7% of rent), **CUZ** (Sun Belt office)
- Commercial mortgage REIT: **TRTX** (price check pending; holds a foreclosed Houston office)
- Regional bank: **HTH** (Texas; CRE ≈41% of bank loans; Houston 6% of real estate loans)

How names were picked: EDGAR industry codes → US-listed, files 10-Qs, no pending merger, tender or delisting → market cap from
the Dec 9 close × latest 10-Q shares → business, mix and Texas exposure read from each 10-K. Figures are as of 2026-12-09.

## Three things you should know now
1. **Alpha Vantage news is premium.** The free key returned "This is a premium endpoint" for `NEWS_SENTIMENT`. Fallback
   without changing the architecture: EDGAR 8-K press releases plus planted news documents. Adding another news source would need your decision.
2. **Commodity prices are 2+ days late.** FRED had published nothing after **Dec 8** by 06:00 ET on Dec 10 or Dec 11, and
   Alpha Vantage's commodity data is "retrieved from FRED". So a commodity drop cannot be "yesterday's news" in our brief. This affects D3.
   One option for you and the team: use same-day commodity ETF closes as proxies (e.g. oil and gas ETFs). That would add new series
   and need a decision. Not done.
3. **XLRE is a weak benchmark for a lender and a bank.** We keep it (signed) and report Daniel's results with and without the relative test.

## Timing
Free Alpha Vantage tier: 25 requests/day. Price checks plus dividend and split data for these 16 series take two more days
(Dec 13–14). The threshold calibration follows right after. Your OK on the names now lets Anna start the answer key.

## Ask
Approve these tickers (D5) as preliminary, or tell me which to swap. I will not mark D5/D6 signed or edit `profiles/` until you confirm.
