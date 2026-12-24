"""The `eyeliner` command.

    eyeliner init [--root DIR] [--force] [--total POINTS]
    eyeliner policy show [--root DIR]
    eyeliner rubric check [--root DIR] [--file PATH]
    eyeliner rubric list|show [--root DIR] [--file PATH] [--item ID]
    eyeliner gradebook columns [--root DIR]
    eyeliner gradebook find NAME [--root DIR]
    eyeliner submissions list [--root DIR]
    eyeliner submissions map SUBMISSION --student LOGIN [--student LOGIN ...] [--root DIR]
    eyeliner submissions check [--root DIR]
    eyeliner grade record --submission ID --item ID [--points N] [--status ...] [--evidence TEXT]
    eyeliner grade adjust --submission ID --item ID (--checkpoint ID ... | --deduction ID ...)
    eyeliner grade check [--root DIR] [--ledger PATH]
    eyeliner grade summary [--root DIR]
    eyeliner report csv --column TEXT [--out PATH] [--root DIR]
    eyeliner report docs [--root DIR]
    eyeliner canvas send (--regenerate | --no-regenerate) [--root DIR] [--column TEXT] [--only LOGIN] [--execute]

The workflow is: scan submissions, decide which students are on each PDF (`submissions map`), grade
one PDF at a time (`grade record`), then fill exactly one column of the downloaded gradebook.

`rubric show` prints the rubric as Markdown: that is what a grading agent reads before it grades.

Exit codes: 0 clean, 1 the check ran and found a problem (an invalid rubric, an unmapped PDF, an
unsupported score), 2 the command could not start because the input is wrong (no policy, a gradebook
that is not a Canvas export, a missing submissions folder). Neither 1 nor 2 ever means "clean".
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from importlib.resources import files
from pathlib import Path
from string import Template

from eyeliner import __version__
from eyeliner.gradebook import (
    Column,
    Gradebook,
    GradebookError,
    load_gradebook,
)
from eyeliner.policy import Policy, PolicyError, load_policy
from eyeliner.report import Existing, existing_cells, fill_gradebook, kept_rows, preexisting_rows
from eyeliner.reports import (
    REPORT_JSON,
    REPORT_MARKDOWN,
    ReportTemplateError,
    build_reports,
    load_template,
    write_reports,
)
from eyeliner.rubric import (
    Item,
    Rubric,
    RubricError,
    fmt,
    load_rubric,
    parse_rubric_text,
    rubric_from_policy,
    to_markdown,
)
from eyeliner.scoring import (
    STATUSES,
    Record,
    ScoringError,
    SubmissionTotal,
    append_ledger,
    drift,
    item_stamps,
    read_ledger,
    record_id,
    summary_line,
    totals,
    validate,
)
from eyeliner.submissions import (
    Submission,
    SubmissionsError,
    build_submissions,
    map_submission,
    mapping_path,
    problems,
    read_mapping,
    scan,
    write_mapping,
)

PREFIX = "[eyeliner]"

# The two rubric scaffolds `init` can write: a grouped exam-shaped example, or one single item.
TEMPLATE_FILES = {"exam": "rubric.toml", "single": "rubric-single.toml"}

# The folders `init` creates, and the one line it prints about each, because the folder is the
# interface a TA meets first.
DIRECTORIES = {
    "submissions": "one PDF per hand-in, named by its submission id",
    "roster": "roster.csv, the Canvas export, and mapping.csv beside it",
    "grades": "grades.csv, the ledger and the reports land here",
}

_TOTAL_LINE = re.compile(r"(?m)^total_points\s*=\s*[^\n]*$")
_ITEM_TABLE = re.compile(r"(?m)^\s*\[\[items\]\]\s*$")
_TABLE_LINE = re.compile(r"^\s*(\[\[?[^\]]+\]\]?)")

# Written at the folder root only when there is no AGENTS.md yet: agents look there first, and the
# protocol itself lives next to the policy, so one release updates one file.
POINTER = """# AGENTS.md

This folder is graded with `eyeliner`. Read [.eyeliner/AGENTS.md](.eyeliner/AGENTS.md) first: it is the
protocol — what to run, in what order, and what is never allowed.

If that file is missing, run `eyeliner init` in this folder.
"""


@dataclass(frozen=True)
class World:
    policy: Policy
    rubric: Rubric
    gradebook: Gradebook
    mapping: dict[str, list[str]]
    submissions: list[Submission]


def _fail(message: str, code: int = 2) -> int:
    print(f"{PREFIX} {message}", file=sys.stderr)

    return code


def _roster_column(world: World, name: str | None = None) -> Column | None:
    """The column this run reads, or None when the folder has not named one."""
    query = name or world.policy.section("gradebook")["column"]

    if not query:
        return None

    try:
        return world.gradebook.column(query)

    except GradebookError:
        return None


def _report_template(world: World) -> Template | None:
    """The folder's Markdown page, or None when it uses the built-in one."""
    relative = world.policy.section("report")["template"]

    if not relative:
        return None

    return load_template(world.policy.resolve(relative))


def _preexisting_rows(
    world: World, ledger: list[Record], name: str | None = None
) -> list[SubmissionTotal]:
    """Submissions the ledger has never seen, whose roster cell already holds a value."""
    column = _roster_column(world, name)

    if column is None:
        return []

    rules = world.policy.section("gradebook")
    rows = totals(ledger, world.rubric, world.submissions)

    return preexisting_rows(world.gradebook, column, rows, rules["existing"])


def _kept_rows(
    world: World, ledger: list[Record], name: str | None = None
) -> list[SubmissionTotal]:
    """Submissions whose roster cell `keep` leaves as it is, although the ledger says otherwise."""
    column = _roster_column(world, name)

    if column is None:
        return []

    rules = world.policy.section("gradebook")
    rows = totals(ledger, world.rubric, world.submissions)

    return kept_rows(
        world.gradebook, column, rows, rules["existing"], rules["existing_conflict"]
    )


def _prior_line(row: SubmissionTotal, gradebook: Gradebook, column: Column) -> str:
    """`1001 (alice 85; bob blank)` — every member, so a gap is visible."""
    parts = []

    for student in row.submission.students:
        value = gradebook.value(column.index, student.login)
        parts.append(f"{student.login} {value}" if value else f"{student.login} blank")

    return f"{row.submission.id} ({'; '.join(parts)})"


