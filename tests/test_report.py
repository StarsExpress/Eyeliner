"""Filling one gradebook column from the ledger."""

from __future__ import annotations

from pathlib import Path

from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
from eyeliner.report import fill_gradebook
from eyeliner.rubric import rubric_from_policy
from eyeliner.scoring import read_ledger
from eyeliner.submissions import build_submissions, read_mapping
from helpers import full_ledger, make_assignment


def world(tmp_path: Path):
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))

    return rubric_from_policy(policy), gradebook, submissions


def test_a_group_shares_one_score(tmp_path: Path) -> None:
    rubric, book, submissions = world(tmp_path)
    ledger = read_ledger(full_ledger(tmp_path))

    column, rows = fill_gradebook(book, "Essay 1 Written", ledger, rubric, submissions)

    assert column.name == "Essay 1 Written (1234568)"
    assert book.student("alice").row == 3
    assert book.rows[3][5] == "28"
    assert book.rows[4][5] == "28"
    assert book.rows[5][5] == "40"
    assert book.rows[6][5] == ""
    assert [row.scored_points for row in rows] == [28, 40]


def test_the_filled_copy_is_a_usable_gradebook(tmp_path: Path) -> None:
    rubric, book, submissions = world(tmp_path)
    ledger = read_ledger(full_ledger(tmp_path))
    fill_gradebook(book, "Essay 1 Written", ledger, rubric, submissions)
    book.write(tmp_path / "grades/grades.csv")

    reread = load_gradebook(tmp_path / "grades/grades.csv")

    assert reread.rows[3][5] == "28"
    assert reread.rows[0][0] == "Student"
