# Monthly bill for the launch plan

API = cost per brief ($0.4652, claude-opus-5-5) × briefs. Source: `costs/logs/runs.jsonl` (27 real run(s)); prices `costs/pricing.yaml` (checked 2026-12-14).

| Plan | Briefs/month | API | Data | Hosting | Total |
|---|---|---|---|---|---|
| Class launch | 44 | $20.47 | $0.00 (free tiers: Alpha Vantage, EDGAR, FRED) | $0.00 (Streamlit Community Cloud, free) | $20.47 |
| Firm, 10,000 briefs/month | 10,000 | $4,652.36 | $49.99 (Alpha Vantage cheapest premium plan; EDGAR, FRED free) | not priced (firm's own server, not priced) | $4,702.35 + hosting |

Class launch: 2 readers (Maya, Daniel) x 22 mornings; hosting free on Streamlit Community Cloud (report/02, launch plan).
