"""Read and validate `.eyeliner/rubric.toml`, the assignment's rubric as data an agent can quote.

A rubric is the one document a grader — human or agent — is allowed to invent nothing from. So it is
loaded and checked before a single student is read, and the checks are the same ones the ledger is
later judged by:

  - every item has a stable slug `id`, a title, and points above zero;
  - an item's points are *enumerated*, not implied: `levels` names every score the item allows,
    `checkpoints` names the parts whose sum is the item, `binary` allows 0 or full, and `range`
    allows a step. A score outside that set is an error, never a rounding;
  - the items add up to `rubric.total_points` (to the last half point). A rubric that does not add
    up would make every total wrong in the same way, which is hard to notice later;
  - an unknown key is an error, so a misspelled `descriptor` cannot silently empty a level.

`eyeliner rubric show` renders the same data as Markdown, which is what an agent reads.
"""

from __future__ import annotations

import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eyeliner.policy import Policy

if sys.version_info >= (3, 11):
    import tomllib

else:
    import tomli as tomllib

MODES = ("levels", "range", "binary", "checkpoints", "deductions")
EVIDENCE = ("page", "quote", "none")

_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")

_ALLOWED = {
    "root": {"rubric", "items"},
    "rubric": {"id", "title", "total_points", "assignment", "version", "instructions"},
    "item": {
        "id",
        "title",
        "points",
        "mode",
        "prompt",
        "evidence",
        "notes",
        "step",
        "group",
        "levels",
        "checkpoints",
        "deductions",
        "combine",
    },
    "level": {"points", "descriptor"},
    "checkpoint": {"id", "points", "descriptor"},
    "deduction": {"id", "points", "descriptor"},
}


class RubricError(Exception):
    """The rubric is missing, unreadable or wrong: the caller must stop, not grade with it."""


def fmt(value: float) -> str:
    """`20.0` as `20`, `7.5` as `7.5`: points are written the way the rubric writes them."""
    rounded = round(float(value), 3)

    if rounded == int(rounded):
        return str(int(rounded))

    return f"{rounded:g}"


def _number(value: Any, dotted: str, source: Path) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RubricError(f"{source}: '{dotted}' must be a number")

    if not math.isfinite(value):
        raise RubricError(f"{source}: '{dotted}' must be a finite number")

    return float(value)


def _boolean(value: Any, dotted: str, source: Path) -> bool:
    if not isinstance(value, bool):
        raise RubricError(f"{source}: '{dotted}' must be true or false")

    return value


