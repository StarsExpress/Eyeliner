"""`eyeliner canvas send`: attach each student's grading report to their Canvas submission.

Grades travel through the filled CSV (`report csv`). This command does one more thing: it puts the
report that explains the grade where the student will actually look for it — on the submission, as a
comment with whichever report files are present — the Markdown page, the JSON record, or both.

Reports are regenerated from the ledger immediately before sending, so the file a student receives
cannot be a stale copy from an earlier run. `--no-regenerate` is the explicit exception: it attaches
the files already on disk, for a folder that post-processes them between `report docs` and the send.
The caller must choose one; there is no default.

A run is a dry run unless `--execute` is given; a dry run needs no token and touches no network.
Everything fails closed, in this order, before the first byte leaves this computer:

  1. policy, rubric, gradebook, mapping and ledger are readable (exit 2 when they are not);
  2. the ledger has no problem `eyeliner grade check` would report, and every submission is
     finished — no `needs_human`, no missing item (exit 1);
  3. the gradebook column names a Canvas assignment id in its header, e.g. `Essay 1 Written (1234568)`,
     and every student on a submission has a numeric Canvas user id (exit 2);
  4. the state file and the `.env` that holds the token are git-ignored when they sit in a git work
     tree (exit 1).

Exit codes: 0 done (or a clean dry run), 1 refused or some students failed, 2 the policy, roster or
ledger is wrong, 3 could not run (no token, token rejected, `canvasapi` missing, network).
The token is never printed, logged, or asked for. Put `CANVAS_TOKEN=...` in a git-ignored `.env`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from string import Template
from pathlib import Path
from typing import Callable, Protocol

from eyeliner.gradebook import Column, Gradebook, GradebookError
from eyeliner.reports import REPORT_JSON, REPORT_MARKDOWN, build_reports, write_reports
from eyeliner.rubric import Rubric, fmt
from eyeliner.scoring import Record, totals, validate
from eyeliner.submissions import Submission

PREFIX = "[eyeliner canvas]"
TOKEN_VARIABLE = "CANVAS_TOKEN"

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_BAD_INPUT = 2
EXIT_COULD_NOT_RUN = 3

_SLOW = 0.0


class CanvasInputError(Exception):
    """The column, column header or gradebook is wrong: exit 2."""


class CanvasRefused(Exception):
    """A guard refused to send: exit 1. `problems` says why, one line each."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class CanvasUnavailable(Exception):
    """Could not run (no token, token rejected, missing library, network): exit 3."""


class ReportClient(Protocol):
    def post_report(
        self, assignment_id: int, canvas_user_id: int, text: str, files: list[Path]
    ) -> None:
        """Post one comment on the student's submission with the text and every file."""


@dataclass(frozen=True)
class Job:
    login: str
    canvas_user_id: int
    submission: str
    total: float
    text: str
    files: tuple[Path, ...]
    already_sent: bool


def assignment_id_of(column: Column) -> int:
    """The Canvas assignment id the column header carries, e.g. `Essay 1 Written (1234568)`."""
    match = re.search(r"\((\d+)\)\s*$", column.name)

    if not match:
        raise CanvasInputError(
            f"the column '{column.name}' does not end with a Canvas assignment id in parentheses; "
            "Canvas matches an import on that id, so it is required here too"
        )

    return int(match.group(1))


