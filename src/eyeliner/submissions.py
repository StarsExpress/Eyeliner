"""Which PDF belongs to which students.

A hand-in here is a PDF named after its Canvas submission id (`1001.pdf`) — the name says
nothing about who wrote it. The students are on the PDF's cover page, and a grader reads them. That
reading is recorded once, in `mapping.csv`:

    submission,login
    1001,alice
    1001,bob

One PDF may carry several students: a group report is graded once and every member gets the score.
The mapping is the only place a PDF meets a person, so it is checked before anything else: a PDF with
no students, a student on two PDFs, a login that is not in the gradebook, and a mapping row with no
PDF are all refused rather than guessed around.

Students in the gradebook who appear on no PDF are reported as not submitted. That is a fact about
the class, not an error: their cell stays blank.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from eyeliner.gradebook import Gradebook, GradebookError, Student
from eyeliner.policy import Policy


class SubmissionsError(Exception):
    """The mapping or the submissions folder is wrong: the caller must stop."""


@dataclass(frozen=True)
class Submission:
    id: str
    path: Path
    students: tuple[Student, ...]


def mapping_path(policy: Policy) -> Path:
    return policy.resolve(policy.section("submissions")["mapping"])


def scan(policy: Policy) -> list[Path]:
    """Every PDF in the submissions folder, in name order."""
    folder = policy.resolve(policy.section("submissions")["dir"])

    if not folder.is_dir():
        raise SubmissionsError(f"the submissions folder does not exist: {folder}")

    return sorted(
        path for path in folder.iterdir() if path.is_file() and path.suffix.lower() == ".pdf"
    )


def read_mapping(path: Path) -> dict[str, list[str]]:
    """{submission id: [login, ...]} from `mapping.csv`; {} when there is no file yet."""
    if not path.is_file():
        return {}

    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            header = [name.strip().lower() for name in (reader.fieldnames or [])]

            if "submission" not in header or "login" not in header:
                raise SubmissionsError(
                    f"{path}: the first row must name the columns 'submission' and 'login'"
                )

            mapping: dict[str, list[str]] = {}

            for number, row in enumerate(reader, start=2):
                lowered = {(key or "").strip().lower(): (value or "").strip() for key, value in row.items()}
                submission, login = lowered["submission"], lowered["login"].lower()

                if not submission and not login:
                    continue

                if not submission or not login:
                    raise SubmissionsError(
                        f"{path} line {number}: a row needs both a submission and a login"
                    )

                mapping.setdefault(submission, []).append(login)

    except OSError as error:
        raise SubmissionsError(f"cannot read the mapping {path}: {error}") from error

    return mapping


def write_mapping(path: Path, mapping: dict[str, list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["submission", "login"])

        for submission in sorted(mapping):
            for login in sorted(set(mapping[submission])):
                writer.writerow([submission, login])


def map_submission(
    policy: Policy, submission_id: str, logins: list[str], gradebook: Gradebook
) -> dict[str, list[str]]:
    """Record the students on one PDF, replacing whatever was there before for that id."""
    path = mapping_path(policy)
    mapping = read_mapping(path)
    cleaned = []
    problems = []

    for login in logins:
        try:
            student = gradebook.student(login)

        except GradebookError as error:
            problems.append(str(error))

            continue

        if student.login.lower() not in {value.lower() for value in cleaned}:
            cleaned.append(student.login)

    if problems:
        raise SubmissionsError("\n".join(problems))

    if not cleaned:
        raise SubmissionsError("a submission needs at least one student")

    mapping[submission_id] = cleaned
    write_mapping(path, mapping)

    return mapping


def build_submissions(
    policy: Policy, gradebook: Gradebook, mapping: dict[str, list[str]]
) -> list[Submission]:
    """Every mapped PDF with its students; unmapped PDFs are left for `problems` to report."""
    submissions = []

    for path in scan(policy):
        logins = mapping.get(path.stem)

        if not logins:
            continue

        students = tuple(gradebook.student(login) for login in logins)
        submissions.append(Submission(id=path.stem, path=path, students=students))

    return submissions


def problems(
    policy: Policy, gradebook: Gradebook, mapping: dict[str, list[str]]
) -> tuple[list[str], list[Student]]:
    """Everything that would make a grade ambiguous, and the students who submitted nothing."""
    found: list[str] = []
    pdfs = scan(policy)
    known_ids = {path.stem for path in pdfs}
    seen: dict[str, str] = {}
    covered: set[str] = set()

    for path in pdfs:
        logins = mapping.get(path.stem)

        if not logins:
            found.append(f"{path.name} is not mapped to any student")

            continue

        for login in logins:
            try:
                student = gradebook.student(login)

            except GradebookError:
                found.append(f"{path.name}: '{login}' is not an SIS Login ID in the gradebook")

                continue

            covered.add(student.login.lower())

            if login in seen and seen[login] != path.stem:
                found.append(
                    f"{student.login} is on two submissions ({seen[login]} and {path.stem})"
                )

            seen.setdefault(login, path.stem)

    for submission in sorted(set(mapping) - known_ids):
        found.append(f"the mapping names {submission}, but there is no {submission}.pdf")

    unsubmitted = [
        student for student in gradebook.students if student.login.lower() not in covered
    ]

    return found, unsubmitted
