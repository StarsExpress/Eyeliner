"""Fixtures shared by the tests: a small assignment in the shape a grader actually downloads.

Every student here is invented — `alice`, `bob`, `carol`, `dave` and the names beside them
belong to nobody. No real login, name or section is written into this repo.
"""

from __future__ import annotations

import json
from pathlib import Path

RUBRIC = """
[rubric]
id = "essay-1"
title = "Essay 1 — Written"
assignment = "Essay 1"
version = "1"
total_points = 40

[[items]]
id = "thesis"
title = "Thesis"
points = 12
mode = "levels"
evidence = "page"
prompt = "State the argument the essay makes."

[[items.levels]]
points = 12
descriptor = "Clear, specific thesis that answers the prompt."

[[items.levels]]
points = 9
descriptor = "A thesis is present but broader than the prompt asks."

[[items.levels]]
points = 6
descriptor = "The thesis is implicit or merely restates the prompt."

[[items.levels]]
points = 0
descriptor = "Missing."

[[items]]
id = "evidence"
title = "Evidence"
points = 12
mode = "checkpoints"
evidence = "quote"

[[items.checkpoints]]
id = "e-primary"
points = 5
descriptor = "Primary source quoted and tied to the claim."

[[items.checkpoints]]
id = "e-secondary"
points = 4
descriptor = "Secondary source quoted and tied to the claim."

[[items.checkpoints]]
id = "e-analysis"
points = 3
descriptor = "The evidence is interpreted, not just listed."

[[items]]
id = "structure"
title = "Structure"
points = 10
mode = "deductions"
evidence = "page"

[[items.deductions]]
id = "missing"
points = 10
descriptor = "Missing or incorrect: no discernible organization."

[[items.deductions]]
id = "insufficient"
points = 8
descriptor = "Insufficient: paragraphs in no order, or a claim with no support."

[[items.deductions]]
id = "partial"
points = 5
descriptor = "Partial: an organization exists but the transitions are missing."

[[items.deductions]]
id = "mostly-correct"
points = 2
descriptor = "Mostly correct: ordered, with one misplaced paragraph."

[[items.deductions]]
id = "correct"
points = 0
descriptor = "Correct."

[[items]]
id = "style"
title = "Style"
points = 4
mode = "range"
step = 1
evidence = "none"

[[items]]
id = "citations"
title = "Citations"
points = 2
mode = "binary"
evidence = "none"
"""

DEDUCTION_RUBRIC = """
[rubric]
id = "structure-only"
title = "Structure only"
total_points = 10

[[items]]
id = "structure"
title = "Structure"
points = 10
mode = "deductions"
evidence = "page"

[[items.deductions]]
id = "missing"
points = 10
descriptor = "Missing or incorrect."

[[items.deductions]]
id = "insufficient"
points = 8
descriptor = "Insufficient analysis."

[[items.deductions]]
id = "partial"
points = 5
descriptor = "Partial credit."

[[items.deductions]]
id = "mostly-correct"
points = 2
descriptor = "Mostly correct."

[[items.deductions]]
id = "correct"
points = 0
descriptor = "Correct."
"""

# A Canvas export: header row, a marker row, a Points Possible row, then students.
GRADEBOOK = '''Student,ID,SIS Login ID,Section,Essay 0 Written (1234567),Essay 1 Written (1234568)
,,,,Manual Posting,Manual Posting
    Points Possible,,,,40.00,40.00
"Zhang, Alice",101,alice,Section A,,
"Lee, Bob",102,bob,Section A,,
"Kim, Carol",103,carol,Section B,,
"Patel, Dave",104,dave,Section A,,
'''

MAPPING = """submission,login
1001,alice
1001,bob
1002,carol
"""

POLICY = """
[assignment]
id = "essay-1"
total_points = 40

[rubric]
path = ".eyeliner/rubric.toml"

[gradebook]
path = "roster/roster.csv"
column = "Essay 1 Written"

[submissions]
dir = "submissions"
mapping = "roster/mapping.csv"

[grading]
ledger = "grades/scores.jsonl"

[report]
out = "grades/grades.csv"
reports_dir = "grades/reports"
"""


def write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

    return path


def make_assignment(
    root: Path,
    rubric: str = RUBRIC,
    policy: str = POLICY,
    gradebook: str = GRADEBOOK,
    mapping: str | None = MAPPING,
    pdfs: tuple[str, ...] = ("1001", "1002"),
) -> Path:
    write(root, ".eyeliner/rubric.toml", rubric)
    write(root, ".eyeliner/eyeliner.toml", policy)
    write(root, "roster/roster.csv", gradebook)

    if mapping is not None:
        write(root, "roster/mapping.csv", mapping)

    for name in pdfs:
        write(root, f"submissions/{name}.pdf", "%PDF-1.4\n")

    return root


def record(
    submission: str,
    item: str,
    points: float,
    status: str = "scored",
    evidence: str = "p.1",
    rationale: str = "Because.",
    deduction: str = "",
) -> str:
    return json.dumps(
        {
            "submission": submission,
            "item": item,
            "points": points,
            "status": status,
            "evidence": evidence,
            "rationale": rationale,
            "deduction": deduction,
        }
    )


def write_ledger(root: Path, lines: list[str], name: str = "grades/scores.jsonl") -> Path:
    return write(root, name, "\n".join(lines) + "\n")


def full_ledger(root: Path) -> Path:
    return write_ledger(
        root,
        [
            record("1001", "thesis", 9),
            record("1001", "evidence", 9, evidence="p.2"),
            record("1001", "structure", 5, deduction="partial"),
            record("1001", "style", 3, evidence=""),
            record("1001", "citations", 2, evidence=""),
            record("1002", "thesis", 12),
            record("1002", "evidence", 12, evidence="p.2"),
            record("1002", "structure", 10, deduction="correct"),
            record("1002", "style", 4, evidence=""),
            record("1002", "citations", 2, evidence=""),
        ],
    )


def second_submission_ledger(root: Path) -> Path:
    """Only 1002 is graded, so 1001 can be tested as a roster-only score."""
    return write_ledger(
        root,
        [
            record("1002", "thesis", 12),
            record("1002", "evidence", 12, evidence="p.2"),
            record("1002", "structure", 10, deduction="correct"),
            record("1002", "style", 4, evidence=""),
            record("1002", "citations", 2, evidence=""),
        ],
    )