def build_jobs(
    rubric: Rubric,
    gradebook: Gradebook,
    submissions: list[Submission],
    ledger: list[Record],
    reports_dir: Path,
    message: str,
    state: dict[str, dict],
    skip: set[str] | None = None,
    formats: tuple[str, ...] = (REPORT_MARKDOWN, REPORT_JSON),
) -> list[Job]:
    rows = totals(ledger, rubric, submissions)
    skipped = skip or set()
    unfinished = [
        f"{row.submission.id}: {row.items_scored}/{row.items_expected} items scored"
        + (f", {row.needs_human} needs_human" if row.needs_human else "")
        for row in rows
        if not row.resolved and row.submission.id not in skipped
    ]

    if unfinished:
        raise CanvasRefused(
            ["grading is not finished:"] + [f"  {line}" for line in unfinished]
        )

    jobs = []

    for row in rows:
        if row.submission.id in skipped:
            continue

        for student in row.submission.students:
            try:
                canvas_id = int(student.canvas_id)

            except (TypeError, ValueError):
                raise CanvasInputError(
                    f"{student.login}: the gradebook has no numeric Canvas ID for this student"
                ) from None

            target = reports_dir / student.login
            files = tuple(target / name for name in formats if (target / name).is_file())

            if not files:
                raise CanvasRefused(
                    [
                        f"{student.login}: no {REPORT_MARKDOWN} or {REPORT_JSON}; "
                        "run `eyeliner report docs`"
                    ]
                )

            text = (
                message.replace("{total}", fmt(row.scored_points))
                .replace("{max}", fmt(rubric.total_points))
                .replace("{sid}", student.login)
                if message
                else (
                    f"{rubric.assignment or rubric.id}: {fmt(row.scored_points)}"
                    f" / {fmt(rubric.total_points)}.\n\n"
                    "The grading report, with the reason for every item, is attached."
                )
            )
            sent = state.get(student.login, {})
            jobs.append(
                Job(
                    login=student.login,
                    canvas_user_id=canvas_id,
                    submission=row.submission.id,
                    total=row.scored_points,
                    text=text,
                    files=files,
                    already_sent=sent.get("submission") == row.submission.id
                    and sent.get("total") == row.scored_points,
                )
            )

    return jobs


def _token_from_env_file(env_file: Path) -> str:
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()

    except (OSError, UnicodeDecodeError):
        return ""

    for line in lines:
        name, separator, value = line.strip().removeprefix("export ").partition("=")

        if separator and name.strip() == TOKEN_VARIABLE:
            return value.strip().strip("\"'")

    return ""


def load_token(root: Path) -> tuple[str, Path | None]:
    """(token, the `.env` it came from or None). The environment wins; "" means there is none."""
    token = os.environ.get(TOKEN_VARIABLE, "").strip()

    if token:
        return token, None

    for folder in [root.resolve(), *root.resolve().parents]:
        env_file = folder / ".env"

        if env_file.is_file():
            token = _token_from_env_file(env_file)

            if token:
                return token, env_file

    return "", None


def _work_tree_of(path: Path) -> Path | None:
    """The folder above `path` that holds a `.git`, if any."""
    for folder in [*path.resolve().parents, path.resolve()]:
        if (folder / ".git").exists():
            return folder

    return None


def is_unsafe_to_keep(path: Path) -> str:
    """Why `path` may not hold secrets or student data, or "" when it may."""
    tree = _work_tree_of(path)

    if tree is None:
        return ""

    try:
        result = subprocess.run(
            ["git", "-C", str(tree), "check-ignore", "-q", "--no-index", str(path.resolve())],
            capture_output=True,
            timeout=30,
        )

    except (OSError, subprocess.SubprocessError):
        return f"{path} is in a git work tree and git could not say whether it is ignored"

    if result.returncode == 0:
        return ""

    return f"{path} is in a git work tree and is not git-ignored"


def load_state(state_file: Path) -> dict[str, dict]:
    if not state_file.exists():
        return {}

    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))

    except (OSError, ValueError) as error:
        raise CanvasInputError(
            f"cannot read the state file {state_file}: {error}. "
            "Fix or remove it; guessing could send twice."
        ) from error

    if not isinstance(data, dict):
        raise CanvasInputError(f"{state_file}: expected a JSON object")

    students = data.get("students", {})

    if not isinstance(students, dict):
        raise CanvasInputError(f"{state_file}: 'students' must be an object")

    return {str(login): entry for login, entry in students.items() if isinstance(entry, dict)}


def save_state(state_file: Path, state: dict[str, dict]) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    temporary = state_file.with_suffix(state_file.suffix + ".tmp")
    temporary.write_text(
        json.dumps({"students": state}, indent=2, sort_keys=True), encoding="utf-8"
    )
    temporary.replace(state_file)


