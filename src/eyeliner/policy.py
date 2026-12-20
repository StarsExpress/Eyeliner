"""Read and validate `.eyeliner/eyeliner.toml`, the one place where an assignment says how it is graded.

The engine never guesses. A policy is looked for in the folder you start from and in every folder
above it; the nearest file wins key by key and the farther ones act as defaults (so a semester root
may hold defaults shared by its assignments). Anything wrong stops the run:

  - no policy anywhere        -> PolicyNotFound (a grader that cannot find its policy must not run);
  - a key the engine does not know, or a value of the wrong type -> PolicyError (a typo must not
    silently change what is graded);
  - a required key missing    -> PolicyError.

Eyeliner reads `.eyeliner/eyeliner.toml`. The sections `gradebook`, `submissions`, `grading`,
`report` and `canvas` are read by the gradebook, submissions, grade, report and canvas commands.
Everything here is validated on load.
"""

from __future__ import annotations

import copy
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib

else:
    import tomli as tomllib

from eyeliner import __version__

POLICY_RELATIVE_PATH = Path(".eyeliner") / "eyeliner.toml"

_REQUIRED = object()

# Every key the engine knows, with its default. A dict default is a nested table. A key whose
# default is `_REQUIRED` has no default and must be written in a policy file.
SCHEMA: dict[str, Any] = {
    "assignment": {
        "id": _REQUIRED,
        "engine": "",
        "total_points": 0,
    },
    # The rubric is data, not code: `eyeliner rubric check` validates it before a grader sees it.
    "rubric": {
        "path": ".eyeliner/rubric.toml",
    },
    # `roster/roster.csv` is the Canvas export a grader downloads, and `column` is the one assignment
    # column in it that this run fills. The column can also be passed per run with `report csv
    # --column`, which wins over this one.
    "gradebook": {
        "path": "roster/roster.csv",
        "column": "",
        # What counts as a score already sitting in the target column: "number" (a cell that parses
        # as a number), "any" (any non-empty cell, markers included) or "none".
        "existing": "number",
        # What the export does when such a value disagrees with the ledger's total: "refuse" writes
        # nothing and lists them, "report" fills the column and lists what it replaced.
        "existing_conflict": "refuse",
    },
    # One PDF per hand-in, named by the submission id. `mapping` is where a PDF meets its students.
    "submissions": {
        "dir": "submissions",
        "mapping": "roster/mapping.csv",
    },
    # The grade ledger is append-only JSON Lines: one record per submission and rubric item.
    "grading": {
        "ledger": "grades/scores.jsonl",
        "require_evidence": True,
        "require_all_items": True,
        "allow_partial_credit": True,
    },
    # Where the filled gradebook and the per-student grading reports go. The export never
    # writes `report.out` and never the roster; `template` is an optional Markdown page.
    "report": {
        "out": "grades/grades.csv",
        "reports_dir": "grades/reports",
        # Optional Markdown page for the per-student report; empty uses the built-in page.
        "template": "",
    },
    # Optional: attach each student's grading report to their Canvas submission. Grades still travel
    # through the filled CSV; this only posts the report as a comment attachment.
    "canvas": {
        # Empty by default: `canvas send` refuses until a real Canvas URL is set, so a
        # gradebook from one school can never be posted to another.
        "base_url": "",
        "course_id": 0,
        "state": "grades/.eyeliner_canvas_state.json",
        "message": "",
        "delay_seconds": 1,
    },
}

_INSIDE_KEYS = (
    ("rubric", "path"),
    ("gradebook", "path"),
    ("submissions", "dir"),
    ("submissions", "mapping"),
    ("grading", "ledger"),
    ("report", "out"),
    ("report", "reports_dir"),
    ("report", "template"),
    ("canvas", "state"),
)


class PolicyError(Exception):
    """The policy is missing, unreadable or wrong: the caller must stop, not carry on."""


class PolicyNotFound(PolicyError):
    """No `.eyeliner/eyeliner.toml` in the start folder or any folder above it."""


@dataclass(frozen=True)
class Policy:
    """A validated policy: `root` is the folder that holds the nearest `.eyeliner/eyeliner.toml`."""

    root: Path
    data: dict[str, Any]
    files: tuple[Path, ...]

    def section(self, name: str) -> dict[str, Any]:
        return self.data[name]

    def resolve(self, relative: str) -> Path:
        """A path from the policy, relative to the assignment folder."""
        return self.root / relative


def find_policy_files(start: Path) -> list[Path]:
    """Every `.eyeliner/eyeliner.toml` from `start` upwards, nearest first."""
    found = []

    for folder in [start.resolve(), *start.resolve().parents]:
        candidate = folder / POLICY_RELATIVE_PATH

        if candidate.is_file():
            found.append(candidate)

    return found


def _defaults(schema: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}

    for key, default in schema.items():
        if isinstance(default, dict):
            result[key] = _defaults(default)

        elif default is _REQUIRED:
            result[key] = None

        else:
            result[key] = copy.deepcopy(default)

    return result


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)

    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)

        else:
            merged[key] = copy.deepcopy(value)

    return merged


