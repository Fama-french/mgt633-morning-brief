# 4. What it costs

> Owner: Karl. Filled 2026-12-18 (Lourdes, with Claude Code) from the real snapshot runs (#28) and the baseline/
> after test evaluations (#14/#15), via `python -m costs.cost_model`. Every number below is read from
> `costs/tables/` (12 real logged runs total, `costs/logs/runs.jsonl`); none is typed in by hand. One item (model
> choice) stays PENDING — see the note at the end.

**Today.** An analyst spends 45 minutes each morning on the scan Morning Brief replaces, at a loaded cost of
$120 an hour (team decision D12). That is **$90 a morning** and **$1,980 a month** over 22 mornings, on top of a
terminal seat of about **$2,500 a month**: **$4,480 per analyst per month**
([vs today](../costs/tables/vs_today.md)). The analyst's manual workflow actually takes **30 to 45 minutes** a
morning (confirmed by Leo, 2026-12-17); at 30 minutes, labor is **$1,320 a month** and the total **$3,820**.
Morning Brief does not replace the terminal; it targets those minutes.

**One brief.** A brief costs **$0.49** on average with Claude Opus 5.5, our default model (D8), over the 12 real
runs logged so far (7 on prompt v1, 5 on v2): **60,335** input tokens and **9,578** output tokens, mean, on v1;
**58,077** input and **10,074** output on v2 ([tokens](../costs/tables/tokens_per_brief.md),
[cost per brief](../costs/tables/cost_per_brief.md)). Token counts come from the run logs, not estimates, and are
priced at Anthropic's list prices read on 2026-12-14: $4 per million input tokens and $20 per million output
tokens for Opus 5.5 ([pricing.yaml](../costs/pricing.yaml)). Claude Code's own subscription-login estimate runs
noticeably higher than list price ($0.667 mean on v1 vs. $0.489 list) — it bills the login's own context
overhead (an Agent SDK preamble etc., `pipeline/README.md`), not just our prompt. Each correct test answer costs
**$0.16** on both v1 and v2 ([cost per correct answer](../costs/tables/cost_per_correct_answer.md)).

**Break-even.** A minute of analyst time is worth $2. The brief pays for its API cost (**$0.49**) if it saves
just **0.24 minutes** (about 15 seconds) a morning — a very low bar. How many minutes it actually saves is not
measured directly; the closest evidence is the interviewed analyst's own estimate that her scan takes 30-45
minutes (`docs/research/analyst-interviews.md`, #19), against which even a partial time saving clears break-even
easily.

**At scale.** 100 briefs a month cost **$48.77**; 10,000 (about 455 analysts) cost **$4,876.61**
([scale](../costs/tables/scale.md)), at list prices with no batch discount.

**Model choice.** At list price, Sonnet 5.5 costs half as much as Opus 5.5 per token ($2/$10 per million) and
Haiku 5.5 one-fortieth ($0.10/$0.50). We could not measure Sonnet/Haiku pass rates on this snapshot: that
requires the OpenRouter backend and Leo's privately-held `OPENROUTER_API_KEY` (D7), which isn't available in
this environment and we were not authorized to purchase a new key
([model choice](../costs/tables/model_choice.md) — still PENDING). **Leo, this is the one number in this
section that needs you specifically:** `python -m tests.run_tests --label sonnet --backend openrouter --model
claude-sonnet-5-5` and the same for haiku, then re-run `python -m costs.cost_model`.

**Data.** Prices, filings and macro data are free for the class: Alpha Vantage's free tier (25 requests a day),
SEC EDGAR and FRED. A firm running every morning would need Alpha Vantage's cheapest premium plan at $49.99 a
month ([data costs](../costs/tables/data_costs.md)).

**Launch bill.** Class launch, 2 readers × 22 mornings = 44 briefs a month: **$21.46** in API, $0 in data and
$0 for hosting on Streamlit Community Cloud. A firm at 10,000 briefs a month: **$4,876.61** in API plus $49.99 in
data, plus its own server, which we have not priced ([launch bill](../costs/tables/launch_bill.md)).

**What these numbers are, honestly.** `claude_code_list_price_estimate` (the `cost_source` on every logged run)
is Claude Code's own estimate from a Yale subscription login, not an itemized bill — we have no invoice to
check it against. The *list-price* re-pricing from raw tokens (what every number above uses) is the
apples-to-apples figure the report should lean on; the logged estimate is shown in `cost_per_brief.md` only as
a cross-check. Both exclude human review time for `needs_review` items, which the launch plan (report §2) and
the "how much should it do on its own" section still need to price in as ongoing labor, not just API spend.
