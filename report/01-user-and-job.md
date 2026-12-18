# 1. The user, the job, and what's new

> Owner: Lourdes. Target ~400 words. Evidence: [docs/research/analyst-interviews.md](../docs/research/analyst-interviews.md),
> [sample-rating.md](../docs/research/sample-rating.md), [existing-products.md](../docs/research/existing-products.md),
> [docs/vision.md](../docs/vision.md), `runs/sample/maya_oil_gas/verified.json`.

Morning Brief is built for one job: the 45-minute window a buy-side analyst has, before an 8:30 meeting,
to find the handful of overnight developments that actually matter to *their* book. We designed around two
readers — Maya, an oil & gas commodity analyst following ~10 thinly covered small-cap E&P and
oilfield-services names, and Daniel, a CRE credit analyst watching lender and REIT exposure — because
coverage this thin means the signal sits in filings and price moves, not in analyst notes nobody wrote
([vision.md](../docs/vision.md)).

We did not have to guess at this job. Charles interviewed a real buy-side analyst (healthcare, anonymous)
on Dec 17. Their morning scan runs "30 to 45 minutes. During earnings season, easily an hour and a half" —
matching our signed assumption (D12) almost exactly. They described checking Bloomberg alerts, overnight
share prices, filings and specialist publications, then losing track of exactly the kind of signal we built
for: "A competitor published stronger-than-expected clinical data... it wasn't a company I covered directly,
so it didn't appear in my alerts," and the portfolio manager asked before they'd seen it
([analyst-interviews.md](../docs/research/analyst-interviews.md)).

What already exists doesn't solve this. Bloomberg Terminal (~$32,000/seat/year) and Koyfin (~$79/month) give
fast, complete alerts, but the alerts are generic — nothing ranks a sharp move against what a *specific*
reader's book cares about. Yahoo Finance and Seeking Alpha are free-to-cheap but built for retail investors,
with price targets and ratings baked in rather than facts kept separate from opinion. AlphaSense is powerful
for digging into one name once you know to look, at $10,000+/seat/year, but doesn't push a ranked morning
brief on its own. And simply asking ChatGPT, Claude or Perplexity directly (~$20/month) is the closest
competitor in spirit, but none of them guarantee a number is checked against real data, keep interpretation
visibly separate from fact, or refuse to slip into a trade call
([existing-products.md](../docs/research/existing-products.md)).

Morning Brief's bet: take the same frozen morning of public data and build two different, reader-specific
top-3 lists, where every number is re-checked in code before it reaches the page and anything that fails a
check goes to "Needs review" instead of being guessed. Our analyst rated the hand-made sample brief 4/5 for
structure — "easy to scan... I can quickly decide what deserves more of my time" — and said it could save
"potentially half an hour on a quiet day," while also naming real gaps (ranking by portfolio exposure,
competitor news, consensus changes) that we carry into §7
([sample-rating.md](../docs/research/sample-rating.md)).