def _context(root: Path) -> tuple[Policy, Rubric] | None:
    try:
        policy = load_policy(root)

    except PolicyError as error:
        _fail(f"policy problem: {error}")

        return None

    try:
        rubric = rubric_from_policy(policy)

    except RubricError as error:
        _fail(f"rubric problem: {error}")

        return None

    declared = policy.section("assignment")["total_points"]

    if declared and abs(declared - rubric.total_points) > 1e-9:
        _fail(
            f"assignment.total_points is {fmt(declared)}, but {rubric.source} adds up to "
            f"{fmt(rubric.total_points)}; one of the two is wrong"
        )

        return None

    return policy, rubric


def _world(root: Path) -> World | None:
    context = _context(root)

    if context is None:
        return None

    policy, rubric = context

    try:
        gradebook = load_gradebook(policy.resolve(policy.section("gradebook")["path"]))
        mapping = read_mapping(mapping_path(policy))

    except (GradebookError, SubmissionsError) as error:
        _fail(str(error))

        return None

    try:
        submissions = build_submissions(policy, gradebook, mapping)

    except SubmissionsError as error:
        _fail(str(error))

        return None

    return World(policy, rubric, gradebook, mapping, submissions)


def run_init(root: Path, force: bool, total: float, template: str = "exam") -> int:
    target = root.resolve() / ".eyeliner"
    target.mkdir(parents=True, exist_ok=True)
    written, kept = [], []

    for name in ("eyeliner.toml", "rubric.toml", "AGENTS.md"):
        destination = target / name
        source_name = TEMPLATE_FILES[template] if name == "rubric.toml" else name
        source = files("eyeliner") / "templates" / source_name

        if destination.exists() and not force:
            kept.append(destination)

            continue

        text = source.read_text(encoding="utf-8")

        if name == "rubric.toml":
            # The total belongs to the assignment, so it is substituted here rather than baked into
            # the template. Without --total the scaffold stays at 0 and `rubric check` refuses it.
            points = max(total, 0)
            text = text.replace("__TOTAL__", fmt(points)).replace("__HALF__", fmt(points / 2))

        destination.write_text(text, encoding="utf-8")
        written.append(destination)

    for name, purpose in DIRECTORIES.items():
        folder = root.resolve() / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ".gitkeep").touch()
        print(f"{PREFIX} {name + '/':12} {purpose}")

    mapping = root.resolve() / "roster" / "mapping.csv"

    if not mapping.exists():
        write_mapping(mapping, {})
        written.append(mapping)

    pointer = root.resolve() / "AGENTS.md"

    if not pointer.exists():
        pointer.write_text(POINTER, encoding="utf-8")
        written.append(pointer)

    for path in written:
        print(f"{PREFIX} wrote {path}")

    for path in kept:
        print(f"{PREFIX} kept existing {path} (use --force to overwrite)")

    if total > 0:
        print(
            f"{PREFIX} rubric scaffold is worth {fmt(total)} points: replace its items with the "
            "real rubric, then run `eyeliner rubric check`"
        )

    else:
        print(
            f"{PREFIX} no --total given: .eyeliner/rubric.toml is a scaffold, and `rubric check` will "
            "refuse it until rubric.total_points is set (every assignment has its own total)"
        )

    return 0


def run_policy_show(root: Path) -> int:
    try:
        policy = load_policy(root)

    except PolicyError as error:
        return _fail(f"policy problem: {error}")

    print(f"# {policy.files[0]}")
    print(f"# root: {policy.root}")

    for name, section in policy.data.items():
        print(f"\n[{name}]")

        for key, value in section.items():
            if isinstance(value, str):
                print(f"{key} = {value!r}")

            elif isinstance(value, bool):
                print(f"{key} = {str(value).lower()}")

            elif isinstance(value, list):
                print(f"{key} = {value!r}")

            else:
                print(f"{key} = {value}")

    return 0


def _with_total(text: str, total: float) -> str:
    """Rewrite the one `total_points` line, so a new total is accepted on purpose."""
    if not _TOTAL_LINE.search(text):
        raise RubricError("the rubric has no total_points line to rewrite")

    return _TOTAL_LINE.sub(f"total_points = {fmt(total)}", text, count=1)


def _first_table(block: str) -> str:
    """The first table header the block declares, ignoring blank lines and comments."""
    for line in block.splitlines():
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            continue

        match = _TABLE_LINE.match(line)

        return match.group(1) if match else ""

    return ""


def _item_count(text: str) -> int:
    """How many `[[items]]` tables a rubric text holds."""
    return len(_ITEM_TABLE.findall(text))


def run_rubric_add_item(
    root: Path, file: Path | None, block_path: Path, total: float | None
) -> int:
    """Append one item block, but only when the whole file still validates."""
    if file is not None:
        path = file

    else:
        try:
            policy = load_policy(root)

        except PolicyError as error:
            return _fail(f"policy problem: {error}")

        path = policy.resolve(policy.section("rubric")["path"])

    try:
        original = path.read_text(encoding="utf-8")
        block = (
            sys.stdin.read()
            if str(block_path) == "-"
            else block_path.read_text(encoding="utf-8")
        )

    except OSError as error:
        return _fail(f"cannot read: {error}", 2)

    if not block.strip():
        return _fail("the block is empty; nothing was appended", 2)

    header = _first_table(block)

    if header != "[[items]]":
        return _fail(
            f"the block must start with [[items]], not {header or 'a bare value'}; "
            "an item and its bands belong together",
            2,
        )

    merged = original.rstrip() + "\n\n" + block.strip() + "\n"

    if _item_count(merged) <= _item_count(original):
        return _fail("the block added no [[items]] table; nothing was appended", 2)

    try:
        if total is not None:
            merged = _with_total(merged, total)

        rubric = parse_rubric_text(merged, path)

    except RubricError as error:
        print(f"{PREFIX} refused, nothing was written: {error}", file=sys.stderr)

        return 1

    path.write_text(merged, encoding="utf-8")
    print(f"{PREFIX} wrote {path}: {len(rubric.items)} item(s), {fmt(rubric.total_points)} points")

    return 0


def run_rubric_check(root: Path, file: Path | None) -> int:
    if file is not None:
        try:
            rubric = load_rubric(file)

        except RubricError as error:
            return _fail(f"rubric problem: {error}", 1)

    else:
        try:
            policy = load_policy(root)

        except PolicyError as error:
            return _fail(f"policy problem: {error}")

        try:
            rubric = rubric_from_policy(policy)

        except RubricError as error:
            return _fail(f"rubric problem: {error}", 1)

    print(
        f"{PREFIX} OK - {rubric.id}: {len(rubric.items)} item(s), "
        f"{fmt(rubric.total_points)} points"
    )

    return 0


