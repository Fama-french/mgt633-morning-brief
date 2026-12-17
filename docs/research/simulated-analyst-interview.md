# Simulated analyst interview (AI role-play): demo material only

> **SIMULATED. No analyst was interviewed.** Claude (Claude Code) wrote this on Dec 17 at Charles's request as demo
> material for the first version of the product. It follows the [interview guide](analyst-interview-guide.md) and
> plays a made-up persona.
> - **Not user research:** don't cite it in the report (§1, §5) as what an analyst said.
> - **Don't use its numbers** (for example the morning-scan minutes) in the cost model or anywhere else.
> - **It doesn't complete #19.** A real conversation goes in `analyst-interviews.md` and `sample-rating.md`.
>
> If the report mentions it at all, say what it is (§8, "how we used AI": we rehearsed the interview guide with an AI
> role-play).

**Persona (made up):** buy-side analyst, healthcare (small and mid-cap biotech and medtech), long-only fund, about 6 years.
**Brief shown:** the hand-made sample brief in `runs/sample/maya_oil_gas/` (fictional ticker PRRX, oil & gas), because
no real run existed yet.

## Part 1: their morning

**Charles:** Walk me through your morning before your first meeting.
**Analyst:** At my desk around 6:30. Biotechs release trial data before the market opens, usually around 7:00, so
that's the danger zone. The PM meeting is at 8:15; by then I need to know whether anything in my roughly 40 names moved
after hours or put out a release.

**Charles:** How many minutes is your morning scan on a normal day?
**Analyst:** 45 minutes to an hour. On a day a big trial reads out, the whole morning. *(Simulated: not a measurement.)*

**Charles:** What do you check first?
**Analyst:** After-hours moves in my names, then press releases and 8-Ks, then the FDA calendar and conference
abstracts. Broker notes come last: they're late and they're selling something.

**Charles:** Have you missed something that hurt?
**Analyst:** A small-cap filed an 8-K at 9 pm saying the FDA wanted another trial. It was buried under "other events",
and the press release spun it as "alignment with the agency". Another time a company quietly changed its trial's main
goal in the public trial registry, and nobody noticed for weeks.

**Charles:** For thinly covered names, where does the signal come from?
**Analyst:** Filings and the trial registry. A price drop with no news is the scariest thing: usually someone knows
something. I'd rather a tool says "no news found" than guesses.

**Charles:** What earns a top-3 spot? What's noise?
**Analyst:** Trial results, FDA decisions, share sales that dilute holders, guidance cuts, anything about a stock we
own. Noise: conference talks with no new data, and brokers' price-target changes.

**Charles:** Would you trust a number you didn't check?
**Analyst:** Not anything I'd repeat to the PM. Releases say "met primary endpoint" and bury the p-value or the endpoint
they missed. I'd trust a number if one click takes me to the exact line it came from.

## Part 2: rating the sample brief

| Question | Answer (simulated) |
|---|---|
| Useful? (1–5) | "The format is a 4. I can't judge the content; energy isn't my sector." |
| Right top 3? | "Can't say for oil and gas. I like the 'stock vs. sector fund' framing; for me it'd be vs. the biotech index fund." |
| Anything wrong or misleading? | "The rumor is fine, it's labeled unnamed sources. But the headline says 'a company-specific move': that's an interpretation sitting in the headline." |
| Facts vs interpretation clear? | "Yes, the blue box helps. I want the source tag to open the actual filing." |
| What would you act on? | "Nothing, which is correct. I'd watch for the 8-K, same as 'check next'." |
| Useful "check next"? | "'Compare with Q3 guidance in the 10-Q' is concrete. 'Check peer moves' is generic." |
| How much of your scan could it replace? | "Maybe the first part: what moved, and is there a filing. Not reading the filing." |
| What's missing? | "A calendar of scheduled events, after-hours moves, flags for share sales." |
| Would you use it or pay? | "If it covered my names. We already pay for Bloomberg, so it'd need to be cheap, and compliance would ask where the data goes." |

## Part 3: autonomy

**Charles:** Would you move anything between the columns?
**Analyst:** Ranking on its own is fine. I'd add under "a person approves": anything that goes to the PM or outside the team.

**Charles:** Anything an AI should never do in your job that's missing?
**Analyst:** Never touch anything that might be inside information, like expert-network call notes. Never draft an
order. And never call a trial result "positive" without the endpoint numbers next to it.

**Charles:** Does "Needs review" make you trust it more or less?
**Analyst:** More, if it's short. If ten items get stopped every morning, I'd stop opening it.

## Ideas to test with a real analyst (hypotheses, not findings)
- Interpretation creeping into headlines ("a company-specific move").
- How many stopped items a reader tolerates before ignoring "Needs review".
- Whether a calendar of scheduled events (FDA dates, trial readouts, earnings) belongs in the brief.
- With a reader from another sector, the rating of the top 3 (Part 2) says little; Parts 1 and 3 still work.