class CanvasApiClient:
    """The real client, on the `canvasapi` package (optional: `pip install canvasapi`)."""

    def __init__(self, base_url: str, token: str, course_id: int) -> None:
        try:
            import canvasapi
            from canvasapi.upload import Uploader

        except ImportError as error:
            raise CanvasUnavailable(
                "the 'canvasapi' package is not installed; run: pip install canvasapi"
            ) from error

        self._canvasapi = canvasapi
        self._uploader = Uploader

        try:
            self._course = canvasapi.Canvas(base_url, token).get_course(course_id)

        except canvasapi.exceptions.InvalidAccessToken as error:
            raise CanvasUnavailable(_expired_token_message()) from error

        except Exception as error:
            raise CanvasUnavailable(
                f"could not open course {course_id}: {type(error).__name__}"
            ) from error

    def post_report(
        self, assignment_id: int, canvas_user_id: int, text: str, files: list[Path]
    ) -> None:
        try:
            submission = self._course.get_assignment(assignment_id).get_submission(
                canvas_user_id
            )
            upload_url = (
                f"courses/{submission.course_id}/assignments/{submission.assignment_id}"
                f"/submissions/{submission.user_id}/comments/files"
            )
            file_ids = []

            for path in files:
                # `canvasapi` has no public "upload without posting", hence the private requester.
                uploaded, response = self._uploader(
                    submission._requester, upload_url, str(path)
                ).start()

                if not uploaded:
                    raise RuntimeError(f"Canvas refused the upload of {path.name}")

                file_ids.append(response["id"])

            submission.edit(comment={"text_comment": text, "file_ids": file_ids})

        except self._canvasapi.exceptions.InvalidAccessToken as error:
            raise CanvasUnavailable(_expired_token_message()) from error


def _expired_token_message() -> str:
    return (
        "CANVAS_TOKEN was rejected (expired or revoked). Create a new token in "
        "Canvas > Account > Settings > New Access Token and put it in the git-ignored .env."
    )


