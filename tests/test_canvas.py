"""The Canvas sender: dry runs, refusals, and the token it needs."""

from __future__ import annotations

from pathlib import Path

from eyeliner.canvas import send_reports
from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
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