def run_rubric_list(rubric: Rubric) -> int:
    grouped = any(item.group for item in rubric.items)

    for item in rubric.items:
        prefix = f"{item.group:<10}" if grouped else ""
        print(f"{prefix}{item.id:<24} {fmt(item.points):>6} pts  {item.mode:<12} {item.title}")

    return 0


def run_rubric_show(rubric: Rubric, item: str | None) -> int:
    try:
        print(to_markdown(rubric, item), end="")

    except RubricError as error:
        return _fail(str(error), 1)

    return 0


def run_gradebook_columns(world: World) -> int:
    for column in world.gradebook.columns():
        print(f"{column.index:>2}  {column.name:<48} {column.points:>8}")

    return 0


def run_gradebook_find(world: World, name: str) -> int:
    matches = world.gradebook.find(name)

    if not matches:
        return _fail(f"no student's name matches '{name}'", 1)

    for student in matches:
        print(f"{student.login:<20} {student.name:<32} {student.section}")

    if len(matches) > 1:
        print(
            f"{PREFIX} {len(matches)} students match; pass the SIS Login ID to disambiguate",
            file=sys.stderr,
        )

        return 1

    return 0


def run_submissions_list(world: World) -> int:
    for path in scan(world.policy):
        logins = world.mapping.get(path.stem, [])

        if logins:
            print(f"{path.stem:<14} {', '.join(logins)}")

        else:
            print(f"{path.stem:<14} (not mapped)")

    return 0


def run_submissions_map(world: World, submission: str, logins: list[str]) -> int:
    if submission not in {path.stem for path in scan(world.policy)}:
        return _fail(f"{submission} is not a PDF in the submissions folder")

    try:
        updated = map_submission(world.policy, submission, logins, world.gradebook)

    except SubmissionsError as error:
        return _fail(str(error), 1)

    print(f"{PREFIX} {submission}: {', '.join(updated[submission])}")

    return 0


def run_submissions_check(world: World, column_name: str | None = None) -> int:
    found, unsubmitted = problems(world.policy, world.gradebook, world.mapping)

    for student in unsubmitted[:10]:
        print(f"{PREFIX} no submission from {student.login} ({student.name})")

    if len(unsubmitted) > 10:
        print(f"{PREFIX} ... and {len(unsubmitted) - 10} more without a submission")

    ledger_path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(ledger_path)

    except ScoringError:
        ledger = []

    column = _roster_column(world, column_name)

    if column is not None:
        for row in _preexisting_rows(world, ledger, column_name):
            print(
                f"{PREFIX} {_prior_line(row, world.gradebook, column)} already in the roster; "
                "the ledger has no record"
            )

    if found:
        print(f"{PREFIX} FAIL - {len(found)} problem(s):", file=sys.stderr)

        for problem in found:
            print(f"  {problem}", file=sys.stderr)

        return 1

    print(
        f"{PREFIX} OK - {len(world.submissions)} submission(s) cover "
        f"{sum(len(item.students) for item in world.submissions)} student(s); "
        f"{len(unsubmitted)} did not submit"
    )

    return 0


def _mapping_problems(world: World) -> list[str]:
    found, _ = problems(world.policy, world.gradebook, world.mapping)

    return found


def _ordered_parts(item: Item, selected: list[str]) -> tuple[str, ...]:
    """Order a part set by the rubric, keeping unknown ids and repeats for the validator."""
    if item.mode == "checkpoints":
        order = [checkpoint.id for checkpoint in item.checkpoints]

    else:
        order = [band.id for band in item.deductions]

    rank = {part: index for index, part in enumerate(order)}

    return tuple(sorted(selected, key=lambda part: rank.get(part, len(order))))


