"""The Canvas sender: dry runs, refusals, and the token it needs."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.canvas import CanvasRefused, build_jobs, send_reports
from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
from eyeliner.reports import REPORT_JSON, REPORT_MARKDOWN
from eyeliner.rubric import rubric_from_policy
from eyeliner.scoring import read_ledger
from eyeliner.submissions import build_submissions, read_mapping
from helpers import full_ledger, make_assignment, record, write_ledger


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[int, int, str, list[str]]] = []

    def post_report(self, assignment_id, canvas_user_id, text, files):
        self.calls.append(
            (assignment_id, canvas_user_id, text, sorted(path.name for path in files))
        )


def world(tmp_path: Path):
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))

    return policy, gradebook, submissions


def send(
    tmp_path: Path,
    *,
    execute: bool,
    only: str | None = None,
    column="Essay 1 Written",
    client=None,
    course_id=999,
    base_url="https://example.invalid",
    formats=None,
    regenerate=True,
):
    policy, gradebook, submissions = world(tmp_path)
    ledger = read_ledger(tmp_path / "grades/scores.jsonl")

    return send_reports(
        rubric=rubric_from_policy(policy),
        gradebook=gradebook,
        submissions=submissions,
        ledger=ledger,
        column_name=column,
        reports_dir=tmp_path / "grades/reports",
        course_id=course_id,
        state_file=tmp_path / "grades/state.json",
        base_url=base_url,
        message="",
        delay_seconds=0,
        only=only,
        execute=execute,
        formats=formats,
        regenerate=regenerate,
        client_factory=(lambda *a: client) if client is not None else None,
        log=lambda message: None,
    )


def test_a_dry_run_sends_nothing(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False) == 0
    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()
    assert not (tmp_path / "grades/state.json").exists()


def test_execute_posts_one_report_per_student(tmp_path: Path, monkeypatch) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.setenv("CANVAS_TOKEN", "test-token")
    client = FakeClient()

    assert send(tmp_path, execute=True, client=client) == 0
    assert [call[1] for call in client.calls] == [101, 102, 103]
    assert {call[0] for call in client.calls} == {1234568}
    assert client.calls[0][3] == ["grade_report.json", "grade_report.md"]
    assert "28 / 40" in client.calls[0][2]
    assert (tmp_path / "grades/state.json").is_file()


def test_a_rerun_skips_what_was_sent(tmp_path: Path, monkeypatch) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.setenv("CANVAS_TOKEN", "test-token")
    client = FakeClient()

    assert send(tmp_path, execute=True, client=client) == 0
    client.calls.clear()
    assert send(tmp_path, execute=True, client=client) == 0
    assert client.calls == []


def test_no_base_url_means_could_not_run(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False, base_url="") == 3
    assert "canvas.base_url is not set" in capsys.readouterr().err


def test_no_token_means_could_not_run(tmp_path: Path, monkeypatch, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.delenv("CANVAS_TOKEN", raising=False)

    assert send(tmp_path, execute=True) == 3
    assert "CANVAS_TOKEN" in capsys.readouterr().err


def test_an_unfinished_ledger_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    write_ledger(tmp_path, [record("1001", "thesis", 20)])

    assert send(tmp_path, execute=False) == 1
    assert "problem(s)" in capsys.readouterr().err


def test_a_column_without_an_assignment_id_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False, column="Section") == 2
    assert "assignment id" in capsys.readouterr().err


def test_only_an_unknown_login_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False, only="nobody") == 2
    assert "no student matches" in capsys.readouterr().err


def test_only_one_student_is_sent(tmp_path: Path, monkeypatch) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.setenv("CANVAS_TOKEN", "test-token")
    client = FakeClient()

    assert send(tmp_path, execute=True, only="alice", client=client) == 0
    assert [call[1] for call in client.calls] == [101]


def test_an_empty_column_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False, column="") == 2
    assert "no column named" in capsys.readouterr().err


def test_an_ambiguous_column_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert send(tmp_path, execute=False, column="Written") == 2
    assert "matches 2 columns" in capsys.readouterr().err


def jobs_with(tmp_path: Path, files: tuple[str, ...], selected=None):
    policy, gradebook, submissions = world(tmp_path)
    full_ledger(tmp_path)
    reports = tmp_path / "grades/reports"

    for login in ("alice", "bob", "carol"):
        target = reports / login
        target.mkdir(parents=True, exist_ok=True)

        for name in files:
            (target / name).write_text("report" if name.endswith(".md") else "{}")

    return build_jobs(
        rubric_from_policy(policy),
        gradebook,
        submissions,
        read_ledger(tmp_path / "grades/scores.jsonl"),
        reports,
        "",
        {},
        formats=selected or (REPORT_MARKDOWN, REPORT_JSON),
    )


def test_a_job_attaches_markdown_when_json_is_absent(tmp_path: Path) -> None:
    jobs = jobs_with(tmp_path, ("grade_report.md",))

    assert [sorted(path.name for path in job.files) for job in jobs] == [
        ["grade_report.md"],
        ["grade_report.md"],
        ["grade_report.md"],
    ]


def test_a_job_attaches_json_when_markdown_is_absent(tmp_path: Path) -> None:
    jobs = jobs_with(tmp_path, ("grade_report.json",))

    assert [sorted(path.name for path in job.files) for job in jobs] == [
        ["grade_report.json"],
        ["grade_report.json"],
        ["grade_report.json"],
    ]


def test_a_job_attaches_both_when_both_are_present(tmp_path: Path) -> None:
    jobs = jobs_with(tmp_path, ("grade_report.md", "grade_report.json"))

    assert [sorted(path.name for path in job.files) for job in jobs] == [
        ["grade_report.json", "grade_report.md"],
        ["grade_report.json", "grade_report.md"],
        ["grade_report.json", "grade_report.md"],
    ]


def test_a_job_with_no_report_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(CanvasRefused, match="no grade_report"):
        jobs_with(tmp_path, ())


def test_a_format_choice_attaches_only_that_file(tmp_path: Path) -> None:
    jobs = jobs_with(
        tmp_path,
        ("grade_report.md", "grade_report.json"),
        selected=(REPORT_MARKDOWN,),
    )

    assert [sorted(path.name for path in job.files) for job in jobs] == [
        ["grade_report.md"],
        ["grade_report.md"],
        ["grade_report.md"],
    ]


def test_a_markdown_only_send_writes_and_attaches_one_file(tmp_path: Path, monkeypatch) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.setenv("CANVAS_TOKEN", "test-token")
    client = FakeClient()

    assert send(tmp_path, execute=True, client=client, formats=(REPORT_MARKDOWN,)) == 0

    assert client.calls[0][3] == ["grade_report.md"]
    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()
    assert not (tmp_path / "grades/reports/alice/grade_report.json").exists()


def test_a_json_only_send_writes_and_attaches_one_file(tmp_path: Path, monkeypatch) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    monkeypatch.setenv("CANVAS_TOKEN", "test-token")
    client = FakeClient()

    assert send(tmp_path, execute=True, client=client, formats=(REPORT_JSON,)) == 0

    assert client.calls[0][3] == ["grade_report.json"]
    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert (tmp_path / "grades/reports/alice/grade_report.json").is_file()


def write_report_files(tmp_path: Path, text: str) -> Path:
    reports = tmp_path / "grades/reports"

    for login in ("alice", "bob", "carol"):
        target = reports / login
        target.mkdir(parents=True, exist_ok=True)
        (target / "grade_report.md").write_text(text, encoding="utf-8")
        (target / "grade_report.json").write_text("{}", encoding="utf-8")

    return reports


def test_no_regenerate_keeps_the_files_on_disk(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    reports = write_report_files(tmp_path, "post-processed")

    assert send(tmp_path, execute=False, regenerate=False) == 0

    assert (reports / "alice/grade_report.md").read_text() == "post-processed"


def test_the_default_send_still_regenerates(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    reports = write_report_files(tmp_path, "post-processed")

    assert send(tmp_path, execute=False) == 0

    text = (reports / "alice/grade_report.md").read_text()

    assert "post-processed" not in text
    assert "# Grading report" in text
