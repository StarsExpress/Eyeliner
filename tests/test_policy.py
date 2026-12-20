"""The policy file: defaults, required keys, and the paths that may not leave the folder."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.policy import PolicyError, PolicyNotFound, load_policy
from helpers import make_assignment, write


def test_loads_a_valid_policy(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)

    assert policy.root == tmp_path
    assert policy.section("assignment")["id"] == "essay-1"
    assert policy.section("grading")["ledger"] == "grades/scores.jsonl"


def test_missing_policy_stops(tmp_path: Path) -> None:
    with pytest.raises(PolicyNotFound):
        load_policy(tmp_path)


def test_unknown_key_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'x'\nkitt_zip = 'a.zip'\n")

    with pytest.raises(PolicyError, match="unknown key"):
        load_policy(tmp_path)


def test_wrong_type_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'x'\ntotal_points = 'thirty'\n")

    with pytest.raises(PolicyError, match="must be an integer"):
        load_policy(tmp_path)


def test_required_key_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[rubric]\npath = '.eyeliner/rubric.toml'\n")

    with pytest.raises(PolicyError, match="required key 'assignment.id'"):
        load_policy(tmp_path)


def test_nearest_file_wins_key_by_key(tmp_path: Path) -> None:
    parent = tmp_path / "semester"
    child = parent / "assignment"
    child.mkdir(parents=True)
    write(parent, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'semester'\ntotal_points = 10\n")
    make_assignment(child)

    policy = load_policy(child)

    assert policy.section("assignment")["id"] == "essay-1"
    assert policy.section("assignment")["total_points"] == 40


def test_a_path_outside_the_assignment_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'x'\n[grading]\nledger = '../scores.jsonl'\n")

    with pytest.raises(PolicyError, match="inside the assignment"):
        load_policy(tmp_path)


def test_a_report_template_outside_the_assignment_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(
        tmp_path,
        ".eyeliner/eyeliner.toml",
        "[assignment]\nid = 'x'\n[report]\ntemplate = '../report.md'\n",
    )

    with pytest.raises(PolicyError, match="inside the assignment"):
        load_policy(tmp_path)


def test_engine_newer_than_installed_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'x'\nengine = '>=99.0'\n")

    with pytest.raises(PolicyError, match="needs eyeliner"):
        load_policy(tmp_path)


def test_engine_requirement_must_be_a_version(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(tmp_path, ".eyeliner/eyeliner.toml", "[assignment]\nid = 'x'\nengine = 'latest'\n")

    with pytest.raises(PolicyError, match="must look like"):
        load_policy(tmp_path)


def test_the_gradebook_section_is_validated(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(
        tmp_path,
        ".eyeliner/eyeliner.toml",
        "[assignment]\nid = 'x'\n[gradebook]\ncolumn = 3\n",
    )

    with pytest.raises(PolicyError, match="must be a string"):
        load_policy(tmp_path)


def test_a_gradebook_outside_the_folder_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(
        tmp_path,
        ".eyeliner/eyeliner.toml",
        "[assignment]\nid = 'x'\n[gradebook]\npath = '../roster/roster.csv'\n",
    )

    with pytest.raises(PolicyError, match="inside the assignment"):
        load_policy(tmp_path)


def test_an_unset_canvas_base_url_is_allowed(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    assert load_policy(tmp_path).section("canvas")["base_url"] == ""


def test_the_canvas_section_is_validated(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(
        tmp_path,
        ".eyeliner/eyeliner.toml",
        "[assignment]\nid = 'x'\n[canvas]\nbase_url = 'http://x'\n",
    )

    with pytest.raises(PolicyError, match="https"):
        load_policy(tmp_path)


def test_a_canvas_message_must_name_its_score(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    write(
        tmp_path,
        ".eyeliner/eyeliner.toml",
        "[assignment]\nid = 'x'\n[canvas]\nmessage = 'Nice work'\n",
    )

    with pytest.raises(PolicyError, match="must contain"):
        load_policy(tmp_path)
