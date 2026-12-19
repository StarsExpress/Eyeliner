"""Read a Canvas gradebook export, and write one assignment's column back into it.

The export a grader actually downloads has three header rows and then one row per student:

    row 1   Student, ID, SIS Login ID, Section, Essay 0 Written (1234567), ...
    row 2   ,,,,Manual Posting,Manual Posting,...
    row 3       Points Possible,,,,40.00,40.00,...
    row 4+  "Zhang, Alice",101,alice,202608/CS/0000/A/00000,,...

Everything here reads that shape and nothing else. A column is chosen by name or by a fragment that
matches exactly one column; a missing, ambiguous or computed column (its points cell says
`(read only)`) is refused with the candidates listed. Scores are written into a copy by default, so
the export a grader downloaded is never the file that gets mangled.
"""

from __future__ import annotations

import csv
import difflib
from dataclasses import dataclass
from pathlib import Path

from eyeliner.rubric import fmt

STUDENT_HEADERS = ("student",)
ID_HEADERS = ("id",)
LOGIN_HEADERS = ("sis login id", "login")


class GradebookError(Exception):
    """The gradebook is missing, unreadable or shaped differently than a Canvas export."""


@dataclass(frozen=True)
class Student:
    row: int
    name: str
    canvas_id: str
    login: str
    section: str = ""


@dataclass(frozen=True)
class Column:
    index: int
    name: str
    points: str


@dataclass(frozen=True)
class Gradebook:
    path: Path
    rows: list[list[str]]
    header: list[str]
    students: tuple[Student, ...]
    student_column: int
    login_column: int

    def column(self, query: str) -> Column:
        """The one column `query` names; ambiguity is an error, never a guess."""
        wanted = query.strip().lower()

        if not wanted:
            raise GradebookError("no column named: pass --column with the assignment's column")

        normalized = [name.strip().lower() for name in self.header]
        exact = [index for index, name in enumerate(normalized) if name == wanted]

        if len(exact) > 1:
            raise GradebookError(
                f"'{query}' matches {len(exact)} columns; pass the full name"
            )

        if len(exact) == 1:
            return self._checked(exact[0], query)

        partial = [index for index, name in enumerate(normalized) if wanted in name]

        if len(partial) == 1:
            return self._checked(partial[0], query)

        if len(partial) > 1:
            listed = ", ".join(f"'{self.header[index].strip()}'" for index in partial)
            raise GradebookError(
                f"'{query}' matches {len(partial)} columns ({listed}); pass more of the name"
            )

        names = [name.strip() for name in self.header]
        lowered = [name.lower() for name in names]
        close = [names[lowered.index(match)] for match in difflib.get_close_matches(wanted, lowered, n=3)]

        hint = f" did you mean {' or '.join(repr(name) for name in close)}?" if close else ""

        raise GradebookError(f"no column matches '{query}'.{hint}")

    def _checked(self, index: int, query: str) -> Column:
        points = self.points_at(index)

        if points.lower() in ("(read only)", "read only"):
            raise GradebookError(
                f"'{self.header[index].strip()}' is a computed column, not an assignment; "
                "pick the assignment's own column"
            )

        return Column(index=index, name=self.header[index].strip(), points=points)

    def points_at(self, index: int) -> str:
        for row in self.rows[1:4]:
            if row and row[0].strip().lower().startswith("points possible"):
                return row[index].strip() if index < len(row) else ""

        return ""

    def columns(self) -> list[Column]:
        return [Column(index, name.strip(), self.points_at(index)) for index, name in enumerate(self.header)]

    def student(self, login: str) -> Student:
        wanted = login.strip().lower()

        for student in self.students:
            if student.login.lower() == wanted:
                return student

        raise GradebookError(
            f"'{login}' is not an SIS Login ID in {self.path.name}"
        )

    def find(self, name: str) -> list[Student]:
        """Students whose name matches `name`, allowing 'Last, First', 'First Last' and a fragment."""
        wanted = _variants(name)
        exact = [student for student in self.students if wanted & _variants(student.name)]

        if exact:
            return exact

        for student in self.students:
            variants = _variants(student.name)

            if any(query in variant for query in wanted for variant in variants):
                exact.append(student)

        return exact

    def value(self, column: int, login: str) -> str:
        """The cell this login holds in one column, or an empty string when the row is short."""
        student = self.student(login)
        row = self.rows[student.row]

        return row[column].strip() if column < len(row) else ""

    def set_score(self, column: int, login: str, score: float) -> None:
        student = self.student(login)
        row = self.rows[student.row]

        while len(row) <= column:
            row.append("")

        row[column] = fmt(score)

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("w", encoding="utf-8", newline="") as handle:
            csv.writer(handle, lineterminator="\n").writerows(self.rows)


def _variants(name: str) -> set[str]:
    """Every spelling of a name that means the same person: case, punctuation, Last/First order."""
    cleaned = "".join(character.lower() if character.isalnum() or character.isspace() else " " for character in name)
    words = cleaned.split()
    variants = {" ".join(words)}

    if "," in name:
        last, _, first = name.partition(",")
        swapped = " ".join([*first.split(), *last.split()]).lower()

        if swapped.strip():
            variants.add(swapped)

    if len(words) > 1:
        variants.add(" ".join(reversed(words)))

    return {variant for variant in variants if variant}


def load_gradebook(path: Path) -> Gradebook:
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = [list(row) for row in csv.reader(handle)]

    except FileNotFoundError as error:
        raise GradebookError(
            f"no roster at {path}: copy the Canvas export there and try again"
        ) from error

    except OSError as error:
        raise GradebookError(f"cannot read the gradebook {path}: {error}") from error

    if not rows:
        raise GradebookError(f"{path}: the gradebook is empty")

    header = rows[0]
    normalized = [name.strip().lower() for name in header]
    student_column = _first(normalized, STUDENT_HEADERS)
    login_column = _first(normalized, LOGIN_HEADERS)

    if student_column is None or login_column is None:
        raise GradebookError(
            f"{path}: expected 'Student' and 'SIS Login ID' columns; found {header[:6]}"
        )

    id_column = _first(normalized, ID_HEADERS)
    section_column = _first(normalized, ("section",))
    points_row = next(
        (
            index
            for index, row in enumerate(rows[1:5], start=1)
            if row and row[0].strip().lower().startswith("points possible")
        ),
        None,
    )

    start = (points_row + 1) if points_row is not None else 1
    students = []
    seen: set[str] = set()
    repeated: list[str] = []

    for index in range(start, len(rows)):
        row = rows[index]
        login = _cell(row, login_column)

        if not login:
            continue

        if login.lower() in seen:
            repeated.append(login)

        seen.add(login.lower())
        students.append(
            Student(
                row=index,
                name=_cell(row, student_column),
                canvas_id=_cell(row, id_column) if id_column is not None else "",
                login=login,
                section=_cell(row, section_column) if section_column is not None else "",
            )
        )

    if repeated:
        raise GradebookError(
            f"{path}: the login appears more than once: {', '.join(sorted(set(repeated)))}"
        )

    if not students:
        raise GradebookError(f"{path}: no student rows with a login")

    return Gradebook(
        path=path,
        rows=rows,
        header=header,
        students=tuple(students),
        student_column=student_column,
        login_column=login_column,
    )


def _first(names: list[str], candidates: tuple[str, ...]) -> int | None:
    for candidate in candidates:
        for index, name in enumerate(names):
            if name == candidate:
                return index

    return None


def _cell(row: list[str], index: int | None) -> str:
    if index is None or index >= len(row):
        return ""

    return row[index].strip()
