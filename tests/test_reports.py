"""The per-student grading report, in Markdown and in JSON."""

from __future__ import annotations

import json
from pathlib import Path

from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
from eyeliner.reports import build_reports, report_markdown, write_reports
from eyeliner.rubric import rubric_from_policy
from eyeliner.scoring import Record, read_ledger
from eyeliner.submissions import build_submissions, read_mapping
from helpers import full_ledger, make_assignment, record, write_ledger


def world(tmp_path: Path):
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))

    return rubric_from_policy(policy), submissions


def test_one_report_per_student(tmp_path: Path) -> None:
    rubric, submissions = world(tmp_path)
    reports = build_reports(read_ledger(full_ledger(tmp_path)), rubric, submissions)

    assert [report["student"]["login"] for report in reports] == [
        "alice",
        "bob",
        "carol",
    ]
    assert reports[0]["submission"] == "1001"
    assert reports[2]["total"] == 40


def test_the_report_names_the_group(tmp_path: Path) -> None:
    rubric, submissions = world(tmp_path)
    reports = build_reports(read_ledger(full_ledger(tmp_path)), rubric, submissions)
    text = report_markdown(reports[0])

    assert "# Grading report — Zhang, Alice" in text
    assert "group of 2: Zhang, Alice, Lee, Bob" in text
    assert "**Total** 28 / 40" in text
    assert "| Thesis | 9 | 12 |" in text
    assert "**Evidence** p.1" in text


def test_a_report_names_the_version_a_score_was_graded_under(tmp_path: Path) -> None:
    rubric, submissions = world(tmp_path)
    ledger = [Record("1001", "thesis", 9, evidence="p.1", version="0")]
    reports = build_reports(ledger, rubric, submissions)

    assert reports[0]["items"][0]["graded_under"] == "0"
    assert "Graded under" in report_markdown(reports[0])


def test_a_report_shows_the_band(tmp_path: Path) -> None:
    from helpers import DEDUCTION_RUBRIC, POLICY

    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC,
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))
    ledger = read_ledger(
        write_ledger(
            tmp_path,
            [
                record("1001", "structure", 2, evidence="p.2", deduction="insufficient"),
                record("1002", "structure", 10, evidence="p.2", deduction="correct"),
            ],
        )
    )
    reports = build_reports(ledger, rubric_from_policy(policy), submissions)
    text = report_markdown(reports[0])

    assert "`insufficient` (−8)" in text
    assert "**Deduction** `insufficient` (−8)" in text


def test_the_json_matches_the_markdown(tmp_path: Path) -> None:
    rubric, submissions = world(tmp_path)
    reports = build_reports(read_ledger(full_ledger(tmp_path)), rubric, submissions)
    report = reports[0]

    assert report["max_points"] == 40
    assert [item["points"] for item in report["items"]] == [9, 9, 5, 3, 2]
    assert report["items"][0]["evidence"] == "p.1"


def test_reports_are_written_per_student(tmp_path: Path) -> None:
    rubric, submissions = world(tmp_path)
    reports = build_reports(read_ledger(full_ledger(tmp_path)), rubric, submissions)
    written = write_reports(tmp_path / "grades/reports", reports)

    assert len(written) == 6
    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()
    stored = json.loads((tmp_path / "grades/reports/alice/grade_report.json").read_text())
    assert stored["student"]["login"] == "alice"
    assert stored["total"] == 28
