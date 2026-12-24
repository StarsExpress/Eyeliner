"""The grading report a student receives.

A gradebook cell holds a number; a student deserves the sentence behind it. This module turns one
submission's ledger records into two files per student — a Markdown page a person reads and a JSON
record a machine can check — and they are generated from the same records, so the number and its
reason can never disagree.

The Markdown page is the built-in shape unless `[report] template` names a file. A template is
rendered with `string.Template`: the engine supplies the two blocks that carry the scores and their
evidence, and the template decides everything around them. The JSON record never changes.

    grades/reports/alice/grade_report.md
    grades/reports/alice/grade_report.json
"""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from eyeliner.gradebook import Student
from eyeliner.rubric import Rubric, fmt
from eyeliner.scoring import Record
from eyeliner.submissions import Submission

REPORT_MARKDOWN = "grade_report.md"
REPORT_JSON = "grade_report.json"

TEMPLATE_FIELDS = (
    "assignment",
    "rubric",
    "rubric_version",
    "rubric_label",
    "submission",
    "student_login",
    "student_name",
    "group",
    "group_size",
    "group_label",
    "total",
    "max_points",
    "items_table",
    "items_details",
)
REQUIRED_TEMPLATE_FIELDS = (
    "student_name",
    "total",
    "max_points",
    "items_table",
    "items_details",
)

DEFAULT_TEMPLATE = """# Grading report — $student_name

- **Assignment** $assignment
- **Submission** $submission ($group_label)
- **Rubric** $rubric_label
- **Total** $total / $max_points

## Scores

$items_table

## Details

$items_details

---

_Scores come from the rubric item by item. A score with no evidence would be a guess, and this report has none._
"""


class ReportTemplateError(Exception):
    """A report template is missing, unreadable or incomplete: the caller must stop."""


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

        part_points = []

        for part in record.parts if record else ():
            if item.mode == "checkpoints":
                found = next(
                    (checkpoint for checkpoint in item.checkpoints if checkpoint.id == part),
                    None,
                )
                kind = "checkpoint"

            else:
                found = next((candidate for candidate in item.deductions if candidate.id == part), None)
                kind = "band"

            if found is not None:
                part_points.append({"id": part, "points": found.points, "kind": kind})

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
                "parts": list(record.parts) if record else [],
                "part_points": part_points,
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


def _template_names(text: str, path: Path) -> set[str]:
    """Every placeholder the template uses; an invalid `$` is refused here, not at render time."""
    names: set[str] = set()

    for match in Template.pattern.finditer(text):
        if match.group("escaped"):
            continue

        if match.group("invalid") is not None:
            raise ReportTemplateError(
                f"{path}: invalid placeholder; write $$ for a literal dollar sign"
            )

        name = match.group("named") or match.group("braced")

        if name:
            names.add(name)

    return names


def load_template(path: Path) -> Template:
    """Read and validate one report template, or stop with what is wrong."""
    try:
        text = path.read_text(encoding="utf-8")

    except FileNotFoundError as error:
        raise ReportTemplateError(
            f"no report template at {path}: write the file or clear [report] template"
        ) from error

    except (OSError, UnicodeDecodeError) as error:
        raise ReportTemplateError(f"cannot read the report template {path}: {error}") from error

    names = _template_names(text, path)
    unknown = sorted(names - set(TEMPLATE_FIELDS))

    if unknown:
        known = ", ".join(f"${name}" for name in TEMPLATE_FIELDS)
        raise ReportTemplateError(
            f"{path}: unknown placeholder(s) {', '.join(f'${name}' for name in unknown)} "
            f"(known: {known})"
        )

    missing = [name for name in REQUIRED_TEMPLATE_FIELDS if name not in names]

    if missing:
        raise ReportTemplateError(
            f"{path}: missing required placeholder(s) "
            f"{', '.join(f'${name}' for name in missing)}"
        )

    template = Template(text)

    try:
        template.substitute({name: "" for name in TEMPLATE_FIELDS})

    except (KeyError, ValueError) as error:
        raise ReportTemplateError(f"{path}: invalid template: {error}") from error

    return template


def _table_cell(text: str) -> str:
    """One Markdown table cell: a newline would end the row, and a pipe would add a column."""
    return " ".join(text.split()).replace("|", "\\|")


