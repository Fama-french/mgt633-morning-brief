"""Test runner. Owner: Anna.

    python -m tests.run_tests --label baseline [--model claude-opus-5-5] [--prompt-version v1]

For each case in tests/cases/cases.yaml: run (or reuse) the pipeline on the case's snapshot + profile,
score the verified brief against tests/answer_key/, and write tests/results/<timestamp>_<label>.csv and .md
with columns: case_id | what is tested | expected | got | pass/fail | designed_to_fail | tokens | cost.
Scoring is automatic: no copy-pasting outputs by hand.
"""
raise SystemExit("TODO (Anna)")
