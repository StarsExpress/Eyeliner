"""Fill one column of the Canvas gradebook from the ledger.

The number goes here; the reason goes to `reports.py`, which writes one grading report per student.
Both read the same records, so a score and its justification cannot disagree.

Every student on a submission receives that submission's total. A student who is on no submission
keeps an empty cell: the engine does not invent a zero for work it never saw. A submission that is
not resolved (`needs_human` or a missing item) is never written at all — the caller refuses the
export first.

The column does not always arrive empty. A cell that already holds a value is read before anything
is written; `existing_conflict` decides whether that stops the export, is replaced, or is kept. A
submission the ledger has never recorded, whose cell already holds a score, is `preexisting`: it is
left as it is, because grading it again would replace a person's judgment with the engine's.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from eyeliner.gradebook import Column, Gradebook
from eyeliner.rubric import Rubric
from eyeliner.scoring import Record, SubmissionTotal, totals
from eyeliner.submissions import Submission


def _as_number(value: str) -> float | None:
    try:
        return float(value)

    except ValueError:
        return None


def counts_as_value(value: str, mode: str) -> bool:
    """Whether the policy calls this cell a score already there."""
    if not value or mode == "none":
        return False

    if mode == "any":
        return True

    return _as_number(value) is not None


def preexisting_rows(
    gradebook: Gradebook, column: Column, rows: list[SubmissionTotal], mode: str
) -> list[SubmissionTotal]:
    """Submissions the ledger has never seen, whose roster cell already holds a value."""
    if mode == "none":
        return []

    found = []

    for row in rows:
        if row.recorded:
            continue

        has_value = any(
            counts_as_value(gradebook.value(column.index, student.login), mode)
            for student in row.submission.students
        )

        if has_value:
            found.append(row)

    return found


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
        return _as_number(self.value)

    def agrees(self) -> bool:
        found = self.number

        return found is not None and math.isclose(found, self.total)

    def is_conflict(self, mode: str) -> bool:
        """Whether the policy calls this a conflict: a different number, or a marker under "any"."""
        if mode == "none" or self.agrees():
            return False

        if mode == "number" and self.number is None:
            return False

        return True


def existing_cells(
    gradebook: Gradebook, column: Column, rows: list[SubmissionTotal], mode: str
) -> list[Existing]:
    """Every mapped cell that is not empty; `is_conflict` decides what the policy does with it."""
    if mode == "none":
        return []

    found = []

    for row in rows:
        for student in row.submission.students:
            value = gradebook.value(column.index, student.login)

            if value:
                found.append(Existing(row.submission.id, student.login, value, row.scored_points))

    return found


def kept_rows(
    gradebook: Gradebook,
    column: Column,
    rows: list[SubmissionTotal],
    mode: str,
    conflict_mode: str,
) -> list[SubmissionTotal]:
    """Submissions with a recorded total whose roster cell `keep` leaves as it is."""
    if conflict_mode != "keep" or mode == "none":
        return []

    found = []

    for row in rows:
        if not row.recorded:
            continue

        for student in row.submission.students:
            value = gradebook.value(column.index, student.login)

            if not value:
                continue

            cell = Existing(row.submission.id, student.login, value, row.scored_points)

            if cell.is_conflict(mode):
                found.append(row)

                break

    return found


def fill_gradebook(
    gradebook: Gradebook,
    column_name: str,
    records: list[Record],
    rubric: Rubric,
    submissions: list[Submission],
    skip: set[str] | None = None,
) -> tuple[Column, list[SubmissionTotal]]:
    """Write each submission's total into every member's cell, and return what was written.

    `skip` names submissions left entirely as they are: a preexisting score, or a conflicting group
    that `keep` refused to split.
    """
    column = gradebook.column(column_name)
    rows = totals(records, rubric, submissions)

    for row in rows:
        if skip and row.submission.id in skip:
            continue

        for student in row.submission.students:
            gradebook.set_score(column.index, student.login, row.scored_points)

    return column, rows
