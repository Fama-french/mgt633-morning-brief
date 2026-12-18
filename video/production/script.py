"""Narration script for the Morning Brief demo video, one entry per scene.
Every number/claim here is sourced in video/production/SOURCES.md."""

SCENES = [
    {
        "id": "01_problem",
        "label": "The problem",
        "text": (
            "Maya and Daniel are buy-side analysts. A real analyst we interviewed this week scans the "
            "market thirty to forty-five minutes a day before her eight-thirty meeting, ninety minutes "
            "in earnings season. Bloomberg costs about thirty-two thousand dollars a year and still "
            "floods her with generic alerts. Asking Chat-G-P-T directly is cheap, but nothing checks its "
            "numbers, and nothing stops it from giving her a trade call. Morning Brief is built to close "
            "that gap."
        ),
    },
    {
        "id": "02_how_it_works",
        "label": "How it works",
        "text": (
            "Every morning, Morning Brief runs six steps on a frozen snapshot: load prices and filings as "
            "of six A.M., detect sharp price declines against the sector benchmark, select only what this "
            "reader cares about, let Claude write a ranked, sourced brief, check every number and source "
            "in code, and show the result in the app. The A-I only writes one step; code decides what it "
            "sees before, and what the reader sees after."
        ),
    },
    {
        "id": "03_signature_moment",
        "label": "The signature moment",
        "text": (
            "Here's the real brief for December tenth. For Maya, the oil and gas analyst, the top story "
            "is a divergence: Brent crude jumped from ninety-five nineteen to one-oh-one thirty-six, but "
            "U.S. crude barely moved, and the brief says plainly it doesn't know why, instead of "
            "guessing. Every fact traces to a source link, kept visibly separate from the interpretation. "
            "Now watch what happens when we change just one thing: the reader. Same morning, same data. "
            "Switch to Daniel, the commercial real estate analyst. His top story is completely different: "
            "the ten-year Treasury yield holding above five percent while credit spreads widen. Two "
            "different, personalized briefs."
        ),
    },
    {
        "id": "04_trust_and_safety",
        "label": "Trust and safety",
        "text": (
            "Language models can miscopy a number, and a wrong price looks just as confident as a right "
            "one. So we never trust a number just because the model wrote it. In Maya's real brief, we "
            "deliberately swapped two digits: ninety-five nineteen became ninety-five ninety-one, in both "
            "the figure and the sentence. Our number checker looks every figure up against the frozen "
            "snapshot, sees it doesn't match, and pulls the item into a needs-review queue, with the exact "
            "reason shown. This rule lives in code, not just the prompt, so it holds even if the model "
            "ignores its instructions."
        ),
    },
    {
        "id": "05_real_failure",
        "label": "A real failure, measured",
        "text": (
            "Not everything worked the first time. We planted a trap: a company whose stock fell six and "
            "a half percent only because it paid a special dividend, not because of bad news. In our "
            "first prompt, the brief didn't mention this company at all. It just dropped the story. We "
            "rewrote the instructions to always check for an ex-dividend explanation. In the next "
            "version, the brief correctly reported the one dollar twenty-five dividend and the exact "
            "math. A real, measured improvement, caught by running the same twenty-two test cases before "
            "and after, not by eyeballing the output."
        ),
    },
    {
        "id": "06_economics",
        "label": "Economics",
        "text": (
            "We measured real cost, not an estimate. Each brief costs about forty-nine cents in model "
            "tokens with Claude Opus. Across our full test suite, that's about sixteen cents per correct "
            "answer. At scale, a hundred briefs a month cost about forty-nine dollars. Ten thousand "
            "briefs, roughly four hundred fifty analysts, cost about forty-nine hundred dollars. Compare "
            "that to today: one analyst's morning scan alone runs over a thousand dollars a month in "
            "salary time, before the terminal subscription."
        ),
    },
    {
        "id": "07_limits_and_conclusion",
        "label": "Limits and conclusion",
        "text": (
            "The analyst we interviewed rated our sample brief four out of five for structure, and told "
            "us exactly what's missing: ranking by portfolio exposure, competitor news, changes versus "
            "consensus. Real feedback for next steps. This project also touches our class debate on "
            "whether A-I makes people worse at thinking for themselves. Because Morning Brief never gives "
            "a trade call, and always shows its work, we land on the side that it should make analysts "
            "better at their own judgment, not replace it."
        ),
    },
]