def _report_fields(report: dict) -> dict[str, str]:
    """The strings a template can place; the two blocks own the table and the item sections."""
    group = ", ".join(report["group"])
    size = len(report["group"])
    version = report["rubric_version"]
    table = [
        "| item | score | max | deduction | evidence |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    details = []

    for item in report["items"]:
        score = "—" if item["status"] != "scored" else fmt(item["points"])
        band = item["deduction"]

        if band is not None and band.get("points") is not None:
            deduction = f"`{band['id']}` (−{fmt(band['points'])})"

        else:
            deduction = ""

        band_parts = [
            part for part in item["part_points"] if part["kind"] == "band"
        ]

        if not deduction and band_parts:
            deduction = ", ".join(
                f"`{part['id']}` (−{fmt(part['points'])})" for part in band_parts
            )

        evidence = _table_cell(item["evidence"]) or "—"
        table.append(
            f"| {_table_cell(item['title'])} | {score} | {fmt(item['max_points'])} | "
            f"{deduction} | {evidence} |"
        )

        if item["status"] == "scored":
            heading = f"### {item['title']} — {fmt(item['points'])} / {fmt(item['max_points'])}"

        else:
            heading = f"### {item['title']} — {item['status'].replace('_', ' ')}"

        section = [heading, ""]

        if band is not None and band.get("points") is not None:
            section.extend(
                [f"**Deduction** `{band['id']}` (−{fmt(band['points'])})", ""]
            )

        if item["evidence"]:
            section.extend([f"**Evidence** {item['evidence'].strip()}", ""])

        band_parts = [part for part in item["part_points"] if part["kind"] == "band"]
        checkpoint_parts = [
            part for part in item["part_points"] if part["kind"] == "checkpoint"
        ]

        if checkpoint_parts:
            parts = ", ".join(
                f"{part['id']} ({fmt(part['points'])})" for part in checkpoint_parts
            )
            section.extend([f"**Parts** {parts}", ""])

        elif band_parts and band is None:
            bands = ", ".join(
                f"`{part['id']}` (−{fmt(part['points'])})" for part in band_parts
            )
            section.extend([f"**Deduction** {bands}", ""])

        elif item["parts"]:
            section.extend([f"**Parts** {', '.join(item['parts'])}", ""])

        if item["graded_under"] and item["graded_under"] != version:
            section.extend([f"**Graded under** rubric v{item['graded_under']}", ""])

        if item["rationale"]:
            section.extend([item["rationale"].strip(), ""])

        details.append("\n".join(section).rstrip())

    return {
        "assignment": report["assignment"],
        "rubric": report["rubric"],
        "rubric_version": version,
        "rubric_label": f"{report['rubric']} v{version}" if version else report["rubric"],
        "submission": report["submission"],
        "student_login": report["student"]["login"],
        "student_name": report["student"]["name"] or report["student"]["login"],
        "group": group,
        "group_size": str(size),
        "group_label": f"group of {size}: {group}",
        "total": fmt(report["total"]),
        "max_points": fmt(report["max_points"]),
        "items_table": "\n".join(table),
        "items_details": "\n\n".join(details),
    }


def report_markdown(report: dict, template: Template | None = None) -> str:
    """The page a student reads: what each item was worth, and why it got what it got."""
    chosen = template or Template(DEFAULT_TEMPLATE)

    return chosen.substitute(_report_fields(report)).rstrip() + "\n"


def write_reports(
    folder: Path,
    reports: list[dict],
    *,
    template: Template | None = None,
    formats: tuple[str, ...] = (REPORT_MARKDOWN, REPORT_JSON),
) -> list[Path]:
    """Write the requested report files, one folder per student.

    `formats` defaults to both; a caller that sends only one format writes only that file.
    """
    written = []

    for report in reports:
        target = folder / report["student"]["login"]
        target.mkdir(parents=True, exist_ok=True)

        if REPORT_MARKDOWN in formats:
            markdown = target / REPORT_MARKDOWN
            markdown.write_text(report_markdown(report, template), encoding="utf-8")
            written.append(markdown)

        if REPORT_JSON in formats:
            record = target / REPORT_JSON
            record.write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            written.append(record)

    return written
