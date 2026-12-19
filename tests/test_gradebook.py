"""Reading the Canvas export: columns, names, and the cells a score goes into."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.gradebook import GradebookError, load_gradebook
from helpers import GRADEBOOK, make_assignment


def gradebook(tmp_path: Path):
    make_assignment(tmp_path)

    return load_gradebook(tmp_path / "roster/roster.csv")


def test_the_export_is_read_row_by_row(tmp_path: Path) -> None:
    book = gradebook(tmp_path)

    assert [student.login for student in book.students] == [
        "alice",
        "bob",
        "carol",
        "dave",
    ]
    assert book.students[0].name == "Zhang, Alice"
    assert book.students[0].canvas_id == "101"
    assert book.students[0].section == "Section A"


def test_a_column_is_found_by_name(tmp_path: Path) -> None:
    column = gradebook(tmp_path).column("Essay 1 Written")

    assert column.name == "Essay 1 Written (1234568)"
    assert column.points == "40.00"


def test_a_column_is_found_by_a_unique_fragment(tmp_path: Path) -> None:
    assert gradebook(tmp_path).column("1 Written").index == 5


def test_an_ambiguous_fragment_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GradebookError, match="matches 2 columns"):
        gradebook(tmp_path).column("Written")


def test_a_missing_column_suggests_one(tmp_path: Path) -> None:
    with pytest.raises(GradebookError, match="did you mean"):
        gradebook(tmp_path).column("Essay 1 Writen")


def test_a_computed_column_is_refused(tmp_path: Path) -> None:
    text = GRADEBOOK.replace(
        "Essay 0 Written (1234567),Essay 1 Written (1234568)",
        "Essay 0 Written (1234567),Current Score",
    ).replace("40.00,40.00", "40.00,(read only)")
    make_assignment(tmp_path, gradebook=text)

    with pytest.raises(GradebookError, match="computed column"):
        load_gradebook(tmp_path / "roster/roster.csv").column("Current Score")


def test_a_name_resolves_in_both_orders(tmp_path: Path) -> None:
    book = gradebook(tmp_path)

    assert [student.login for student in book.find("Alice Zhang")] == ["alice"]
    assert [student.login for student in book.find("Zhang, Alice")] == ["alice"]
    assert [student.login for student in book.find("alice")] == ["alice"]


def test_a_repeated_name_returns_every_match(tmp_path: Path) -> None:
    text = GRADEBOOK.replace('"Kim, Carol"', '"Kim, Alice"')
    make_assignment(tmp_path, gradebook=text)
    book = load_gradebook(tmp_path / "roster/roster.csv")

    assert len(book.find("Alice")) == 2


def test_a_score_is_written_into_the_chosen_column(tmp_path: Path) -> None:
    book = gradebook(tmp_path)
    column = book.column("Essay 1 Written")

    book.set_score(column.index, "alice", 28)
    book.write(tmp_path / "filled.csv")

    written = load_gradebook(tmp_path / "filled.csv")

    assert written.rows[3][5] == "28"
    assert written.rows[4][5] == ""


def test_the_header_rows_survive_a_rewrite(tmp_path: Path) -> None:
    book = gradebook(tmp_path)
    book.write(tmp_path / "filled.csv")

    lines = (tmp_path / "filled.csv").read_text().splitlines()

    assert lines[0].startswith("Student,ID,SIS Login ID,Section")
    assert "Manual Posting" in lines[1]
    assert "Points Possible" in lines[2]


def test_a_repeated_login_is_refused(tmp_path: Path) -> None:
    text = GRADEBOOK.replace('"Kim, Carol",103,carol', '"Kim, Carol",103,alice')
    make_assignment(tmp_path, gradebook=text)

    with pytest.raises(GradebookError, match="more than once"):
        load_gradebook(tmp_path / "roster/roster.csv")


def test_a_csv_without_a_login_column_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path, gradebook="Student,ID\nA,1\n")

    with pytest.raises(GradebookError, match="SIS Login ID"):
        load_gradebook(tmp_path / "roster/roster.csv")


def test_an_unknown_login_is_refused(tmp_path: Path) -> None:
    with pytest.raises(GradebookError, match="not an SIS Login ID"):
        gradebook(tmp_path).student("nobody")
