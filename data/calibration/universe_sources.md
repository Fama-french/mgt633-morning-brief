# Draft universe and supporting sources (Issue #1) — NOT APPROVED

Karl's preliminary picks (2026-12-12), for Leo's approval. `profiles/*.yaml` and `docs/decisions.md` are unchanged.
Market cap = Alpha Vantage close on 2026-12-09 × shares outstanding on the latest 10-Q cover filed by 2026-12-09
(`results/screen_*.csv`; prices in `data/cache/alpha_vantage/`). Mix figures are quoted from filings, or computed by us from
filing tables at 6 Mcf = 1 Boe (marked *computed*). No company is described as "thinly covered"; we have no evidence on coverage.
Data issues behind these judgments: [data_quality.md](data_quality.md).

## Maya — oil & gas (7 producers + 3 services, $300M–$2B indicative)

| Ticker | Role / mix | Mkt cap 12-09 | Evidence | Source |
|---|---|---|---|---|
| HPK | Producer, **oil-weighted** (Permian) | $984M | Proved reserves "83% crude oil and NGL … 17% natural gas" | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1792849/000143774926007770/hpe20251231_10k.htm) |
| REPX | Producer, **oil-weighted** (Permian) | $861M | 2025 production "approximately 60% oil, 18% natural gas and 22% NGLs" | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1001614/000100161426000011/rep-20251231.htm) |
| VTS | Producer, **oil-weighted**, non-operated (Bakken) | $597M | ND/MT proved reserves 45,860 MBoe "(65% oil)", 96% of total | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1944558/000194455826000009/vitesse-20251231.htm) |
| WTI | Producer, **mixed** (offshore Gulf) | $457M | 2025: gas ≈50% of volume, oil ≈65% of revenue (oil $327.8M of $501.5M) — *computed* | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1288403/000110465926028315/wti-20251231x10k.htm) |
| SD | Producer, **mixed** (Mid-Continent) | $456M | 2025: gas ≈49% of volume (19,802 MMcf of 6,768 MBoe), oil ≈49% of revenue ($77.3M of $156.4M) — *computed* | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1349436/000162828026015318/sd-20251231.htm) |
| BKV | Producer, **gas-weighted** (Barnett / Marcellus) | $1,243M | 2025 production "approximately 77% natural gas and approximately 23% NGLs" | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1838406/000162828026015661/bkv-20251231.htm) |
| DEC | Producer, **gas-weighted as of Q3 2026** (Appalachia, Mid-Con) — *price check pending* | pending | "% Natural gas (Mcfe basis) 72%" (Q3 2026). Closed a $1.8B Midland Basin acquisition (≈480 net wells) on 2026-11-19, so the mix is shifting toward oil; no combined mix filed by Dec 9. The 8-K 2.01 flags are DEC's own acquisitions, not a takeover | [10-Q Q3 26](https://www.sec.gov/Archives/edgar/data/1922446/000192244626000108/dec-20260930.htm) · [8-K 11-20](https://www.sec.gov/Archives/edgar/data/1922446/000114036126045091/ef20085978_8k.htm) |
| PUMP | Services: hydraulic fracturing, wireline (Permian) | $784M | "located in Midland, Texas … hydraulic fracturing, wireline … North American oil and natural gas" | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1680247/000168024726000028/pump-20251231.htm) |
| ACDC | Services: well stimulation + in-basin frac sand | $628M | "four reportable segments which we operate within the United States of America"; sand mines in Haynesville, Permian, Eagle Ford | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1881487/000119312526106120/acdc-20251231.htm) |
| TTI | Services: completion fluids, water & flowback | $874M | 2025 revenue: United States $433.7M of $630.9M total (≈69% US, *computed*); also Europe $114.2M, South America $65.6M | [10-K FY25](https://www.sec.gov/Archives/edgar/data/844965/000084496526000015/tti-20251231.htm) |

Fallback if DEC fails the checks: **GRNT** (non-operated; 67% of proved reserves in the Permian; proved-developed-producing
reserves 21,141 MBbl oil and 155,327 MMcf gas → ≈55% gas, *computed*; no merger flags). *Price check pending.*
[10-K FY25](https://www.sec.gov/Archives/edgar/data/1928446/000192844626000007/grnt-20251231.htm)

Coverage of both commodities: oil-weighted HPK, REPX, VTS · gas-weighted BKV, DEC · mixed WTI, SD.

Set aside after price checks: AMPY $132M, EPSN $165M, REI $263M (below $300M) · CLB $395M (non-US = 66% of 2025 revenue) ·
NBR $1,278M (2025 average rigs: U.S. 69.9 vs international 88.4). Rule-based exclusions without price checks are listed in `README.md`.

## Daniel — CRE credit (2 equity REITs + 1 commercial mortgage REIT + 1 CRE-exposed regional bank)

| Ticker | Role | Mkt cap 12-09 | Evidence | Source |
|---|---|---|---|---|
| IVT | Equity REIT, retail (Sun Belt grocery-anchored). **Verified Texas/Houston exposure** | $2,428M | Annualized base rent: Austin 15.4%, **Houston 9.7%**, Dallas-Fort Worth 8.5%, San Antonio 4.1% | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1307748/000130774826000045/ivtp-20251231.htm) |
| CUZ | Equity REIT, office (Sun Belt) | $4,895M | Segments Austin, Atlanta, Charlotte, Tampa, Phoenix, Dallas; "other markets … Houston and Nashville"; "a non-core office property in Houston" | [10-K FY25](https://www.sec.gov/Archives/edgar/data/25232/000002523226000014/cuz-20251231.htm) |
| TRTX | Commercial mortgage REIT — *price check pending* | pending | Loans by commitment: 53.4% multifamily, 10.6% office (Dec 31, 2025); holds a foreclosed office property in Houston, TX | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1630472/000163047226000004/trtx-20251231.htm) |
| HTH | Regional bank, Texas (Dallas). **Verified Houston exposure** | $1,926M | CRE loans "approximately 41% of our banking segment's loan portfolio"; non-owner-occupied CRE $2.12B = 23.9% of loans held for investment; real estate loans secured in Dallas-Fort Worth 32%, Austin 17%, **Houston 6%**, San Antonio 5% | [10-K FY25](https://www.sec.gov/Archives/edgar/data/1265131/000110465926015264/hth-20251231x10k.htm) |

**Considered and excluded:** ABR, commercial mortgage REIT ($142M; below the $300M floor). It foreclosed on
Houston properties backing non-accruing bridge loans (2024, Oct 2025), and its price fell from $5.02 to $0.7713 (Jul 23 → Dec 9, 2026).
[10-K FY25](https://www.sec.gov/Archives/edgar/data/1253986/000125398626000019/abr-20251231.htm)

Set aside: **TXCP**, which has the strongest documented Houston CRE exposure ($713.7M, 13.2% of CRE collateral) but only
22 Alpha Vantage bars after its Nasdaq → Texas Stock Exchange move.

**Benchmark limitation (XLRE):** XLRE tracks large equity REITs. For TRTX (a lender) and HTH (a bank), "relative to XLRE"
mixes sector moves with rate and credit moves. Calibration reports Daniel with and without the relative condition.