def _text(value: Any, dotted: str, source: Path, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise RubricError(f"{source}: '{dotted}' must be a string")

    if not allow_empty and not value.strip():
        raise RubricError(f"{source}: '{dotted}' must not be empty")

    return value


def _slug(value: Any, dotted: str, source: Path) -> str:
    text = _text(value, dotted, source)

    if not _SLUG.fullmatch(text):
        raise RubricError(
            f"{source}: '{dotted}' must be a lowercase slug (a-z, 0-9, -), not '{text}'"
        )

    return text


def _check_keys(
    data: dict[str, Any], allowed: set[str], where: str, source: Path
) -> None:
    for key in data:
        if key not in allowed:
            raise RubricError(
                f"{source}: unknown key '{where}{key}' "
                f"(known here: {', '.join(sorted(allowed))})"
            )


@dataclass(frozen=True)
class Level:
    points: float
    descriptor: str


@dataclass(frozen=True)
class Checkpoint:
    id: str
    points: float
    descriptor: str


@dataclass(frozen=True)
class Deduction:
    """One severity band: how much comes off, and what it describes."""

    id: str
    points: float
    descriptor: str


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    points: float
    mode: str
    prompt: str = ""
    evidence: str = "page"
    notes: str = ""
    step: float = 0.5
    levels: tuple[Level, ...] = ()
    checkpoints: tuple[Checkpoint, ...] = ()
    deductions: tuple[Deduction, ...] = ()
    combine: bool = False
    group: str = ""

    def allowed_points(self) -> tuple[float, ...] | None:
        """Every score this item allows, highest first; None means `range` (any step)."""
        if self.mode == "levels":
            return tuple(sorted((level.points for level in self.levels), reverse=True))

        if self.mode == "binary":
            return (self.points, 0.0)

        if self.mode == "checkpoints":
            return tuple(sorted(_subset_sums([point.points for point in self.checkpoints]), reverse=True))

        if self.mode == "deductions":
            return self._deduction_scores()

        return None

    def _deduction_scores(self) -> tuple[float, ...]:
        """Full credit, minus one band (`combine`) or minus any set of them.

        Gradescope's manual rubric is written as deductions: a 15-point question has bands worth
        -15, -12, -8, -4 and -0, and a grader picks the one that fits. This is that screen as data.
        """
        if self.combine:
            sums = _subset_sums([band.points for band in self.deductions])
            scores = {round(max(self.points - total, 0.0), 3) for total in sums}

        else:
            scores = {self.points}
            scores |= {round(max(self.points - band.points, 0.0), 3) for band in self.deductions}

        return tuple(sorted(scores, reverse=True))

    def deduction(self, band_id: str) -> Deduction:
        for band in self.deductions:
            if band.id == band_id:
                return band

        known = ", ".join(band.id for band in self.deductions)
        raise RubricError(f"no deduction '{band_id}' on item '{self.id}' (known: {known})")

    def has_deduction(self, band_id: str) -> bool:
        return any(band.id == band_id for band in self.deductions)

    def allows(self, value: float) -> bool:
        """Whether `value` is a score this rubric can express for this item."""
        allowed = self.allowed_points()

        if allowed is not None:
            return any(math.isclose(value, candidate) for candidate in allowed)

        if value < 0 or value > self.points:
            return False

        if self.step > 0:
            steps = value / self.step

            return math.isclose(steps, round(steps), abs_tol=1e-6)

        return True

    def describe(self) -> str:
        """The allowed scores as a sentence, for error messages."""
        if self.mode == "levels":
            return "one of " + ", ".join(fmt(level.points) for level in self.levels)

        if self.mode == "binary":
            return f"0 or {fmt(self.points)}"

        if self.mode == "checkpoints":
            return f"any sum of the checkpoints, 0 to {fmt(self.points)}"

        if self.mode == "deductions":
            bands = ", ".join(
                f"{fmt(self.points - band.points)} (minus {fmt(band.points)})"
                for band in self.deductions
            )
            every = "any combination" if self.combine else "one"

            return f"full {fmt(self.points)}, or {every} of {bands}"

        return f"0 to {fmt(self.points)} in steps of {fmt(self.step)}"


def _subset_sums(points: list[float]) -> set[float]:
    """Every sum of a subset of `points`, rounded to a thousandth."""
    sums = {0.0}

    for amount in points:
        sums |= {round(total + amount, 3) for total in sums}

    return {round(value, 3) for value in sums}


@dataclass(frozen=True)
class Rubric:
    id: str
    title: str
    total_points: float
    items: tuple[Item, ...]
    assignment: str = ""
    version: str = ""
    instructions: str = ""
    source: Path | None = None

    def item(self, item_id: str) -> Item:
        for candidate in self.items:
            if candidate.id == item_id:
                return candidate

        known = ", ".join(item.id for item in self.items)
        raise RubricError(f"no rubric item '{item_id}' (known: {known})")

    def has_item(self, item_id: str) -> bool:
        return any(candidate.id == item_id for candidate in self.items)


def parse_rubric(data: dict[str, Any], source: Path) -> Rubric:
    """Validate already-parsed TOML and return the rubric; every failure names `source`."""
    _check_keys(data, _ALLOWED["root"], "", source)

    if "rubric" not in data:
        raise RubricError(f"{source}: no [rubric] table")

    head = data["rubric"]

    if not isinstance(head, dict):
        raise RubricError(f"{source}: [rubric] must be a table")

    _check_keys(head, _ALLOWED["rubric"], "rubric.", source)

    for key in ("id", "title", "total_points"):
        if key not in head:
            raise RubricError(f"{source}: rubric.{key} is required")

    total_points = _number(head["total_points"], "rubric.total_points", source)

    if total_points <= 0:
        raise RubricError(
            f"{source}: rubric.total_points is {fmt(total_points)}; every written assignment has "
            "its own total, so set it here (or scaffold the file with `eyeliner init --total N`)"
        )

    raw_items = data.get("items")

    if not isinstance(raw_items, list) or not raw_items:
        raise RubricError(f"{source}: the rubric needs at least one [[items]] entry")

    items = tuple(
        _item(raw, number, source) for number, raw in enumerate(raw_items, start=1)
    )
    _check_unique([rubric_item.id for rubric_item in items], "item id", source)

    summed = sum(item.points for item in items)

    if not math.isclose(summed, total_points, abs_tol=1e-6):
        raise RubricError(
            f"{source}: the items add up to {fmt(summed)}, but rubric.total_points is "
            f"{fmt(total_points)}; one of the two is wrong"
        )

    return Rubric(
        id=_slug(head["id"], "rubric.id", source),
        title=_text(head["title"], "rubric.title", source),
        total_points=total_points,
        items=items,
        assignment=_text(head.get("assignment", ""), "rubric.assignment", source, True),
        version=_text(head.get("version", ""), "rubric.version", source, True),
        instructions=_text(
            head.get("instructions", ""), "rubric.instructions", source, True
        ),
        source=source,
    )


def _item(raw: Any, number: int, source: Path) -> Item:
    where = f"items[{number}]."

    if not isinstance(raw, dict):
        raise RubricError(f"{source}: items[{number}] must be a table")

    _check_keys(raw, _ALLOWED["item"], where, source)

    for key in ("id", "title", "points", "mode"):
        if key not in raw:
            raise RubricError(f"{source}: {where}{key} is required")

    item_id = _slug(raw["id"], f"{where}id", source)
    points = _number(raw["points"], f"{where}points", source)
    mode = _text(raw["mode"], f"{where}mode", source)
    evidence = _text(raw.get("evidence", "page"), f"{where}evidence", source)

    if points <= 0:
        raise RubricError(f"{source}: {where}points must be more than 0")

    if mode not in MODES:
        raise RubricError(f"{source}: {where}mode must be one of {list(MODES)}, not '{mode}'")

    if evidence not in EVIDENCE:
        raise RubricError(
            f"{source}: {where}evidence must be one of {list(EVIDENCE)}, not '{evidence}'"
        )

    step = _number(raw.get("step", 0.5), f"{where}step", source)

    if step <= 0:
        raise RubricError(f"{source}: {where}step must be more than 0")

    levels = _levels(raw.get("levels", []), where, points, source)
    checkpoints = _checkpoints(raw.get("checkpoints", []), where, source)
    deductions = _deductions(raw.get("deductions", []), where, points, source)
    combine = _boolean(raw.get("combine", False), f"{where}combine", source)
    group = _text(raw.get("group", ""), f"{where}group", source, True).strip()

    _check_mode_fits(mode, where, raw, source)
    _check_mode_parts(mode, where, points, levels, checkpoints, deductions, combine, step, source)

    return Item(
        id=item_id,
        title=_text(raw["title"], f"{where}title", source),
        points=points,
        mode=mode,
        prompt=_text(raw.get("prompt", ""), f"{where}prompt", source, True),
        evidence=evidence,
        notes=_text(raw.get("notes", ""), f"{where}notes", source, True),
        step=step,
        levels=levels,
        checkpoints=checkpoints,
        deductions=deductions,
        combine=combine,
        group=group,
    )


def _levels(raw: Any, where: str, points: float, source: Path) -> tuple[Level, ...]:
    if not isinstance(raw, list):
        raise RubricError(f"{source}: {where}levels must be an array of tables")

    levels = []

    for number, entry in enumerate(raw, start=1):
        spot = f"{where}levels[{number}]."

        if not isinstance(entry, dict):
            raise RubricError(f"{source}: {spot[:-1]} must be a table")

        _check_keys(entry, _ALLOWED["level"], spot, source)

        for key in ("points", "descriptor"):
            if key not in entry:
                raise RubricError(f"{source}: {spot}{key} is required")

        value = _number(entry["points"], f"{spot}points", source)

        if value < 0 or value > points:
            raise RubricError(
                f"{source}: {spot}points {fmt(value)} is outside 0..{fmt(points)}"
            )

        levels.append(
            Level(value, _text(entry["descriptor"], f"{spot}descriptor", source))
        )

    return tuple(levels)


def _checkpoints(raw: Any, where: str, source: Path) -> tuple[Checkpoint, ...]:
    if not isinstance(raw, list):
        raise RubricError(f"{source}: {where}checkpoints must be an array of tables")

    checkpoints = []

    for number, entry in enumerate(raw, start=1):
        spot = f"{where}checkpoints[{number}]."

        if not isinstance(entry, dict):
            raise RubricError(f"{source}: {spot[:-1]} must be a table")

        _check_keys(entry, _ALLOWED["checkpoint"], spot, source)

        for key in ("id", "points", "descriptor"):
            if key not in entry:
                raise RubricError(f"{source}: {spot}{key} is required")

        value = _number(entry["points"], f"{spot}points", source)

        if value <= 0:
            raise RubricError(f"{source}: {spot}points must be more than 0")

        checkpoints.append(
            Checkpoint(
                _slug(entry["id"], f"{spot}id", source),
                value,
                _text(entry["descriptor"], f"{spot}descriptor", source),
            )
        )

    return tuple(checkpoints)


def _deductions(
    raw: Any, where: str, points: float, source: Path
) -> tuple[Deduction, ...]:
    if not isinstance(raw, list):
        raise RubricError(f"{source}: {where}deductions must be an array of tables")

    deductions = []

    for number, entry in enumerate(raw, start=1):
        spot = f"{where}deductions[{number}]."

        if not isinstance(entry, dict):
            raise RubricError(f"{source}: {spot[:-1]} must be a table")

        _check_keys(entry, _ALLOWED["deduction"], spot, source)

        for key in ("id", "points", "descriptor"):
            if key not in entry:
                raise RubricError(f"{source}: {spot}{key} is required")

        value = _number(entry["points"], f"{spot}points", source)

        if value < 0 or value > points:
            raise RubricError(
                f"{source}: {spot}points {fmt(value)} is outside 0..{fmt(points)} "
                "(a deduction cannot take more than the item is worth)"
            )

        deductions.append(
            Deduction(
                _slug(entry["id"], f"{spot}id", source),
                value,
                _text(entry["descriptor"], f"{spot}descriptor", source),
            )
        )

    return tuple(deductions)


def _check_mode_fits(
    mode: str, where: str, raw: dict[str, Any], source: Path
) -> None:
    """A `levels` array on a binary item is a rubric that means two things; refuse it."""
    if mode != "levels" and raw.get("levels"):
        raise RubricError(f"{source}: {where}levels is only for mode = \"levels\"")

    if mode != "checkpoints" and raw.get("checkpoints"):
        raise RubricError(
            f"{source}: {where}checkpoints is only for mode = \"checkpoints\""
        )

    if mode != "deductions" and raw.get("deductions"):
        raise RubricError(f"{source}: {where}deductions is only for mode = \"deductions\"")

    if mode != "deductions" and raw.get("combine"):
        raise RubricError(f"{source}: {where}combine is only for mode = \"deductions\"")


def _check_mode_parts(
    mode: str,
    where: str,
    points: float,
    levels: tuple[Level, ...],
    checkpoints: tuple[Checkpoint, ...],
    deductions: tuple[Deduction, ...],
    combine: bool,
    step: float,
    source: Path,
) -> None:
    if mode == "levels":
        if len(levels) < 2:
            raise RubricError(
                f"{source}: {where}a levels item needs at least two levels, or it is binary"
            )

        _check_unique([fmt(level.points) for level in levels], f"{where}level points", source)

        if not any(math.isclose(level.points, points) for level in levels):
            raise RubricError(
                f"{source}: {where}levels has no level worth the full {fmt(points)} points"
            )

    if mode == "checkpoints":
        if not checkpoints:
            raise RubricError(
                f"{source}: {where}a checkpoints item needs at least one checkpoint"
            )

        _check_unique([checkpoint.id for checkpoint in checkpoints], f"{where}checkpoint id", source)
        summed = sum(checkpoint.points for checkpoint in checkpoints)

        if not math.isclose(summed, points, abs_tol=1e-6):
            raise RubricError(
                f"{source}: {where}checkpoints add up to {fmt(summed)}, "
                f"but the item is {fmt(points)}; the checkpoints must cover it exactly"
            )

    if mode == "deductions":
        if len(deductions) < 2:
            raise RubricError(
                f"{source}: {where}a deductions item needs at least two bands "
                "(the manual rubric lists one per severity, including a zero one)"
            )

        _check_unique([band.id for band in deductions], f"{where}deduction id", source)
        _check_unique(
            [fmt(band.points) for band in deductions], f"{where}deduction amount", source
        )

        if combine and not any(math.isclose(band.points, 0) for band in deductions):
            raise RubricError(
                f"{source}: {where}combine = true has no zero band; a combination that adds "
                "nothing must still be writable"
            )

    if mode == "range":
        steps = points / step

        if not math.isclose(steps, round(steps), abs_tol=1e-6):
            raise RubricError(
                f"{source}: {where}range points {fmt(points)} is not a multiple of step {fmt(step)}"
            )


def _check_unique(values: list[str], what: str, source: Path) -> None:
    seen: set[str] = set()
    repeated = []

    for value in values:
        if value in seen:
            repeated.append(value)

        seen.add(value)

    if repeated:
        raise RubricError(f"{source}: duplicate {what}: {', '.join(sorted(set(repeated)))}")


def load_rubric(path: Path) -> Rubric:
    """Read and validate one rubric file."""
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)

    except OSError as error:
        raise RubricError(f"cannot read the rubric {path}: {error}") from error

    except tomllib.TOMLDecodeError as error:
        raise RubricError(f"{path}: cannot read as TOML: {error}") from error

    return parse_rubric(data, path)


