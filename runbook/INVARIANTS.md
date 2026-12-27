# Invariants

> **Load when:** you are about to change something a rule depends on, or you want to know what "done"
> means in this repository.

Two lists: the rules every change follows, then the rules that must stay true and what enforces each.
A rule with no enforcement says "none, by design" and why; a blank cell is a bug.

## Working Rules

- One change, one pull request: branch off `main`, land through a pull request, squash.
- The gates pass before the pull request exists: `contour check`, `blusher check .`, `pytest -q`.
- A behaviour change carries its test and its documentation in the same change.
- The commit and pull-request shapes come from `.contour/policy.toml` and the worked examples in
  `.contour/FORMATS.md`; neither is advisory.
- `docs/` describes the product; `runbook/` describes the repository. Do not mix them.
- A plan lives in `discussions/` before the decision and moves to `next_steps/` after it; it is
  deleted, not archived, once the owner confirms the work is done.

## Rules That Must Stay True

| Rule | What enforces it |
|---|---|
| A score outside the item's allowed set is refused, never rounded. | `rubric.Item.allows`; `tests/test_scoring.py`, `tests/test_rubric.py` |
| A scored record with no evidence is refused when the item asks for evidence. | `scoring.validate`; `tests/test_scoring.py` |
| A submission missing an item blocks `grade check` and `report csv`. | `scoring.validate`, `cli.run_grade_check`; `tests/test_cli.py` |
| A preexisting roster score is never overwritten by the export. | `report.preexisting_rows`, `cli.run_report_csv`; `tests/test_cli.py` |
| `existing_conflict = "keep"` leaves a conflicting submission whole, never split. | `report.kept_rows`, `report.fill_gradebook`; `tests/test_cli.py` |
| A record's `parts` name real checkpoints or bands and add up to its score. | `scoring._check_parts`; `tests/test_scoring.py`, `tests/test_cli.py` |
| A configured report template that omits a required block is refused, not rendered. | `reports.load_template`; `tests/test_reports.py`, `tests/test_cli.py` |
| The ledger is keyed by submission, never by student. | `reports.build_reports`, `report.fill_gradebook`; `tests/test_reports.py` |
| `roster/roster.csv` is never written; the filled table is `grades/grades.csv`. | `cli.run_report_csv`; `tests/test_cli.py` |
| `canvas send` posts nothing without `--execute`. | `canvas.send_reports`; `tests/test_canvas.py` |
| `AGENTS.md` is byte-identical to `src/eyeliner/templates/AGENTS.md`. | `tests/test_cli.py::test_the_shipped_protocol_matches_the_repository` |
| The version agrees in `__init__.py`, both manifests, and every tag string on the README and QUICKSTART install pages. | `tests/test_gate.py` |
| The hooks point at files that exist, and both manifests parse. | `tests/test_gate.py` |
| Every `runbook/*.md` opens with a title and a "Load when:" line. | `tests/test_runbook.py` |
| A plan file in `discussions/` or `next_steps/` opens with a title, a blank line and a one-line summary. | `tests/test_runbook.py` |
| `rubric add-item` writes nothing when the block holds no item or the file no longer validates. | `tests/test_cli.py` |
| The engine never reads a PDF. | none, by design: the engine has no PDF dependency, and the agent reads scans with its own tools. |
