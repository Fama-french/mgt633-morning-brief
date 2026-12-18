# Data costs

Source: `costs/pricing.yaml` (checked 2026-12-14).

| Source | USD per month | Limit | Where checked |
|---|---|---|---|
| Alpha Vantage, free tier (what we use) | $0.00 | 25 requests/day | https://www.alphavantage.co/premium/ (read 2026-12-14) |
| Alpha Vantage, cheapest premium plan | $49.99 | 75 requests/min, no daily limit | https://www.alphavantage.co/premium/ (read 2026-12-14; cheapest monthly plan) |
| SEC EDGAR | $0.00 | – | https://www.sec.gov/os/accessing-edgar-data (public, free; fair-access limit 10 requests/s) |
| FRED (St. Louis Fed) | $0.00 | – | https://fred.stlouisfed.org/docs/api/fred/ (free API key) |

The free tier's 25 requests a day is why snapshots are cached and fetched in batches; a firm running every morning needs a premium plan.