def _check_shape(
    data: dict[str, Any], schema: dict[str, Any], where: str, source: Path
) -> None:
    """Reject unknown keys and values of the wrong type in one policy file."""
    for key, value in data.items():
        dotted = f"{where}.{key}" if where else key

        if key not in schema:
            known = ", ".join(sorted(schema))
            raise PolicyError(f"{source}: unknown key '{dotted}' (known here: {known})")

        default = schema[key]

        if isinstance(default, dict):
            if not isinstance(value, dict):
                raise PolicyError(f"{source}: '{dotted}' must be a table")

            _check_shape(value, default, dotted, source)

        elif not _has_type(value, default):
            raise PolicyError(f"{source}: '{dotted}' must be {_type_name(default)}")


def _has_type(value: Any, default: Any) -> bool:
    if default is _REQUIRED or isinstance(default, str):
        return isinstance(value, str)

    if isinstance(default, bool):
        return isinstance(value, bool)

    if isinstance(default, int):
        return isinstance(value, int) and not isinstance(value, bool)

    if isinstance(default, list):
        return isinstance(value, list) and all(isinstance(item, str) for item in value)

    return False


def _type_name(default: Any) -> str:
    if default is _REQUIRED or isinstance(default, str):
        return "a string"

    if isinstance(default, bool):
        return "true or false"

    if isinstance(default, int):
        return "an integer"

    return "a list of strings"


def _check_required(data: dict[str, Any], schema: dict[str, Any], where: str) -> None:
    for key, default in schema.items():
        dotted = f"{where}.{key}" if where else key

        if isinstance(default, dict):
            _check_required(data[key], default, dotted)

        elif default is _REQUIRED and not data[key]:
            raise PolicyError(f"required key '{dotted}' is missing from every policy file")


def _check_gradebook(gradebook: dict[str, Any]) -> None:
    if gradebook["existing"] not in ("number", "any", "none"):
        raise PolicyError('gradebook.existing must be "number", "any" or "none"')

    if gradebook["existing_conflict"] not in ("refuse", "report", "keep"):
        raise PolicyError(
            'gradebook.existing_conflict must be "refuse", "report" or "keep"'
        )


def _check_meaning(data: dict[str, Any]) -> None:
    """The checks that need more than a type: paths, names, ranges, the engine version."""
    _check_inside(data)
    _check_gradebook(data["gradebook"])
    _check_canvas(data["canvas"])
    _check_engine_version(data["assignment"]["engine"])

    if data["assignment"]["total_points"] < 0:
        raise PolicyError("assignment.total_points must be 0 (take it from the rubric) or more")


def _check_inside(data: dict[str, Any]) -> None:
    """Every path the engine writes or reads stays inside the assignment folder."""
    for section, key in _INSIDE_KEYS:
        value = data[section][key]

        if not value:
            continue

        path = Path(value)

        if path.is_absolute() or ".." in path.parts:
            raise PolicyError(f"{section}.{key} must be a path inside the assignment folder")


def _check_canvas(canvas: dict[str, Any]) -> None:
    if canvas["base_url"] and not canvas["base_url"].startswith("https://"):
        raise PolicyError("canvas.base_url must start with https://")

    if canvas["course_id"] < 0:
        raise PolicyError("canvas.course_id must be 0 (unset) or a Canvas course id")

    if canvas["delay_seconds"] < 0:
        raise PolicyError("canvas.delay_seconds must be 0 or more")

    if canvas["message"] and "{total}" not in canvas["message"]:
        raise PolicyError(
            "canvas.message must contain '{total}' so a comment always says the score it names"
        )


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _check_engine_version(requirement: str) -> None:
    """Only the form `>=X.Y[.Z]` is understood; anything else is refused, not ignored."""
    if not requirement:
        return

    match = re.fullmatch(r">=\s*(\d+(?:\.\d+)*)", requirement.strip())

    if not match:
        raise PolicyError(f"assignment.engine must look like '>=0.9.0', not '{requirement}'")

    if _version_tuple(__version__) < _version_tuple(match.group(1)):
        raise PolicyError(
            f"assignment.engine needs eyeliner {requirement}; installed is {__version__}. "
            "Update the pinned tag in requirements-dev.txt."
        )


def load_policy(start: Path | None = None) -> Policy:
    """The merged, validated policy for the folder `start` (default: the current folder)."""
    start_folder = Path(start) if start is not None else Path.cwd()
    files = find_policy_files(start_folder)

    if not files:
        raise PolicyNotFound(
            f"no {POLICY_RELATIVE_PATH.as_posix()} in {start_folder.resolve()} "
            "or any folder above it"
        )

    merged = _defaults(SCHEMA)

    for policy_file in reversed(files):
        try:
            with policy_file.open("rb") as handle:
                parsed = tomllib.load(handle)

        except (OSError, tomllib.TOMLDecodeError) as error:
            raise PolicyError(f"{policy_file}: cannot read policy: {error}") from error

        _check_shape(parsed, SCHEMA, "", policy_file)
        merged = _deep_merge(merged, parsed)

    _check_required(merged, SCHEMA, "")
    _check_meaning(merged)

    return Policy(root=files[0].parent.parent, data=merged, files=tuple(files))
