"""The mapping between PDFs and the students on them."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
from eyeliner.submissions import (
    SubmissionsError,
    build_submissions,
    map_submission,
    problems,
    read_mapping,
    scan,
    write_mapping,
)
from helpers import make_assignment, write


def world(tmp_path: Path):
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    mapping = read_mapping(tmp_path / "roster/mapping.csv")

    return policy, gradebook, mapping


def test_the_mapping_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "roster/mapping.csv"
    write_mapping(path, {"b": ["x", "y"], "a": ["z"]})

    assert read_mapping(path) == {"a": ["z"], "b": ["x", "y"]}


def test_a_mapping_without_the_columns_is_refused(tmp_path: Path) -> None:
    path = write(tmp_path, "roster/mapping.csv", "pdf,who\n1,a\n")

    with pytest.raises(SubmissionsError, match="submission"):
        read_mapping(path)


def test_the_pdfs_are_scanned_in_order(tmp_path: Path) -> None:
    policy, _, _ = world(tmp_path)

    assert [path.stem for path in scan(policy)] == ["1001", "1002"]


def test_a_submission_resolves_its_students(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)
    submissions = build_submissions(policy, gradebook, mapping)

    assert [submission.id for submission in submissions] == ["1001", "1002"]
    assert [student.login for student in submissions[0].students] == ["alice", "bob"]
    assert [student.login for student in submissions[1].students] == ["carol"]


def test_an_unmapped_pdf_is_a_problem(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)
    del mapping["1002"]

    found, _ = problems(policy, gradebook, mapping)

    assert any("1002.pdf is not mapped" in line for line in found)


def test_a_mapping_row_without_a_pdf_is_a_problem(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)
    mapping["999"] = ["alice"]

    found, _ = problems(policy, gradebook, mapping)

    assert any("no 999.pdf" in line for line in found)


def test_a_login_outside_the_gradebook_is_a_problem(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)
    mapping["1002"] = ["nobody"]

    found, _ = problems(policy, gradebook, mapping)

    assert any("'nobody' is not an SIS Login ID" in line for line in found)


def test_a_student_on_two_pdfs_is_a_problem(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)
    mapping["1002"] = ["carol", "alice"]

    found, _ = problems(policy, gradebook, mapping)

    assert any("alice is on two submissions" in line for line in found)


def test_a_student_without_a_pdf_is_reported_but_not_an_error(tmp_path: Path) -> None:
    policy, gradebook, mapping = world(tmp_path)

    found, unsubmitted = problems(policy, gradebook, mapping)

    assert found == []
    assert [student.login for student in unsubmitted] == ["dave"]


def test_mapping_a_pdf_replaces_its_previous_students(tmp_path: Path) -> None:
    policy, gradebook, _ = world(tmp_path)

    updated = map_submission(policy, "1002", ["carol", "dave"], gradebook)

    assert updated["1002"] == ["carol", "dave"]
    assert read_mapping(tmp_path / "roster/mapping.csv")["1002"] == ["carol", "dave"]


def test_mapping_an_unknown_login_is_refused(tmp_path: Path) -> None:
    policy, gradebook, _ = world(tmp_path)

    with pytest.raises(SubmissionsError, match="not an SIS Login ID"):
        map_submission(policy, "1002", ["nobody"], gradebook)


def test_mapping_a_pdf_to_nobody_is_refused(tmp_path: Path) -> None:
    policy, gradebook, _ = world(tmp_path)

    with pytest.raises(SubmissionsError, match="at least one student"):
        map_submission(policy, "1002", [], gradebook)
