"""Fill one column of the Canvas gradebook from the ledger.

The number goes here; the reason goes to `reports.py`, which writes one grading report per student.
Both read the same records, so a score and its justification cannot disagree.

Every student on a submission receives that submission's total. A student who is on no submission
keeps an empty cell: the engine does not invent a zero for work it never saw. A submission that is
not resolved (`needs_human` or a missing item) is never written at all — the caller refuses the
export first.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from eyeliner.gradebook import Column, Gradebook
from eyeliner.rubric import Rubric
from eyeliner.scoring import Record, SubmissionTotal, totals
from eyeliner.submissions import Submission


@dataclass(frozen=True)
class Existing:
    """A cell that already holds something, and the total this run would write there."""

    submission: str
    login: str
    value: str
    total: float

    @property
    def number(self) -> float | None:
        """The value as a number, or None when it is a marker or prose."""
        try:
            return float(self.value)

        except ValueError:
            return None

    def agrees(self) -> bool:
        found = self.number

        return found is not None and math.isclose(found, self.total)

    def is_conflict(self, mode: str) -> bool:
        """Whether the policy calls this a conflict: a different number, or a marker under "any"."""
        if self.agrees():
            return False

        if mode == "number" and self.number is None:
            return False

        return True


def existing_cells(
    gradebook: Gradebook, column: Column, rows: list[SubmissionTotal], mode: str
) -> list[Existing]:
    """Every mapped cell that already holds a value, as the policy defines a value."""
    if mode == "none":
        return []

    found = []

    for row in rows:
        for student in row.submission.students:
            value = gradebook.value(column.index, student.login)

            if value:
                found.append(Existing(row.submission.id, student.login, value, row.scored_points))

    return found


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
