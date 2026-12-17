# Cost per correct answer

Source: scored test runs, `tests/results/*.json` (written by `tests/run_tests.py`).

| Test run | Model | Prompt | Cases | PASS | FAIL | Not scored | Model runs | Cost of the runs | Cost basis | Cost per correct answer |
|---|---|---|---|---|---|---|---|---|---|---|
| – | – | – | – | – | – | – | – | PENDING | – | PENDING |

PENDING: no scored test run yet. Needs `python -m tests.run_tests --label baseline` (#14).

Cost per correct answer = cost of the model runs the test run made (each run counted once) ÷ cases that PASS. Not scored = N/A, NO KEY, PENDING or ERROR. The per-case cost column in the results CSV is not added up: several cases share one run.