def run_grade_record(world: World, arguments: argparse.Namespace) -> int:
    """Append ONE record, but only after the checks `grade check` would apply to it.

    This is the command an agent runs per rubric item, so a bad score is refused at the moment it is
    made instead of surfacing at the end of the assignment. A `checkpoints` record carries the ids it
    awarded; a `combine = true` record carries the bands it applied, so a later person can toggle a
    part instead of guessing from the score.
    """
    ledger_path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        existing = read_ledger(ledger_path)

    except ScoringError as error:
        return _fail(str(error))

    previous = [
        record
        for record in existing
        if record.submission == arguments.submission and record.item == arguments.item
    ]

    replacing = arguments.resolve or arguments.confirm

    if previous and not replacing:
        return _fail(
            f"{arguments.submission} / {arguments.item}: already has a record.\n"
            f"  re-score it: eyeliner grade record --submission {arguments.submission} "
            f"--item {arguments.item} --points N --evidence \"...\" --rationale \"...\" --resolve\n"
            f"  a checkpoints or combine item also takes --checkpoint / --deduction\n"
            f"  keep it:     eyeliner grade record --submission {arguments.submission} "
            f"--item {arguments.item} --rationale \"...\" --confirm\n"
            "  or run `grade check` to see the record it has",
            1,
        )

    item = world.rubric.item(arguments.item) if world.rubric.has_item(arguments.item) else None
    checkpoints = list(arguments.checkpoint or [])
    bands = list(arguments.deduction or [])

    if checkpoints and bands:
        return _fail(
            "--checkpoint and --deduction name different item modes; pass one or the other", 2
        )

    supersedes = ""
    status = arguments.status
    points = arguments.points
    deduction = ""
    parts: tuple[str, ...] = ()
    evidence = arguments.evidence or ""

    if arguments.confirm:
        if not previous:
            return _fail(
                f"{arguments.submission} / {arguments.item}: nothing to confirm; record it first",
                1,
            )

        if checkpoints or bands:
            return _fail(
                "--confirm keeps the record it names, so it takes no --checkpoint or --deduction", 2
            )

        base = previous[-1]
        points = base.points
        status = base.status
        evidence = base.evidence
        deduction = base.deduction
        parts = base.parts

    else:
        if replacing:
            if not previous:
                return _fail(
                    f"{arguments.submission} / {arguments.item}: nothing to resolve; record it first",
                    1,
                )

        if points is None and status == "scored" and item is not None:
            if checkpoints and item.mode == "checkpoints":
                points = round(
                    sum(
                        checkpoint.points
                        for checkpoint in item.checkpoints
                        if checkpoint.id in checkpoints
                    ),
                    3,
                )

            elif bands and item.mode == "deductions" and item.combine:
                points = round(
                    max(
                        item.points
                        - sum(band.points for band in item.deductions if band.id in bands),
                        0.0,
                    ),
                    3,
                )

        if checkpoints:
            if item is None or item.mode != "checkpoints":
                return _fail(
                    f"{arguments.item} is not a checkpoints item; --checkpoint does not apply", 2
                )

            parts = _ordered_parts(item, checkpoints)

        elif bands:
            if item is None or item.mode != "deductions":
                return _fail(
                    f"{arguments.item} is not a deductions item; --deduction does not apply", 2
                )

            if item.combine:
                parts = _ordered_parts(item, bands)

            elif len(bands) == 1:
                deduction = bands[0]

            else:
                return _fail(
                    f"{item.id} takes one deduction band, not {len(bands)}", 2
                )

        elif status == "scored" and item is not None:
            if item.mode == "checkpoints" and points and points > 0:
                return _fail(
                    f"{item.id} is a checkpoints item: pass --checkpoint for every part earned", 2
                )

            if item.mode == "deductions" and item.combine and points is not None and points < item.points:
                return _fail(
                    f"{item.id} combines bands: pass --deduction for every band applied", 2
                )

        if status == "scored" and points is None:
            return _fail("--points is required for a scored record", 2)

        if status != "scored" and (checkpoints or bands):
            return _fail(
                f"status '{status}' does not carry --checkpoint or --deduction", 2
            )

        if points is None:
            points = 0.0

    if replacing and previous and not previous[-1].id:
        return _fail(
            f"{arguments.submission} / {arguments.item}: the record it would replace has no id, "
            "so it cannot be superseded; write that one line by hand, once, and say why",
            1,
        )

    if replacing and previous:
        supersedes = previous[-1].id

    at = datetime.now().astimezone().isoformat(timespec="seconds")
    shape, text = ("", "")

    if item is not None:
        shape, text = item_stamps(item)

    record = Record(
        submission=arguments.submission,
        item=arguments.item,
        points=points,
        status=status,
        evidence=evidence,
        rationale=arguments.rationale or "",
        deduction=deduction,
        parts=parts,
        grader=arguments.grader,
        at=at,
        id=record_id(
            arguments.submission, arguments.item, at, status, points, parts
        ),
        supersedes=supersedes,
        version=world.rubric.version,
        shape=shape,
        text=text,
        confirm=bool(arguments.confirm),
    )
    grading = world.policy.section("grading")
    where = f"{record.submission} / {record.item}:"
    found = [
        problem
        for problem in validate(
            [*existing, record],
            world.rubric,
            world.submissions,
            require_evidence=grading["require_evidence"],
            require_all_items=False,
        )
        if problem.startswith(where)
    ]

    if found:
        print(f"{PREFIX} refused, nothing was written:", file=sys.stderr)

        for problem in found:
            print(f"  {problem}", file=sys.stderr)

        return 1

    append_ledger(ledger_path, [record])
    parts_note = f" ({', '.join(record.parts)})" if record.parts else ""
    print(
        f"{PREFIX} recorded {record.submission} / {record.item}: "
        f"{fmt(record.points)}{parts_note}"
    )

    return 0


def run_grade_adjust(world: World, arguments: argparse.Namespace) -> int:
    """Replace the parts of a checkpoints or combine item, keeping the old record in the chain."""
    ledger_path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        existing = read_ledger(ledger_path)

    except ScoringError as error:
        return _fail(str(error))

    if not world.rubric.has_item(arguments.item):
        return _fail(f"'{arguments.item}' is not a rubric item", 2)

    item = world.rubric.item(arguments.item)

    if not arguments.grader.strip() or not arguments.reason.strip() or not arguments.evidence_note.strip():
        return _fail("--grader, --reason and --evidence-note must not be blank", 2)

    checkpoints = list(arguments.checkpoint or [])
    bands = list(arguments.deduction or [])

    if checkpoints and bands:
        return _fail("--checkpoint and --deduction name different item modes; pass one", 2)

    if checkpoints:
        if item.mode != "checkpoints":
            return _fail(f"{item.id} is not a checkpoints item; --checkpoint does not apply", 2)

        known = {checkpoint.id: checkpoint.points for checkpoint in item.checkpoints}
        parts = tuple(checkpoints)
        points = round(sum(known[part] for part in parts if part in known), 3)

    elif bands:
        if item.mode != "deductions" or not item.combine:
            return _fail(
                f"{item.id} is not a combine = true deductions item; --deduction does not apply", 2
            )

        known = {band.id: band.points for band in item.deductions}
        parts = tuple(bands)
        points = round(
            max(item.points - sum(known[part] for part in parts if part in known), 0.0),
            3,
        )

    else:
        return _fail("pass --checkpoint or --deduction with the target set", 2)

    duplicate = sorted({part for part in parts if parts.count(part) > 1})
    unknown = sorted(part for part in parts if part not in known)

    if duplicate:
        return _fail(f"the target set repeats {', '.join(duplicate)}", 2)

    if unknown:
        known_ids = ", ".join(sorted(known))

        return _fail(
            f"no {'checkpoint' if checkpoints else 'band'} {', '.join(unknown)} on {item.id} "
            f"(known: {known_ids})",
            2,
        )

    parts = _ordered_parts(item, checkpoints or bands)

    latest = {(record.submission, record.item): record for record in existing}
    at = datetime.now().astimezone().isoformat(timespec="seconds")
    shape, text = item_stamps(item)

    records = []
    changed = []
    skipped: list[tuple[str, str]] = []
    missing: list[str] = []

    for submission in dict.fromkeys(arguments.submission):
        base = latest.get((submission, item.id))

        if base is None:
            missing.append(submission)

            continue

        if base.status != "scored":
            skipped.append((submission, base.status))

            continue

        if set(base.parts) == set(parts) and math.isclose(base.points, points):
            continue

        evidence = base.evidence.strip()
        note = arguments.evidence_note.strip()
        evidence = f"{evidence}\n\n{note}".strip() if evidence else note
        record = Record(
            submission=submission,
            item=item.id,
            points=points,
            status="scored",
            evidence=evidence,
            rationale=arguments.reason,
            parts=parts,
            grader=arguments.grader,
            at=at,
            id=record_id(submission, item.id, at, "scored", points, parts),
            supersedes=base.id,
            version=world.rubric.version,
            shape=shape,
            text=text,
        )
        records.append(record)
        changed.append((base, record))

    if missing:
        print(f"{PREFIX} refused, nothing was written:", file=sys.stderr)

        for submission in missing:
            print(
                f"  {submission}: no record for {item.id}; check the submission id",
                file=sys.stderr,
            )

        return 1

    if not records:
        print(f"{PREFIX} nothing to adjust")

        for submission, status in skipped:
            print(
                f"{PREFIX} skipped {submission} / {item.id}: "
                f"latest record is {status}, not scored"
            )

        return 0

    grading = world.policy.section("grading")
    where = {f"{record.submission} / {record.item}:" for record in records}
    found = [
        problem
        for problem in validate(
            [*existing, *records],
            world.rubric,
            world.submissions,
            require_evidence=grading["require_evidence"],
            require_all_items=False,
        )
        if any(problem.startswith(prefix) for prefix in where)
    ]

    if found:
        print(f"{PREFIX} refused, nothing was written:", file=sys.stderr)

        for problem in found:
            print(f"  {problem}", file=sys.stderr)

        return 1

    append_ledger(ledger_path, records)

    for base, record in changed:
        print(
            f"{PREFIX} adjusted {record.submission} / {record.item}: "
            f"{fmt(base.points)} -> {fmt(record.points)} (parts: {', '.join(record.parts)})"
        )

    for submission, status in skipped:
        print(
            f"{PREFIX} skipped {submission} / {item.id}: "
            f"latest record is {status}, not scored"
        )

    return 0


