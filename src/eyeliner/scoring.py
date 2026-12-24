"""The grade ledger: one JSON Lines record per submission and rubric item.

A record answers three questions and nothing else — which submission, what score, and on what
evidence:

    {"submission": "1001", "item": "error-analysis", "points": 21, "status": "scored",
     "evidence": "p.3, paragraph starting 'The largest source of error...'",
     "rationale": "Names the boundary error and gives one example; no second example.",
     "grader": "eyeliner/agent", "at": "2026-12-08T09:50:00-05:00"}

The ledger is keyed by the hand-in, not by the person: a group report is graded once, and every
student mapped to it receives that score. That is the whole point of grading a PDF rather than a
student, and it means a score can never disagree with itself across two members of one group.

The validator refuses a ledger that:

  - names a submission the mapping does not have, or an item the rubric does not have;
  - scores an item twice, or at a value the rubric cannot express;
  - claims `scored` without the evidence the item demands;
  - marks work `needs_human` without saying what a human must look at;
  - leaves a submission missing an item, when `grading.require_all_items` is on.

`needs_human` is the fail-closed answer for a scan that cannot be read or a case the rubric does not
cover. It is not a zero, and the report counts it separately until a human resolves it.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eyeliner.rubric import Item, Rubric, fmt
from eyeliner.submissions import Submission

STATUSES = ("scored", "needs_human", "excluded", "uncovered")

FIELDS = (
    "submission",
    "item",
    "points",
    "status",
    "evidence",
    "rationale",
    "deduction",
    "parts",
    "grader",
    "at",
    "id",
    "supersedes",
    "version",
    "shape",
    "text",
    "confirm",
)
REQUIRED_FIELDS = ("submission", "item", "status")


def _digest(payload: Any) -> str:
    """A short digest of a JSON-able payload, stable across runs."""
    material = json.dumps(payload, sort_keys=True, default=str)

    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def item_stamps(item: Item) -> tuple[str, str]:
    """The two digests a record carries: what the item scores, and what it says.

    `shape` is everything that decides which scores exist. `text` is everything a person reads. A
    change to the first can invalidate a score; a change to the second only asks for a second look.
    """
    shape = {
        "points": item.points,
        "mode": item.mode,
        "step": item.step,
        "combine": item.combine,
        "evidence": item.evidence,
        "levels": sorted(level.points for level in item.levels),
        "checkpoints": sorted((checkpoint.id, checkpoint.points) for checkpoint in item.checkpoints),
        "deductions": sorted((band.id, band.points) for band in item.deductions),
    }
    text = {
        "title": item.title,
        "prompt": item.prompt,
        "notes": item.notes,
        "group": item.group,
        "levels": [level.descriptor for level in item.levels],
        "checkpoints": [checkpoint.descriptor for checkpoint in item.checkpoints],
        "deductions": [band.descriptor for band in item.deductions],
    }

    return _digest(shape), _digest(text)


def record_id(
    submission: str,
    item: str,
    at: str,
    status: str,
    points: float,
    parts: tuple[str, ...] = (),
) -> str:
    """A short, stable handle for one record, so a later one can name what it replaces."""
    material = f"{submission}|{item}|{at}|{status}|{points}"

    if parts:
        material += "|" + ",".join(parts)

    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


class ScoringError(Exception):
    """The ledger is unreadable or not a ledger: the caller must stop."""


@dataclass(frozen=True)
class Record:
    submission: str
    item: str
    points: float = 0.0
    status: str = "scored"
    evidence: str = ""
    rationale: str = ""
    deduction: str = ""
    parts: tuple[str, ...] = ()
    grader: str = ""
    at: str = ""
    id: str = ""
    supersedes: str = ""
    version: str = ""
    shape: str = ""
    text: str = ""
    confirm: bool = False

    def as_line(self) -> dict[str, object]:
        line: dict[str, object] = {
            "submission": self.submission,
            "item": self.item,
            "points": self.points,
            "status": self.status,
            "evidence": self.evidence,
            "rationale": self.rationale,
            "deduction": self.deduction,
            "grader": self.grader,
            "at": self.at,
            "id": self.id,
            "supersedes": self.supersedes,
            "version": self.version,
            "shape": self.shape,
            "text": self.text,
            "confirm": self.confirm,
        }

        if self.parts:
            line["parts"] = list(self.parts)

        return line


@dataclass(frozen=True)
class SubmissionTotal:
    submission: Submission
    scored_points: float
    items_scored: int
    items_expected: int
    needs_human: int
    excluded: int
    uncovered: int = 0
    recorded: int = 0

    @property
    def complete(self) -> bool:
        return self.items_scored == self.items_expected and not self.needs_human

    @property
    def resolved(self) -> bool:
        closed = self.items_scored + self.excluded + self.uncovered

        return closed == self.items_expected and not self.needs_human


def read_ledger(path: Path) -> list[Record]:
    """Every record in the file, in file order; a malformed line names its number."""
    if not path.is_file():
        return []

    try:
        lines = path.read_text(encoding="utf-8").splitlines()

    except (OSError, UnicodeDecodeError) as error:
        raise ScoringError(f"cannot read the ledger {path}: {error}") from error

    records: list[Record] = []

    for number, line in enumerate(lines, start=1):
        if not line.strip():
            continue

        try:
            data = json.loads(line)

        except ValueError as error:
            raise ScoringError(f"{path} line {number}: not JSON: {error}") from error

        if not isinstance(data, dict):
            raise ScoringError(f"{path} line {number}: expected a JSON object")

        unknown = sorted(set(data) - set(FIELDS))

        if unknown:
            raise ScoringError(
                f"{path} line {number}: unknown field(s) {unknown} "
                f"(known: {', '.join(FIELDS)}); the ledger may have been written by a newer "
                "eyeliner — check the engine pinned in .eyeliner/eyeliner.toml"
            )

        missing = [field for field in REQUIRED_FIELDS if not data.get(field)]

        if missing:
            raise ScoringError(f"{path} line {number}: missing {', '.join(missing)}")

        try:
            points = float(data.get("points", 0))

        except (TypeError, ValueError) as error:
            raise ScoringError(f"{path} line {number}: points must be a number") from error

        raw_parts = data.get("parts", [])

        if not isinstance(raw_parts, list) or not all(isinstance(part, str) for part in raw_parts):
            raise ScoringError(f"{path} line {number}: parts must be a list of strings")

        submission = str(data["submission"])
        item = str(data["item"])
        status = str(data["status"])
        at = str(data.get("at", ""))
        # A ledger written before records carried ids still has to be resoluble: the handle is a
        # function of fields that never change after the line is written.
        ident = str(data.get("id", "")) or record_id(
            submission, item, at, status, points, tuple(raw_parts)
        )

        records.append(
            Record(
                submission=submission,
                item=item,
                points=points,
                status=status,
                evidence=str(data.get("evidence", "")),
                rationale=str(data.get("rationale", "")),
                deduction=str(data.get("deduction", "")),
                parts=tuple(raw_parts),
                grader=str(data.get("grader", "")),
                at=at,
                id=ident,
                supersedes=str(data.get("supersedes", "")),
                version=str(data.get("version", "")),
                shape=str(data.get("shape", "")),
                text=str(data.get("text", "")),
                confirm=bool(data.get("confirm", False)),
            )
        )

    return records


def append_ledger(path: Path, records: list[Record]) -> None:
    """Add records, one JSON object per line; the file is never rewritten or reordered."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record.as_line(), ensure_ascii=False) + "\n")


