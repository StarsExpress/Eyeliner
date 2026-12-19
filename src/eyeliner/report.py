"""Fill one column of the Canvas gradebook from the ledger.

The number goes here; the reason goes to `reports.py`, which writes one grading report per student.
Both read the same records, so a score and its justification cannot disagree.

Every student on a submission receives that submission's total. A student who is on no submission
keeps an empty cell: the engine does not invent a zero for work it never saw. A submission that is
not resolved (`needs_human` or a missing item) is never written at all — the caller refuses the
export first.
"""

from __future__ import annotations

from eyeliner.gradebook import Column, Gradebook
from eyeliner.rubric import Rubric
from eyeliner.scoring import Record, SubmissionTotal, totals
from eyeliner.submissions import Submission


def fill_gradebook(
    gradebook: Gradebook,
    column_name: str,
    records: list[Record],
    rubric: Rubric,
    submissions: list[Submission],
) -> tuple[Column, list[SubmissionTotal]]:
    """Write each submission's total into every member's cell, and return what was written."""
    column = gradebook.column(column_name)
    rows = totals(records, rubric, submissions)

    for row in rows:
        for student in row.submission.students:
            gradebook.set_score(column.index, student.login, row.scored_points)

    return column, rows