def send_reports(
    *,
    rubric: Rubric,
    gradebook: Gradebook,
    submissions: list[Submission],
    ledger: list[Record],
    column_name: str,
    reports_dir: Path,
    course_id: int,
    state_file: Path,
    base_url: str,
    message: str,
    delay_seconds: float,
    only: str | None,
    execute: bool,
    skip: set[str] | None = None,
    template: Template | None = None,
    formats: tuple[str, ...] | None = None,
    regenerate: bool,
    client_factory: Callable[[str, str, int], ReportClient] | None = None,
    log: Callable[[str], None] = print,
) -> int:
    if not base_url.strip():
        print(
            f"{PREFIX} canvas.base_url is not set: set [canvas].base_url, e.g. "
            "https://<your-school>.instructure.com",
            file=sys.stderr,
        )

        return EXIT_COULD_NOT_RUN

    if not column_name.strip():
        print(
            f"{PREFIX} no column named: pass --column or set gradebook.column in the policy",
            file=sys.stderr,
        )

        return EXIT_BAD_INPUT

    try:
        column = gradebook.column(column_name)
        assignment_id = assignment_id_of(column)
        state = load_state(state_file)

    except (GradebookError, CanvasInputError) as error:
        print(f"{PREFIX} {error}", file=sys.stderr)

        return EXIT_BAD_INPUT

    left_alone = skip or set()
    chosen = formats or (REPORT_MARKDOWN, REPORT_JSON)
    grading_problems = validate(ledger, rubric, submissions, skip=left_alone)

    if grading_problems:
        print(f"{PREFIX} the ledger has {len(grading_problems)} problem(s):", file=sys.stderr)

        for problem in grading_problems:
            print(f"  {problem}", file=sys.stderr)

        return EXIT_REFUSED

    if regenerate:
        write_reports(
            reports_dir,
            build_reports(ledger, rubric, submissions, skip=left_alone),
            template=template,
            formats=chosen,
        )

    else:
        log(f"{PREFIX} using the reports on disk; not regenerated")

    try:
        jobs = build_jobs(
            rubric,
            gradebook,
            submissions,
            ledger,
            reports_dir,
            message,
            state,
            skip=left_alone,
            formats=chosen,
        )

    except CanvasRefused as error:
        print(f"{PREFIX} {error}", file=sys.stderr)

        return EXIT_REFUSED

    except CanvasInputError as error:
        print(f"{PREFIX} {error}", file=sys.stderr)

        return EXIT_BAD_INPUT

    selected = [job for job in jobs if only is None or job.login == only.lower()]
    skipped_logins = {
        student.login.lower()
        for submission in submissions
        if submission.id in left_alone
        for student in submission.students
    }

    if not selected:
        if only is None:
            log(f"{PREFIX} nothing to send")
            return EXIT_OK

        if only.lower() in skipped_logins:
            log(f"{PREFIX} {only} is already in the roster; nothing to send")
            return EXIT_OK

        print(f"{PREFIX} no student matches --only {only}", file=sys.stderr)

        return EXIT_BAD_INPUT

    if left_alone:
        named = [
            f"{submission.id} ({', '.join(student.login for student in submission.students)})"
            for submission in submissions
            if submission.id in left_alone
        ]
        log(
            f"{PREFIX} left {len(left_alone)} submission(s) alone, already in the roster: "
            + ", ".join(named)
        )

    pending = [job for job in selected if not job.already_sent]
    log(
        f"{PREFIX} {len(selected)} student(s), {len(pending)} report(s) to send, "
        f"assignment {assignment_id}, column '{column.name}'"
    )

    for job in pending:
        log(f"  {job.login}: {fmt(job.total)} ({job.submission})")

    if not execute:
        log(f"{PREFIX} dry run: nothing was sent. Re-run with --execute to send.")

        return EXIT_OK

    if course_id <= 0:
        print(f"{PREFIX} canvas.course_id is unset; pass --course-id", file=sys.stderr)

        return EXIT_BAD_INPUT

    token, env_file = load_token(state_file.parent)

    if not token:
        print(
            f"{PREFIX} no {TOKEN_VARIABLE}: put it in a git-ignored .env or the environment",
            file=sys.stderr,
        )

        return EXIT_COULD_NOT_RUN

    guarded = [state_file, reports_dir]

    if env_file is not None:
        guarded.append(env_file)

    unsafe = [reason for reason in (is_unsafe_to_keep(path) for path in guarded) if reason]

    if unsafe:
        print(f"{PREFIX} refused, these could be committed:", file=sys.stderr)

        for reason in unsafe:
            print(f"  {reason}", file=sys.stderr)

        return EXIT_REFUSED

    factory = client_factory or (
        lambda url, value, room: CanvasApiClient(url, value, room)
    )

    try:
        client = factory(base_url, token, course_id)

    except CanvasUnavailable as error:
        print(f"{PREFIX} {error}", file=sys.stderr)

        return EXIT_COULD_NOT_RUN

    failed = 0

    for number, job in enumerate(pending):
        if number and delay_seconds:
            time.sleep(delay_seconds)

        try:
            client.post_report(
                assignment_id, job.canvas_user_id, job.text, list(job.files)
            )

        except CanvasUnavailable as error:
            print(f"{PREFIX} {job.login}: {error}", file=sys.stderr)

            failed += 1

            continue

        except Exception as error:
            print(f"{PREFIX} {job.login}: failed: {type(error).__name__}: {error}", file=sys.stderr)

            failed += 1

            continue

        state[job.login] = {"submission": job.submission, "total": job.total}
        save_state(state_file, state)
        log(f"{PREFIX} sent {job.login}: {fmt(job.total)}")

    log(
        f"{PREFIX} done: {len(pending) - failed} sent, {failed} failed, "
        f"{len(selected) - len(pending)} already sent"
    )

    return EXIT_OK if failed == 0 else EXIT_REFUSED
