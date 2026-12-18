# 4. What it costs

> Owner: Karl. Draft 2026-12-14. **PENDING** marks a number that needs real runs; every number links to the
> file it comes from. After the real runs, re-run `python -m costs.cost_model` and fill the PENDING cells from
> `costs/tables/`. Do not type numbers in by hand.

**Today.** An analyst spends 45 minutes each morning on the scan Morning Brief replaces, at a loaded cost of
$120 an hour (team decision D12). That is **$90 a morning** and **$1,980 a month** over 22 mornings, on top of a
terminal seat of about **$2,500 a month**: **$4,480 per analyst per month**
([vs today](../costs/tables/vs_today.md)). The analyst's manual workflow actually takes **30 to 45 minutes** a
morning (confirmed by Leo, 2026-12-17); at 30 minutes, labor is **$1,320 a month** and the total **$3,820**.
Morning Brief does not replace the terminal; it targets those minutes.

**One brief.** A brief costs **PENDING** with Claude Opus 5.5, our default model (D8), using **PENDING** input and
**PENDING** output tokens on average over **PENDING** real runs ([tokens](../costs/tables/tokens_per_brief.md),
[cost per brief](../costs/tables/cost_per_brief.md)). Token counts come from the run logs, not estimates, and are
priced at Anthropic's list prices read on 2026-12-14: $4 per million input tokens and $20 per million output
tokens for Opus 5.5 ([pricing.yaml](../costs/pricing.yaml)). Each correct test answer costs **PENDING**
([cost per correct answer](../costs/tables/cost_per_correct_answer.md)).

**Break-even.** A minute of analyst time is worth $2. The brief pays for its API cost if it saves **PENDING
minutes** a morning. We have not measured how many minutes it actually saves; the analyst interview is the
closest evidence we have.

**At scale.** 100 briefs a month cost **PENDING**; 10,000 (about 455 analysts) cost **PENDING**
([scale](../costs/tables/scale.md)), at list prices with no batch discount.

**Model choice.** At list price, Sonnet 5.5 costs half as much as Opus 5.5 per token ($2/$10 per million) and
Haiku 5.5 one-fortieth ($0.10/$0.50). On the same snapshot, their pass rates are **PENDING**
([model choice](../costs/tables/model_choice.md)). [Conclusion to write once the three runs are scored.]

**Data.** Prices, filings and macro data are free for the class: Alpha Vantage's free tier (25 requests a day),
SEC EDGAR and FRED. A firm running every morning would need Alpha Vantage's cheapest premium plan at $49.99 a
month ([data costs](../costs/tables/data_costs.md)).

**Launch bill.** Class launch, 2 readers × 22 mornings = 44 briefs a month: **PENDING** in API, $0 in data and
$0 for hosting on Streamlit Community Cloud. A firm at 10,000 briefs a month: **PENDING** in API plus $49.99 in
data, plus its own server, which we have not priced ([launch bill](../costs/tables/launch_bill.md)).
