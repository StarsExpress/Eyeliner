"""The grading report a student receives.

A gradebook cell holds a number; a student deserves the sentence behind it. This module turns one
submission's ledger records into two files per student — a Markdown page a person reads and a JSON
record a machine can check — and they are generated from the same records, so the number and its
reason can never disagree.

The shape follows what the coding half already ships: a table of every scored item with its evidence,
then a longer section per item, then the total. Nothing here is invented at export time; if the ledger
does not say it, the report does not either.

    grades/reports/alice/grade_report.md
    grades/reports/alice/grade_report.json
"""

from __future__ import annotations

import json
from pathlib import Path

from eyeliner.gradebook import Student
from eyeliner.rubric import Rubric, fmt
from eyeliner.scoring import Record
from eyeliner.submissions import Submission

REPORT_MARKDOWN = "grade_report.md"
REPORT_JSON = "grade_report.json"


def build_reports(
    records: list[Record],
    rubric: Rubric,
    submissions: list[Submission],
    *,
    skip: set[str] | None = None,
) -> list[dict]:
    """One report per student, in submission order, each naming that student.

    `skip` names submissions with no ledger record: a report for one of them would say every item
    is ungraded and total zero, which is not a grade the ledger ever produced.
    """
    by_submission: dict[str, dict[str, Record]] = {}

    for record in records:
        by_submission.setdefault(record.submission, {})[record.item] = record

    reports = []

    for submission in submissions:
        if skip and submission.id in skip:
            continue

        own = by_submission.get(submission.id, {})

        for student in submission.students:
            reports.append(_report(rubric, submission, student, own))

    return reports


def _report(
    rubric: Rubric,
    submission: Submission,
    student: Student,
    own: dict[str, Record],
) -> dict:
    items = []
    total = 0.0

    for item in rubric.items:
        record = own.get(item.id)
        scored = record is not None and record.status == "scored"

        if scored:
            total += record.points

        band = None

        if record is not None and record.deduction:
            found = next(
                (candidate for candidate in item.deductions if candidate.id == record.deduction),
                None,
            )
            band = {"id": record.deduction, "points": found.points if found else None}

        items.append(
            {
                "id": item.id,
                "title": item.title,
                "group": item.group,
                "points": record.points if scored else 0.0,
                "max_points": item.points,
                "status": record.status if record else "ungraded",
                "deduction": band,
                "evidence": record.evidence if record else "",
                "rationale": record.rationale if record else "",
                "graded_under": record.version if record else "",
            }
        )

    return {
        "assignment": rubric.assignment or rubric.id,
        "rubric": rubric.id,
        "rubric_version": rubric.version,
        "submission": submission.id,
        "student": {"login": student.login, "name": student.name},
        "group": [member.name or member.login for member in submission.students],
        "total": round(total, 3),
        "max_points": rubric.total_points,
        "items": items,
    }


def report_markdown(report: dict) -> str:
    """The page a student reads: what each item was worth, and why it got what it got."""
    group = ", ".join(report["group"])
    lines = [
        f"# Grading report — {report['student']['name'] or report['student']['login']}",
        "",
        f"- **Assignment** {report['assignment']}",
        f"- **Submission** {report['submission']} (group of {len(report['group'])}: {group})",
        f"- **Rubric** {report['rubric']}"
        + (f" v{report['rubric_version']}" if report["rubric_version"] else ""),
        f"- **Total** {fmt(report['total'])} / {fmt(report['max_points'])}",
        "",
        "## Scores",
        "",
        "| item | score | max | deduction | evidence |",
        "| --- | ---: | ---: | --- | --- |",
    ]

    for item in report["items"]:
        score = "—" if item["status"] != "scored" else fmt(item["points"])
        band = item["deduction"]

        if band is not None and band.get("points") is not None:
            deduction = f"`{band['id']}` (−{fmt(band['points'])})"

        else:
            deduction = ""

        lines.append(
            f"| {item['title']} | {score} | {fmt(item['max_points'])} | {deduction} "
            f"| {item['evidence'].strip() or '—'} |"
        )

    lines.extend(["", "## Details", ""])

    for item in report["items"]:
        if item["status"] == "scored":
            heading = f"### {item['title']} — {fmt(item['points'])} / {fmt(item['max_points'])}"

        else:
            heading = f"### {item['title']} — {item['status'].replace('_', ' ')}"

        lines.extend([heading, ""])

        if item["deduction"] is not None and item["deduction"].get("points") is not None:
            lines.extend(
                [f"**Deduction** `{item['deduction']['id']}` "
                 f"(−{fmt(item['deduction']['points'])})", ""]
            )

        if item["evidence"]:
            lines.extend([f"**Evidence** {item['evidence'].strip()}", ""])

        if item["graded_under"] and item["graded_under"] != report["rubric_version"]:
            lines.extend([f"**Graded under** rubric v{item['graded_under']}", ""])

        if item["rationale"]:
            lines.extend([item["rationale"].strip(), ""])

    lines.extend(
        [
            "---",
            "",
            "_Scores come from the rubric item by item. A score with no evidence would be a guess, "
            "and this report has none._",
        ]
    )

    return "\n".join(lines).rstrip() + "\n"


def write_reports(folder: Path, reports: list[dict]) -> list[Path]:
    """Write `<folder>/<login>/grade_report.md` and `.json`, one folder per student."""
    written = []

    for report in reports:
        target = folder / report["student"]["login"]
        target.mkdir(parents=True, exist_ok=True)

        markdown = target / REPORT_MARKDOWN
        markdown.write_text(report_markdown(report), encoding="utf-8")
        written.append(markdown)

        record = target / REPORT_JSON
        record.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        written.append(record)

    return written