def validate(
    records: list[Record],
    rubric: Rubric,
    submissions: list[Submission],
    *,
    require_evidence: bool = True,
    require_all_items: bool = True,
    skip: set[str] | None = None,
) -> list[str]:
    """Every way the ledger disagrees with the rubric, the mapping or its own rules."""
    known = {submission.id for submission in submissions}
    problems: list[str] = []
    latest: dict[tuple[str, str], Record] = {}

    for record in records:
        where = f"{record.submission} / {record.item}"

        if record.submission not in known:
            problems.append(f"{where}: '{record.submission}' is not a mapped submission")

            continue

        if not rubric.has_item(record.item):
            problems.append(f"{where}: '{record.item}' is not a rubric item")

            continue

        previous = latest.get((record.submission, record.item))

        if previous is not None:
            if not previous.id or record.supersedes != previous.id:
                problems.append(f"{where}: scored more than once")

        elif record.supersedes:
            problems.append(
                f"{where}: supersedes '{record.supersedes}', but nothing earlier is recorded here"
            )

        latest[(record.submission, record.item)] = record

    for record in latest.values():
        where = f"{record.submission} / {record.item}"

        if record.status not in STATUSES:
            problems.append(f"{where}: status must be one of {list(STATUSES)}")

            continue

        item = rubric.item(record.item)

        if record.shape and record.shape != item_stamps(item)[0]:
            if record.version == rubric.version:
                problems.append(
                    f"{where}: '{item.id}' changed but rubric.version is still '{rubric.version}'; "
                    "bump it, then re-score or --confirm"
                )

            else:
                problems.append(
                    f"{where}: scored against a different shape of '{item.id}' "
                    f"(rubric v{record.version}); re-score or --confirm"
                )

        if record.status == "scored":
            if not item.allows(record.points):
                problems.append(
                    f"{where}: {fmt(record.points)} is not a score this item allows "
                    f"({item.describe()})"
                )

            if require_evidence and item.evidence != "none" and not record.evidence.strip():
                problems.append(
                    f"{where}: no evidence; this item needs a {item.evidence} for every score"
                )

        elif not record.rationale.strip():
            problems.append(
                f"{where}: status '{record.status}' needs a rationale saying what to look at"
            )

        if record.deduction:
            problems.extend(_check_band(item, record, where))

        if record.parts:
            problems.extend(_check_parts(item, record, where))

    if require_all_items:
        for submission in submissions:
            if skip and submission.id in skip:
                continue

            missing = [
                item.id
                for item in rubric.items
                if (submission.id, item.id) not in latest
            ]

            if missing:
                problems.append(
                    f"{submission.id}: {len(missing)} of {len(rubric.items)} items not graded yet "
                    f"({', '.join(missing)})"
                )

    return problems