def run_grade_check(world: World, ledger_override: Path | None, column_name: str | None = None) -> int:
    path = ledger_override or world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    mapping_problems = _mapping_problems(world)

    if mapping_problems:
        print(f"{PREFIX} FAIL - the mapping has {len(mapping_problems)} problem(s):", file=sys.stderr)

        for problem in mapping_problems:
            print(f"  {problem}", file=sys.stderr)

        return 1

    grading = world.policy.section("grading")
    prior = _preexisting_rows(world, ledger, column_name)
    prior_ids = {row.submission.id for row in prior}
    found = validate(
        ledger,
        world.rubric,
        world.submissions,
        require_evidence=grading["require_evidence"],
        require_all_items=grading["require_all_items"],
        skip=prior_ids,
    )

    if found:
        print(f"{PREFIX} FAIL - {len(found)} problem(s):", file=sys.stderr)

        for problem in found:
            print(f"  {problem}", file=sys.stderr)

        return 1

    for warning in drift(ledger, world.rubric):
        print(f"{PREFIX} warning: {warning}")

    column = _roster_column(world, column_name)

    if prior and column is not None:
        print(f"{PREFIX} left {len(prior)} submission(s) alone, already in the roster:")

        for row in prior:
            print(f"  {_prior_line(row, world.gradebook, column)}")

    print(f"{PREFIX} OK - {summary_line(totals(ledger, world.rubric, world.submissions), world.rubric)}")

    return 0


def run_grade_summary(world: World, column_name: str | None = None) -> int:
    path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    prior_ids = {row.submission.id for row in _preexisting_rows(world, ledger, column_name)}

    for row in totals(ledger, world.rubric, world.submissions):
        if row.submission.id in prior_ids:
            state = "preexisting"

        elif row.complete:
            state = "complete"

        else:
            state = "open"

        members = ", ".join(student.login for student in row.submission.students)
        print(
            f"{row.submission.id:<14} {fmt(row.scored_points):>6} / {fmt(world.rubric.total_points):<6} "
            f"{row.items_scored}/{row.items_expected} items  {state:<8} {members}"
        )

    print(f"{PREFIX} {summary_line(totals(ledger, world.rubric, world.submissions), world.rubric)}")

    return 0


def run_grade_status(world: World, as_json: bool, column_name: str | None = None) -> int:
    """What is still open, in the shape a fan-out harness can act on."""
    path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    latest: dict[tuple[str, str], Record] = {}

    for record in ledger:
        latest[(record.submission, record.item)] = record

    rules = world.policy.section("gradebook")
    rows = {row.submission.id: row for row in totals(ledger, world.rubric, world.submissions)}
    column = _roster_column(world, column_name)
    prior: list[SubmissionTotal] = []
    prior_ids: set[str] = set()

    if column is not None:
        prior = preexisting_rows(world.gradebook, column, list(rows.values()), rules["existing"])
        prior_ids = {row.submission.id for row in prior}

    entries = []

    for submission in world.submissions:
        if submission.id in prior_ids:
            continue

        missing = [
            item.id
            for item in world.rubric.items
            if (submission.id, item.id) not in latest
        ]
        pending = [
            item.id
            for item in world.rubric.items
            if latest.get((submission.id, item.id)) is not None
            and latest[(submission.id, item.id)].status == "needs_human"
        ]

        conflicts = []
        agrees = 0

        if column is not None:
            for student in submission.students:
                value = world.gradebook.value(column.index, student.login)

                if not value:
                    continue

                cell = Existing(
                    submission.id, student.login, value, rows[submission.id].scored_points
                )

                if cell.is_conflict(rules["existing"]):
                    conflicts.append(cell)

                elif cell.agrees():
                    agrees += 1

        if conflicts:
            roster = "conflict"

        elif agrees:
            roster = "agrees"

        else:
            roster = "ungraded"

        if not missing and not pending and roster != "conflict":
            continue

        entries.append(
            {
                "submission": submission.id,
                "path": str(submission.path),
                "students": [student.login for student in submission.students],
                "missing": missing,
                "needs_human": pending,
                "roster": roster,
                "conflicts": [
                    {"login": cell.login, "roster": cell.value, "ledger": cell.total}
                    for cell in conflicts
                ],
                "scored": len(world.rubric.items) - len(missing) - len(pending),
                "expected": len(world.rubric.items),
            }
        )

    preexisting = []

    if column is not None:
        for row in prior:
            scores = []
            blank = []

            for student in row.submission.students:
                value = world.gradebook.value(column.index, student.login)

                if value:
                    scores.append({"login": student.login, "roster": value})

                else:
                    blank.append(student.login)

            preexisting.append(
                {
                    "submission": row.submission.id,
                    "path": str(row.submission.path),
                    "students": [student.login for student in row.submission.students],
                    "scores": scores,
                    "blank": blank,
                }
            )

    unmapped = [
        {"submission": path.stem, "path": str(path)}
        for path in scan(world.policy)
        if not world.mapping.get(path.stem)
    ]

    if as_json:
        print(
            json.dumps(
                {
                    "complete": not entries and not unmapped,
                    "submissions": entries,
                    "preexisting": preexisting,
                    "unmapped": unmapped,
                },
                indent=2,
            )
        )

        return 0

    for entry in entries:
        print(
            f"{entry['submission']:<12} {entry['scored']}/{entry['expected']} items  "
            f"missing: {', '.join(entry['missing']) or '-'}  "
            f"needs_human: {', '.join(entry['needs_human']) or '-'}  "
            f"roster: {entry['roster']}"
        )

    for entry in preexisting:
        parts = [f"{score['login']} {score['roster']}" for score in entry["scores"]]
        parts.extend(f"{login} blank" for login in entry["blank"])
        print(
            f"{PREFIX} preexisting {entry['submission']} ({', '.join(entry['students'])}): "
            f"{'; '.join(parts)} — left alone"
        )

    if unmapped:
        names = ", ".join(entry["submission"] for entry in unmapped)
        print(f"{PREFIX} {len(unmapped)} unmapped PDF(s): {names} — the export waits for these")

    if not entries and not unmapped:
        print(f"{PREFIX} nothing is open")

    return 0