def parse_rubric_text(text: str, source: Path) -> Rubric:
    """Validate rubric TOML that has not been written to disk; every failure names `source`."""
    try:
        data = tomllib.loads(text)

    except tomllib.TOMLDecodeError as error:
        raise RubricError(f"{source}: cannot read as TOML: {error}") from error

    return parse_rubric(data, source)


def rubric_from_policy(policy: Policy) -> Rubric:
    """The rubric the policy names, loaded from the assignment folder."""
    path = policy.resolve(policy.section("rubric")["path"])

    return load_rubric(path)


def to_markdown(rubric: Rubric, item_id: str | None = None) -> str:
    """The rubric as Markdown: what an agent reads before it grades."""
    lines = [f"# {rubric.title}", ""]

    head = [f"**Rubric** `{rubric.id}`", f"**Total** {fmt(rubric.total_points)} points"]

    if rubric.assignment:
        head.insert(1, f"**Assignment** {rubric.assignment}")

    if rubric.version:
        head.append(f"**Version** {rubric.version}")

    lines.append(" · ".join(head))
    lines.append("")

    if rubric.instructions:
        lines.extend([rubric.instructions.strip(), ""])

    items = [item for item in rubric.items if item_id is None or item.id == item_id]

    if item_id is not None and not items:
        raise RubricError(f"no rubric item '{item_id}'")

    for name, numbered in _grouped(items):
        if name:
            lines.extend([f"## {name}", ""])

        for number, item in numbered:
            lines.extend(_item_markdown(number, item, 3 if name else 2))

    return "\n".join(lines).rstrip() + "\n"