def _check_parts(item: Item, record: Record, where: str) -> list[str]:
    """A part set must name real checkpoints or bands and add up to the recorded score."""
    if item.mode == "checkpoints":
        known = {checkpoint.id: checkpoint.points for checkpoint in item.checkpoints}
        kind = "checkpoint"

    elif item.mode == "deductions" and item.combine:
        known = {band.id: band.points for band in item.deductions}
        kind = "band"

    else:
        return [
            f"{where}: parts are only for checkpoints and combine = true deductions"
        ]

    if len(set(record.parts)) != len(record.parts):
        return [f"{where}: a {kind} appears more than once in parts"]

    unknown = [part for part in record.parts if part not in known]

    if unknown:
        known_ids = ", ".join(sorted(known))

        return [
            f"{where}: no {kind} '{unknown[0]}' on '{item.id}' (known: {known_ids})"
        ]

    if item.mode == "checkpoints":
        expected = round(sum(known[part] for part in record.parts), 3)

    else:
        expected = round(
            max(item.points - sum(known[part] for part in record.parts), 0.0), 3
        )

    if not math.isclose(expected, record.points):
        return [
            f"{where}: parts add up to {fmt(expected)} points, not {fmt(record.points)}"
        ]

    return []


def _check_band(item: Item, record: Record, where: str) -> list[str]:
    """A named band must exist, and a single-band item must score exactly what the band leaves."""
    if item.mode != "deductions":
        return [f"{where}: a deduction band was named, but item '{item.id}' has none"]

    if not item.has_deduction(record.deduction):
        known = ", ".join(band.id for band in item.deductions)

        return [f"{where}: no band '{record.deduction}' on '{item.id}' (known: {known})"]

    if record.status != "scored" or item.combine:
        return []

    band = item.deduction(record.deduction)
    expected = max(item.points - band.points, 0.0)

    if not math.isclose(record.points, expected):
        return [
            f"{where}: band '{band.id}' means {fmt(expected)} points, not {fmt(record.points)}"
        ]

    return []


def drift(records: list[Record], rubric: Rubric) -> list[str]:
    """Records whose item kept its shape but moved its wording after they were scored."""
    latest: dict[tuple[str, str], Record] = {}

    for record in records:
        latest[(record.submission, record.item)] = record

    found = []

    for (submission_id, item_id), record in sorted(latest.items()):
        if not record.text or not rubric.has_item(item_id):
            continue

        if record.text != item_stamps(rubric.item(item_id))[1]:
            found.append(
                f"{submission_id} / {item_id}: the wording moved since it was scored "
                f"(rubric v{record.version}); read it again, then --confirm or re-score"
            )

    return found


def totals(
    records: list[Record], rubric: Rubric, submissions: list[Submission]
) -> list[SubmissionTotal]:
    """One row per submission, in mapping order; `needs_human` is not folded into the total."""
    latest: dict[str, dict[str, Record]] = {submission.id: {} for submission in submissions}

    for record in records:
        latest.setdefault(record.submission, {})[record.item] = record

    result = []

    for submission in submissions:
        own = list(latest.get(submission.id, {}).values())
        scored = [record for record in own if record.status == "scored"]

        result.append(
            SubmissionTotal(
                submission=submission,
                scored_points=sum(record.points for record in scored),
                items_scored=len({record.item for record in scored}),
                items_expected=len(rubric.items),
                needs_human=sum(1 for record in own if record.status == "needs_human"),
                excluded=sum(1 for record in own if record.status == "excluded"),
                uncovered=sum(1 for record in own if record.status == "uncovered"),
                recorded=len(own),
            )
        )

    return result


def summary_line(rows: list[SubmissionTotal], rubric: Rubric) -> str:
    """One line for the terminal: how much of the rubric is graded, and how clean."""
    expected = len(rows) * len(rubric.items)
    scored = sum(row.items_scored for row in rows)
    pending = sum(row.needs_human for row in rows)
    excluded = sum(row.excluded for row in rows)
    uncovered = sum(row.uncovered for row in rows)

    students = sum(len(row.submission.students) for row in rows)

    return (
        f"{scored}/{expected} item(s) scored, {pending} needs_human, {excluded} excluded, "
        f"{uncovered} uncovered, {len(rows)} submission(s), {students} student(s)"
    )