def run_report_csv(world: World, column_name: str | None, out: Path | None) -> int:
    path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    mapping_problems = _mapping_problems(world)

    if mapping_problems:
        print(f"{PREFIX} refused: the mapping has {len(mapping_problems)} problem(s):", file=sys.stderr)

        for problem in mapping_problems:
            print(f"  {problem}", file=sys.stderr)

        return 1

    name = column_name or world.policy.section("gradebook")["column"]

    try:
        column = world.gradebook.column(name)

    except GradebookError as error:
        return _fail(str(error))

    rows = totals(ledger, world.rubric, world.submissions)
    gradebook_rules = world.policy.section("gradebook")
    prior = preexisting_rows(world.gradebook, column, rows, gradebook_rules["existing"])
    prior_ids = {row.submission.id for row in prior}
    unfinished = [row for row in rows if not row.resolved and row.submission.id not in prior_ids]

    if unfinished:
        print(f"{PREFIX} refused: {len(unfinished)} submission(s) are not finished", file=sys.stderr)

        for row in unfinished:
            print(
                f"  {row.submission.id}: {row.items_scored}/{row.items_expected} items scored"
                + (f", {row.needs_human} needs_human" if row.needs_human else ""),
                file=sys.stderr,
            )

        return 1

    grading = world.policy.section("grading")
    invalid = validate(
        ledger,
        world.rubric,
        world.submissions,
        require_evidence=grading["require_evidence"],
        require_all_items=grading["require_all_items"],
        skip=prior_ids,
    )

    if invalid:
        print(f"{PREFIX} refused: {len(invalid)} problem(s):", file=sys.stderr)

        for problem in invalid:
            print(f"  {problem}", file=sys.stderr)

        return 1

    already = [
        cell
        for cell in existing_cells(world.gradebook, column, rows, gradebook_rules["existing"])
        if cell.submission not in prior_ids
    ]
    conflicts = [cell for cell in already if cell.is_conflict(gradebook_rules["existing"])]
    kept: list[Existing] = []
    skip = set(prior_ids)

    if conflicts and gradebook_rules["existing_conflict"] == "refuse":
        print(
            f"{PREFIX} refused: {len(conflicts)} cell(s) already hold a different score:",
            file=sys.stderr,
        )

        for cell in conflicts:
            print(
                f"  {cell.login} ({cell.submission}): the roster says {cell.value}, "
                f"the ledger says {fmt(cell.total)}",
                file=sys.stderr,
            )

        print(
            '  empty those cells, set [gradebook] existing_conflict = "keep" to leave them, '
            'or "report" to replace them',
            file=sys.stderr,
        )

        return 1

    if conflicts and gradebook_rules["existing_conflict"] == "keep":
        kept = conflicts
        skip.update(cell.submission for cell in conflicts)

    fill_gradebook(world.gradebook, name, ledger, world.rubric, world.submissions, skip=skip)

    destination = out or world.policy.resolve(world.policy.section("report")["out"])

    world.gradebook.write(destination)

    written = {
        student.login
        for row in rows
        if row.submission.id not in skip
        for student in row.submission.students
    }
    scored = 0
    kept_count = 0

    for student in world.gradebook.students:
        value = world.gradebook.value(column.index, student.login)

        if not value:
            continue

        if student.login in written:
            scored += 1

        else:
            kept_count += 1

    blank = len(world.gradebook.students) - scored - kept_count
    print(f"{PREFIX} wrote {destination}")
    print(
        f"{PREFIX} column '{column.name}': "
        f"{scored} student(s) scored, {kept_count} kept, {blank} blank"
    )

    for cell in already:
        if cell.submission in skip:
            continue

        if not cell.agrees():
            print(f"{PREFIX} replaced {cell.login} ({cell.submission}): {cell.value} -> {fmt(cell.total)}")

    for cell in kept:
        print(
            f"{PREFIX} kept {cell.login} ({cell.submission}): the roster says {cell.value}, "
            f"the ledger says {fmt(cell.total)}; the whole submission was left alone"
        )

    for row in prior:
        print(
            f"{PREFIX} left {_prior_line(row, world.gradebook, column)} alone: "
            "already in the roster; the ledger has no record"
        )

    print(f"{PREFIX} the roster was not touched; it is the record of what came in")

    return 0


def run_report_docs(world: World, column_name: str | None = None) -> int:
    path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    try:
        template = _report_template(world)

    except ReportTemplateError as error:
        return _fail(str(error))

    folder = world.policy.resolve(world.policy.section("report")["reports_dir"])
    prior = _preexisting_rows(world, ledger, column_name)
    kept = _kept_rows(world, ledger, column_name)
    left_alone = {row.submission.id for row in [*prior, *kept]}
    reports = build_reports(ledger, world.rubric, world.submissions, skip=left_alone)

    for written in write_reports(folder, reports, template=template):
        print(f"{PREFIX} wrote {written}")

    print(f"{PREFIX} {len(reports)} student report(s) in {folder}")

    column = _roster_column(world, column_name)

    if prior and column is not None:
        for row in prior:
            print(
                f"{PREFIX} no report for {_prior_line(row, world.gradebook, column)}: "
                "already in the roster; the ledger has no record"
            )

    if kept and column is not None:
        for row in kept:
            print(
                f"{PREFIX} no report for {_prior_line(row, world.gradebook, column)}: "
                f"the roster score was kept; the ledger says {fmt(row.scored_points)}"
            )

    return 0