def _grouped(items: list[Item]) -> list[tuple[str, list[tuple[int, Item]]]]:
    """Items in file order, split by `group`; numbering restarts inside each group.

    An exam is written Q1, Q2, ... and its rubric usually says so. Without a `group` key the
    rendering stays the flat list it always was, so a one-question assignment is unchanged.
    """
    order: list[str] = []
    buckets: dict[str, list[Item]] = {}

    for item in items:
        if item.group not in buckets:
            order.append(item.group)
            buckets[item.group] = []

        buckets[item.group].append(item)

    return [
        (name, list(enumerate(buckets[name], start=1)))
        for name in order
    ]


def _item_markdown(number: int, item: Item, level: int = 2) -> list[str]:
    lines = [
        f"{'#' * level} {number}. {item.title} — {fmt(item.points)} points",
        "",
        f"- **item id**: `{item.id}`",
        f"- **mode**: `{item.mode}`",
        f"- **evidence**: {_evidence_text(item)}",
    ]

    if item.prompt:
        lines.extend(["", item.prompt.strip()])

    if item.notes:
        lines.extend(["", f"> {item.notes.strip()}"])

    if item.mode == "levels":
        lines.extend(["", "| points | what earns it |", "| ---: | --- |"])

        for level in sorted(item.levels, key=lambda level: level.points, reverse=True):
            lines.append(f"| {fmt(level.points)} | {level.descriptor.strip()} |")

    elif item.mode == "checkpoints":
        lines.extend(["", "| checkpoint | points | what earns it |", "| --- | ---: | --- |"])

        for checkpoint in item.checkpoints:
            lines.append(
                f"| `{checkpoint.id}` | {fmt(checkpoint.points)} | {checkpoint.descriptor.strip()} |"
            )

        lines.extend(
            ["", f"Score is the sum of the checkpoints earned; the item is {fmt(item.points)}."]
        )

    elif item.mode == "deductions":
        lines.extend(
            [
                "",
                "| deduction | score | what it describes |",
                "| ---: | ---: | --- |",
            ]
        )

        for band in sorted(item.deductions, key=lambda band: band.points, reverse=True):
            lines.append(
                f"| -{fmt(band.points)} | {fmt(max(item.points - band.points, 0))} | "
                f"{band.descriptor.strip()} |"
            )

        how = (
            "Bands add up (with a floor of 0)"
            if item.combine
            else "Pick the one band that fits"
        )
        lines.extend(["", f"Full credit is {fmt(item.points)}. {how}."])

    elif item.mode == "binary":
        lines.extend(["", f"Score is {fmt(item.points)} or 0; there is no partial credit."])

    else:
        lines.extend(
            ["", f"Score is 0 to {fmt(item.points)} in steps of {fmt(item.step)}."]
        )

    lines.append("")

    return lines


def _evidence_text(item: Item) -> str:
    if item.evidence == "page":
        return "a page number from the scan is required for every score"

    if item.evidence == "quote":
        return "a short quote from the student's work is required for every score"

    return "the student's work speaks for itself; no per-score evidence is recorded"
