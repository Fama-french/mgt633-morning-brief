# Analyst interviews (#19)

Anonymized notes from real conversations: no names, no employers, nothing confidential. Questions:
[analyst-interview-guide.md](analyst-interview-guide.md). The rating of the sample brief is in
[sample-rating.md](sample-rating.md).

## Interview 1: buy-side healthcare analyst, Dec 17

| | |
|---|---|
| Date | Dec 17, 2026 |
| Interviewer | Charles |
| Who | A buy-side equity analyst covering healthcare (Charles's contact, decision B3). Anonymous: no name or firm recorded |
| Format and length | **TO FILL (Charles):** phone or video, and how many minutes |
| Consent to anonymous quotes | **TO CONFIRM (Charles):** the consent line in the [guide](analyst-interview-guide.md) |
| Brief shown | The hand-made sample brief, `runs/sample/maya_oil_gas/verified.json` (fictional ticker PRRX, oil & gas); no real run existed yet |
| Source | Charles's write-up of the call (Word document, Dec 17). Answers copied here without changes |

### Their morning

**Charles:** Walk me through your morning before your first meeting.
**Analyst:** I usually get in around 6:45. The first thing I do is check what happened overnight in Europe, given how many of the large pharmaceutical companies are dual-listed or have European competitors. Then I look at US pre-market activity, company announcements and anything regulatory. Our morning investment meeting is at 8:30, and I need to be able to explain anything material affecting our positions.

**Charles:** How many minutes is your morning scan on a normal day?
**Analyst:** Probably 30 to 45 minutes. During earnings season, easily an hour and a half. If two companies in my coverage report on the same morning, everything else gets pushed back.

**Charles:** What do you check first?
**Analyst:** Bloomberg alerts, overnight share price movements, company press releases and SEC filings. Then I check industry publications like STAT and Endpoints. I skim broker research afterwards, mainly to see whether consensus expectations have changed.

**Charles:** Have you missed something that hurt?
**Analyst:** A competitor published stronger-than-expected clinical data at a European conference. It wasn't a company I covered directly, so it didn't appear in my alerts. But it had pretty significant implications for the commercial opportunity of a drug we owned. The PM asked me about it before I'd even seen the abstract. That's never a great position to be in.

**Charles:** For thinly covered names, where does the signal come from?
**Analyst:** Company filings, earnings transcripts and specialist healthcare publications. Sometimes the most useful information comes from a competitor's earnings call. They'll mention something about pricing pressure or market share that the company you're covering hasn't acknowledged yet.

**Charles:** What earns a top-3 spot? What's noise?
**Analyst:** Anything that changes my revenue assumptions or the probability of a drug reaching the market. Clinical data, regulatory decisions, patent litigation, reimbursement changes, acquisitions and unexpected guidance revisions. Noise would be routine management appearances, recycled conference presentations and most analyst upgrades or downgrades.

**Charles:** Would you trust a number you didn't check?
**Analyst:** Depends on the number. Yesterday's closing price, sure. A company's reported sales growth, I'd want to know whether that's reported or constant currency. A drug's efficacy figure, I'd want to see the comparator, patient population and time point. Healthcare is particularly dangerous because a number can be technically correct and still give you the wrong impression.

### Autonomy

**Charles:** Would you move anything between the columns?
**Analyst:** I'd be comfortable with the AI collecting information, removing duplicates, ranking events and comparing new disclosures against previous ones automatically. I'd want a person to approve anything that changes an investment thesis, updates a financial model or gets circulated to the wider investment team.

**Charles:** Anything an AI should never do in your job that's missing?
**Analyst:** It should never make a buy or sell recommendation on my behalf, change a price target or access confidential research without explicit permission. I'd also be very uncomfortable with it presenting a causal explanation for a share price movement when there's no confirmed explanation. Sometimes we genuinely don't know why something moved.

**Charles:** Does "Needs review" make you trust it more or less?
**Analyst:** More, provided it tells me exactly what needs reviewing. If two sources report different revenue figures, show me both and explain the discrepancy. If it just says "low confidence" without telling me why, that's another task you've added to my morning.

### What the team can use (summary by Charles's agent; the answers above are the source)

| For | Point | Their words |
|---|---|---|
| Cost model (Karl, #16) | Morning scan on a normal day; longer in earnings season. Our signed assumption is 45 minutes (D12) | "Probably 30 to 45 minutes. During earnings season, easily an hour and a half." |
| Ranking (Leo; §1 Lourdes) | Top 3 = what changes revenue assumptions or the odds a drug reaches market; weight by position size | "A relatively small development in a 6% position could matter more to me than a major announcement elsewhere." (rating) |
| Coverage gap (§7) | Competitors' news, which alerts on covered names miss | "It wasn't a company I covered directly, so it didn't appear in my alerts." |
| Number checks (§5, §7) | A checked value can still mislead without context (comparator, currency, time point) | "A number can be technically correct and still give you the wrong impression." |
| Autonomy (§5) | Matches our lines; adds: a person approves anything that changes a thesis, updates a model or is circulated | "I'd want a person to approve anything that changes an investment thesis, updates a financial model or gets circulated to the wider investment team." |
| No invented causes (T10) | Same as our no-news trap | "Sometimes we genuinely don't know why something moved." |
| Needs review (§5, app) | Trust goes up only if the reason is specific | "More, provided it tells me exactly what needs reviewing." |