def run_canvas_send(world: World, arguments: argparse.Namespace) -> int:
    from eyeliner.canvas import send_reports

    path = world.policy.resolve(world.policy.section("grading")["ledger"])

    try:
        ledger = read_ledger(path)

    except ScoringError as error:
        return _fail(str(error))

    mapping_problems = _mapping_problems(world)

    if mapping_problems:
        print(f"{PREFIX} refused: the mapping has {len(mapping_problems)} problem(s):", file=sys.stderr)

        for problem in mapping_problems:
            print(f"  {problem}", file=sys.stderr)

        return 1

    try:
        template = _report_template(world)

    except ReportTemplateError as error:
        return _fail(str(error))

    formats = {
        "both": (REPORT_MARKDOWN, REPORT_JSON),
        "md": (REPORT_MARKDOWN,),
        "json": (REPORT_JSON,),
    }[arguments.format]

    canvas = world.policy.section("canvas")
    column = arguments.column or world.policy.section("gradebook")["column"]
    prior = _preexisting_rows(world, ledger, column)
    kept = _kept_rows(world, ledger, column)
    left_alone = {row.submission.id for row in prior}
    left_alone.update(row.submission.id for row in kept if row.resolved)

    return send_reports(
        rubric=world.rubric,
        gradebook=world.gradebook,
        submissions=world.submissions,
        ledger=ledger,
        column_name=column,
        reports_dir=world.policy.resolve(world.policy.section("report")["reports_dir"]),
        course_id=arguments.course_id if arguments.course_id is not None else canvas["course_id"],
        state_file=world.policy.resolve(canvas["state"]),
        base_url=canvas["base_url"],
        message=canvas["message"] if arguments.message is None else arguments.message,
        delay_seconds=canvas["delay_seconds"],
        only=arguments.only,
        execute=arguments.execute,
        skip=left_alone,
        template=template,
        formats=formats,
        regenerate=arguments.regenerate,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eyeliner",
        description="Rubric-driven, evidence-backed grading of scanned written assignments.",
    )
    parser.add_argument("--version", action="version", version=f"eyeliner {__version__}")

    root = {"type": Path, "default": Path.cwd(), "help": "grading folder"}
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="write .eyeliner/eyeliner.toml, .eyeliner/rubric.toml, mapping.csv")
    init.add_argument("--root", **root)
    init.add_argument("--force", action="store_true", help="overwrite existing files")
    init.add_argument(
        "--total",
        type=float,
        default=0,
        help="this assignment's written total, written into the rubric scaffold",
    )
    init.add_argument(
        "--template",
        choices=sorted(TEMPLATE_FILES),
        default="exam",
        help="the rubric scaffold: one grouped exam item pair (exam) or one single item (single)",
    )

    policy = commands.add_parser("policy", help="the merged policy this folder resolves to")
    policy_actions = policy.add_subparsers(dest="action", required=True)
    show = policy_actions.add_parser("show", help="print the merged policy")
    show.add_argument("--root", **root)

    rubric = commands.add_parser("rubric", help="check, list or render the rubric")
    rubric_actions = rubric.add_subparsers(dest="action", required=True)
    check = rubric_actions.add_parser("check", help="validate a rubric file")
    check.add_argument("--root", **root)
    check.add_argument("--file", type=Path, default=None, help="a rubric file to check instead")

    listing = rubric_actions.add_parser("list", help="one line per item")
    listing.add_argument("--root", **root)
    listing.add_argument("--file", type=Path, default=None, help="a rubric file to list instead")

    adder = rubric_actions.add_parser("add-item", help="append one item block to the rubric file")
    adder.add_argument("--root", **root)
    adder.add_argument("--file", type=Path, default=None, help="the rubric to append to instead")
    adder.add_argument(
        "--from",
        dest="block",
        type=Path,
        required=True,
        help="the TOML block to append; '-' reads standard input",
    )
    adder.add_argument("--total", type=float, default=None, help="accept this rubric total instead")

    render = rubric_actions.add_parser("show", help="the rubric as Markdown (what an agent reads)")
    render.add_argument("--root", **root)
    render.add_argument("--item", default=None, help="only this item id")
    render.add_argument("--file", type=Path, default=None, help="a rubric file to render instead")

    gradebook = commands.add_parser("gradebook", help="the downloaded Canvas export")
    gradebook_actions = gradebook.add_subparsers(dest="action", required=True)
    columns = gradebook_actions.add_parser("columns", help="every column and its points possible")
    columns.add_argument("--root", **root)

    find = gradebook_actions.add_parser("find", help="resolve a name from a PDF to a SIS Login ID")
    find.add_argument("name", help="a name as it appears on the PDF")
    find.add_argument("--root", **root)

    submissions = commands.add_parser("submissions", help="the PDFs and the students on them")
    submissions_actions = submissions.add_subparsers(dest="action", required=True)
    listing = submissions_actions.add_parser("list", help="every PDF and its students")
    listing.add_argument("--root", **root)

    mapper = submissions_actions.add_parser("map", help="record the students on one PDF")
    mapper.add_argument("submission", help="the PDF's name without .pdf")
    mapper.add_argument(
        "--student",
        dest="students",
        action="append",
        required=True,
        help="a SIS Login ID; repeat for a group",
    )
    mapper.add_argument("--root", **root)

    check = submissions_actions.add_parser("check", help="is every PDF mapped exactly once?")
    check.add_argument("--root", **root)
    check.add_argument("--column", default=None, help="the roster column, when the policy names none")

    grade = commands.add_parser("grade", help="the ledger")
    grade_actions = grade.add_subparsers(dest="action", required=True)
    record = grade_actions.add_parser("record", help="validate and append ONE score")
    record.add_argument("--root", **root)

    record.add_argument("--submission", required=True, help="the PDF's name without .pdf")
    record.add_argument("--item", required=True, help="the rubric item id")
    record.add_argument(
        "--points",
        type=float,
        default=None,
        help="required unless --confirm or a --checkpoint/--deduction set computes it",
    )
    record.add_argument("--status", default="scored", choices=list(STATUSES))

    record.add_argument("--evidence", default="", help="page number or quote")
    record.add_argument("--rationale", default="", help="why this score, in one sentence")
    record.add_argument(
        "--deduction",
        action="append",
        default=[],
        help="a deduction band id; repeat for a combine = true item",
    )

    record.add_argument(
        "--checkpoint",
        action="append",
        default=[],
        help="a checkpoint id earned; repeat for a checkpoints item",
    )
    record.add_argument("--grader", default="eyeliner/agent", help="who scored it")
    record.add_argument(
        "--resolve",
        action="store_true",
        help="replace the record this submission and item already has, keeping the history",
    )
    record.add_argument(
        "--confirm",
        action="store_true",
        help="keep the score this submission and item already has, and say that a person looked",
    )

    adjust = grade_actions.add_parser(
        "adjust", help="replace the parts of a checkpoints or combine item"
    )
    adjust.add_argument("--root", **root)

    adjust.add_argument(
        "--submission",
        action="append",
        required=True,
        help="the PDF's name without .pdf; repeat for a batch",
    )
    adjust.add_argument("--item", required=True, help="the rubric item id")

    adjust.add_argument(
        "--checkpoint",
        action="append",
        default=[],
        help="a checkpoint id earned; repeat for the target set",
    )
    adjust.add_argument(
        "--deduction",
        action="append",
        default=[],
        help="a band id applied; repeat for the target set",
    )
    adjust.add_argument("--grader", required=True, help="the person making the adjustment")
    adjust.add_argument(
        "--reason",
        required=True,
        help="why the set changed; shown in the student report",
    )
    adjust.add_argument(
        "--evidence-note",
        required=True,
        help="what the person adds to the agent's evidence; shown in the report",
    )

    check = grade_actions.add_parser("check", help="validate the ledger against the rubric")
    check.add_argument("--root", **root)
    check.add_argument("--ledger", type=Path, default=None, help="a ledger file to check")
    check.add_argument("--column", default=None, help="the roster column, when the policy names none")

    summary = grade_actions.add_parser("summary", help="one line per submission")
    summary.add_argument("--root", **root)
    summary.add_argument("--column", default=None, help="the roster column, when the policy names none")

    status = grade_actions.add_parser("status", help="what is still open, one entry per submission")
    status.add_argument("--root", **root)
    status.add_argument("--json", action="store_true", help="machine-readable, for a fan-out runner")
    status.add_argument("--column", default=None, help="the roster column, when the policy names none")

    report = commands.add_parser("report", help="fill the gradebook and write grading reports")
    report_actions = report.add_subparsers(dest="action", required=True)
    csv = report_actions.add_parser("csv", help="write one column of the gradebook")
    csv.add_argument("--root", **root)
    csv.add_argument("--column", default=None, help="the assignment's column in the roster")

    csv.add_argument("--out", type=Path, default=None, help="where to write the filled copy")

    docs = report_actions.add_parser(
        "docs", help="one grading report per student, under grades/reports/"
    )
    docs.add_argument("--root", **root)
    docs.add_argument("--column", default=None, help="the roster column, when the policy names none")

    canvas = commands.add_parser(
        "canvas", help="attach each student's grading report to their Canvas submission"
    )
    canvas_actions = canvas.add_subparsers(dest="action", required=True)
    send = canvas_actions.add_parser("send", help="post the reports (dry run by default)")
    send.add_argument("--root", **root)
    send.add_argument(
        "--format",
        choices=("both", "md", "json"),
        default="both",
        help="which report files to write and attach",
    )

    reports = send.add_mutually_exclusive_group(required=True)
    reports.add_argument(
        "--regenerate",
        action="store_true",
        help="regenerate the report files from the ledger before attaching them",
    )
    reports.add_argument(
        "--no-regenerate",
        action="store_true",
        help="attach the report files already on disk",
    )

    send.add_argument("--column", default=None, help="the assignment's gradebook column")
    send.add_argument("--only", default=None, help="send to this login only")
    send.add_argument("--course-id", type=int, default=None)
    send.add_argument("--message", default=None, help="comment text; may use {total} {max} {sid}")
    send.add_argument(
        "--execute", action="store_true", help="really send; without it nothing leaves this computer"
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)

    if arguments.command == "init":
        return run_init(arguments.root, arguments.force, arguments.total, arguments.template)

    if arguments.command == "policy":
        return run_policy_show(arguments.root)

    if arguments.command == "rubric":
        if arguments.action == "check":
            return run_rubric_check(arguments.root, arguments.file)

        if arguments.action == "add-item":
            return run_rubric_add_item(
                arguments.root, arguments.file, arguments.block, arguments.total
            )

        if arguments.file is not None:
            try:
                rubric = load_rubric(arguments.file)

            except RubricError as error:
                return _fail(f"rubric problem: {error}", 1)

        else:
            context = _context(arguments.root)

            if context is None:
                return 2

            _, rubric = context

        if arguments.action == "list":
            return run_rubric_list(rubric)

        return run_rubric_show(rubric, arguments.item)

    world = _world(arguments.root)

    if world is None:
        return 2

    if arguments.command == "gradebook":
        if arguments.action == "columns":
            return run_gradebook_columns(world)

        return run_gradebook_find(world, arguments.name)

    if arguments.command == "submissions":
        if arguments.action == "list":
            return run_submissions_list(world)

        if arguments.action == "map":
            return run_submissions_map(world, arguments.submission, arguments.students)

        return run_submissions_check(world, arguments.column)

    if arguments.command == "grade":
        if arguments.action == "record":
            return run_grade_record(world, arguments)

        if arguments.action == "check":
            return run_grade_check(world, arguments.ledger, arguments.column)

        if arguments.action == "status":
            return run_grade_status(world, arguments.json, arguments.column)

        if arguments.action == "adjust":
            return run_grade_adjust(world, arguments)

        return run_grade_summary(world, arguments.column)

    if arguments.command == "report":
        if arguments.action == "csv":
            return run_report_csv(world, arguments.column, arguments.out)

        return run_report_docs(world, arguments.column)

    if arguments.command == "canvas":
        return run_canvas_send(world, arguments)

    return 2


if __name__ == "__main__":
    sys.exit(main())
