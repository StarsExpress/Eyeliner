"""The command line: exit codes, the scaffold, and what each subcommand writes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eyeliner.cli import main
from eyeliner.gradebook import load_gradebook
from eyeliner.rubric import load_rubric
from eyeliner.scoring import read_ledger
from helpers import (
    DEDUCTION_RUBRIC,
    GRADEBOOK,
    POLICY,
    full_ledger,
    make_assignment,
    record,
    second_submission_ledger,
    write,
    write_ledger,
)


def test_init_writes_the_three_files(tmp_path: Path) -> None:
    assert main(["init", "--root", str(tmp_path)]) == 0
    assert (tmp_path / ".eyeliner/eyeliner.toml").is_file()
    assert (tmp_path / ".eyeliner/rubric.toml").is_file()
    assert (tmp_path / "roster/mapping.csv").read_text().strip() == "submission,login"


def test_init_takes_the_assignments_own_total(tmp_path: Path) -> None:
    assert main(["init", "--root", str(tmp_path), "--total", "40"]) == 0
    text = (tmp_path / ".eyeliner/rubric.toml").read_text()

    assert "total_points = 40" in text
    assert "__TOTAL__" not in text
    assert main(["rubric", "check", "--root", str(tmp_path)]) == 0


RUBRIC_ITEM_BLOCK = """
[[items]]
id = "q9-1"
group = "Q9"
title = "Q9.1"
points = 4
mode = "deductions"
evidence = "page"

[[items.deductions]]
id = "missing"
points = 4
descriptor = "Missing."

[[items.deductions]]
id = "correct"
points = 0
descriptor = "Correct"
"""


def test_init_writes_a_grouped_example(tmp_path: Path) -> None:
    assert main(["init", "--root", str(tmp_path), "--total", "40"]) == 0

    rubric = load_rubric(tmp_path / ".eyeliner/rubric.toml")

    assert [item.id for item in rubric.items] == ["q1-1", "q1-2"]
    assert {item.group for item in rubric.items} == {"Q1"}
    assert [item.points for item in rubric.items] == [20, 20]
    assert {item.mode for item in rubric.items} == {"deductions"}


def test_init_can_write_the_single_template(tmp_path: Path) -> None:
    assert main(["init", "--root", str(tmp_path), "--total", "10", "--template", "single"]) == 0

    rubric = load_rubric(tmp_path / ".eyeliner/rubric.toml")

    assert len(rubric.items) == 1
    assert rubric.items[0].mode == "levels"
    assert rubric.items[0].points == 10


def test_add_item_appends_a_block_with_a_new_total(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    block = write(tmp_path, "block.toml", RUBRIC_ITEM_BLOCK)
    arguments = ["rubric", "add-item", "--root", str(tmp_path), "--from", str(block)]

    assert main([*arguments, "--total", "44"]) == 0

    rubric = load_rubric(tmp_path / ".eyeliner/rubric.toml")

    assert len(rubric.items) == 6
    assert rubric.item("q9-1").points == 4
    assert rubric.total_points == 44


def test_add_item_refuses_when_the_total_no_longer_matches(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    block = write(tmp_path, "block.toml", RUBRIC_ITEM_BLOCK)
    before = (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8")

    assert main(["rubric", "add-item", "--root", str(tmp_path), "--from", str(block)]) == 1
    assert "refused, nothing was written" in capsys.readouterr().err
    assert (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8") == before


def test_add_item_refuses_a_block_that_is_not_an_item(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    block = write(
        tmp_path,
        "block.toml",
        '[[items.deductions]]\nid = "extra"\npoints = 1\ndescriptor = "Extra."\n',
    )
    before = (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8")

    assert main(["rubric", "add-item", "--root", str(tmp_path), "--from", str(block)]) == 2

    assert "must start with [[items]]" in capsys.readouterr().err
    assert (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8") == before


def test_add_item_refuses_an_empty_block(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    block = write(tmp_path, "block.toml", "   \n\n")
    before = (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8")

    assert main(["rubric", "add-item", "--root", str(tmp_path), "--from", str(block)]) == 2

    assert "empty" in capsys.readouterr().err
    assert (tmp_path / ".eyeliner/rubric.toml").read_text(encoding="utf-8") == before


def test_the_scaffold_is_refused_until_a_total_is_set(tmp_path: Path, capsys) -> None:
    assert main(["init", "--root", str(tmp_path)]) == 0

    assert main(["rubric", "check", "--root", str(tmp_path)]) == 1
    assert "every written assignment has its own total" in capsys.readouterr().err


def test_rubric_check_passes_and_fails(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    assert main(["rubric", "check", "--root", str(tmp_path)]) == 0

    write(tmp_path, ".eyeliner/rubric.toml", "[rubric]\nid = 'x'\ntitle = 'X'\ntotal_points = 5\n")

    assert main(["rubric", "check", "--root", str(tmp_path)]) == 1


def test_gradebook_columns_are_listed(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(["gradebook", "columns", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out

    assert "Essay 1 Written (1234568)" in output
    assert "40.00" in output


def test_a_name_resolves_to_a_login(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(["gradebook", "find", "Alice Zhang", "--root", str(tmp_path)]) == 0
    assert "alice" in capsys.readouterr().out


def test_an_ambiguous_name_is_refused(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=GRADEBOOK.replace('"Kim, Carol"', '"Kim, Alice"'))

    assert main(["gradebook", "find", "Alice", "--root", str(tmp_path)]) == 1
    assert "disambiguate" in capsys.readouterr().err


def test_submissions_are_listed_with_their_students(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(["submissions", "list", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out

    assert "1001" in output
    assert "alice, bob" in output


def test_mapping_a_pdf_records_its_students(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "submissions",
            "map",
            "1002",
            "--student",
            "carol",
            "--student",
            "dave",
            "--root",
            str(tmp_path),
        ]
    )

    assert code == 0
    assert "dave" in (tmp_path / "roster/mapping.csv").read_text()


def test_mapping_a_pdf_that_does_not_exist_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        ["submissions", "map", "999", "--student", "carol", "--root", str(tmp_path)]
    )

    assert code == 2


def test_submissions_check_reports_an_unmapped_pdf(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, mapping="submission,login\n1001,alice\n1001,bob\n")

    assert main(["submissions", "check", "--root", str(tmp_path)]) == 1
    assert "1002.pdf is not mapped" in capsys.readouterr().err


def test_submissions_check_passes_with_the_mapping(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(["submissions", "check", "--root", str(tmp_path)]) == 0
    output = capsys.readouterr().out

    assert "2 submission(s)" in output
    assert "1 did not submit" in output


def test_grade_record_appends_a_valid_score(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade",
            "record",
            "--root",
            str(tmp_path),
            "--submission",
            "1001",
            "--item",
            "thesis",
            "--points",
            "9",
            "--evidence",
            "p.1",
            "--rationale",
            "Mostly there.",
        ]
    )

    assert code == 0
    assert "1001" in (tmp_path / "grades/scores.jsonl").read_text()


def test_grade_record_refuses_an_unsupported_score(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade",
            "record",
            "--root",
            str(tmp_path),
            "--submission",
            "1001",
            "--item",
            "thesis",
            "--points",
            "11",
            "--evidence",
            "p.1",
            "--rationale",
            "Half.",
        ]
    )

    assert code == 1
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_refuses_a_second_record(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    arguments = [
        "grade",
        "record",
        "--root",
        str(tmp_path),
        "--submission",
        "1001",
        "--item",
        "thesis",
        "--points",
        "9",
        "--evidence",
        "p.1",
        "--rationale",
        "ok",
    ]

    assert main(arguments) == 0
    assert main(arguments) == 1


def ledger_with_a_gap(root: Path) -> Path:
    return write_ledger(
        root,
        [
            record("1001", "thesis", 0, status="needs_human", evidence="", rationale="page 3 is blank"),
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


def test_resolve_replaces_a_needs_human(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    ledger_with_a_gap(tmp_path)

    assert main(["grade", "check", "--root", str(tmp_path)]) == 0
    assert main(["report", "csv", "--root", str(tmp_path), "--column", "Essay 1 Written"]) == 1

    resolved = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--points", "9", "--evidence", "p.3",
            "--rationale", "read it on the re-scan", "--resolve",
        ]
    )

    assert resolved == 0
    assert main(["report", "csv", "--root", str(tmp_path), "--column", "Essay 1 Written"]) == 0

    ledger = read_ledger(tmp_path / "grades/scores.jsonl")
    thesis = [
        entry for entry in ledger if entry.submission == "1001" and entry.item == "thesis"
    ]

    assert len(thesis) == 2
    assert thesis[1].supersedes == thesis[0].id
    assert thesis[1].status == "scored"


def test_confirm_keeps_the_score_it_names(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    written = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--points", "9", "--evidence", "p.1", "--rationale", "first read",
        ]
    )

    assert written == 0

    confirmed = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--rationale", "re-read after the wording changed", "--confirm",
        ]
    )

    assert confirmed == 0

    ledger = read_ledger(tmp_path / "grades/scores.jsonl")
    first, second = ledger

    assert second.points == first.points
    assert second.status == first.status
    assert second.confirm
    assert second.supersedes == first.id


def test_confirm_without_a_record_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--rationale", "nothing to keep", "--confirm",
        ]
    )

    assert code == 1


def test_a_points_less_record_needs_confirm(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--evidence", "p.1", "--rationale", "no points given",
        ]
    )

    assert code == 2


def test_a_needs_human_record_needs_no_points(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--status", "needs_human", "--rationale", "page 3 is blank in the scan",
        ]
    )

    assert code == 0
    assert read_ledger(tmp_path / "grades/scores.jsonl")[0].status == "needs_human"


def test_an_uncovered_record_can_be_written(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--status", "uncovered", "--rationale", "no rubric line covers this essay",
        ]
    )

    assert code == 0
    assert read_ledger(tmp_path / "grades/scores.jsonl")[0].status == "uncovered"


def test_a_scored_record_still_needs_points(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--evidence", "p.1", "--rationale", "no points given",
        ]
    )

    assert code == 2
    assert "--points is required" in capsys.readouterr().err


def test_resolve_without_a_record_is_refused(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    code = main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "thesis",
            "--points", "9", "--evidence", "p.3",
            "--rationale", "nothing to replace", "--resolve",
        ]
    )

    assert code == 1
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_writes_the_checkpoint_set(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-secondary",
            "--evidence", "p.1", "--rationale", "Secondary only.",
        ]
    ) == 0

    record = read_ledger(tmp_path / "grades/scores.jsonl")[0]

    assert record.points == 4
    assert record.parts == ("e-secondary",)


def test_grade_record_refuses_a_checkpoints_item_without_parts(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--points", "9", "--evidence", "p.1", "--rationale", "No set.",
        ]
    ) == 2

    assert "pass --checkpoint" in capsys.readouterr().err


def test_grade_record_writes_combined_bands(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "structure",
            "--points", "3",
            "--deduction", "partial", "--deduction", "mostly-correct",
            "--evidence", "p.2", "--rationale", "Two independent mistakes.",
        ]
    ) == 0

    record = read_ledger(tmp_path / "grades/scores.jsonl")[0]

    assert record.points == 3
    assert record.parts == ("partial", "mostly-correct")


def test_grade_record_refuses_combine_zero_without_bands(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "structure",
            "--points", "0", "--evidence", "p.1", "--rationale", "No bands.",
        ]
    ) == 2

    assert "pass --deduction" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_adjust_refuses_blank_provenance(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-secondary",
            "--grader", "",
            "--reason", "Why.",
            "--evidence-note", "Note.",
        ]
    ) == 2

    assert "must not be blank" in capsys.readouterr().err


def test_grade_adjust_replaces_a_combined_band_set(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )
    write_ledger(tmp_path, [record("1001", "structure", 5, evidence="p.2")])

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "structure",
            "--deduction", "partial", "--deduction", "mostly-correct",
            "--grader", "Yuan Jack Yao",
            "--reason", "Two bands apply.",
            "--evidence-note", "Both mistakes are present.",
        ]
    ) == 0

    assert "adjusted 1001 / structure: 5 -> 3" in capsys.readouterr().out

    adjusted = read_ledger(tmp_path / "grades/scores.jsonl")[-1]

    assert adjusted.parts == ("partial", "mostly-correct")


def test_grade_record_refuses_an_unknown_checkpoint(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "nope",
            "--evidence", "p.1", "--rationale", "Typo.",
        ]
    ) == 1

    assert "no checkpoint 'nope'" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_refuses_an_unknown_checkpoint_beside_a_valid_one(
    tmp_path: Path, capsys
) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-primary", "--checkpoint", "nope",
            "--evidence", "p.1", "--rationale", "One typo.",
        ]
    ) == 1

    assert "no checkpoint 'nope'" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_refuses_an_unknown_band_on_a_combine_item(
    tmp_path: Path, capsys
) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "structure",
            "--deduction", "nope",
            "--evidence", "p.1", "--rationale", "Typo.",
        ]
    ) == 1

    assert "no band 'nope'" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_refuses_a_repeated_checkpoint(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-primary", "--checkpoint", "e-primary",
            "--evidence", "p.1", "--rationale", "Duplicate.",
        ]
    ) == 1

    assert "appears more than once" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_refuses_a_repeated_band(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "structure",
            "--deduction", "partial", "--deduction", "partial",
            "--evidence", "p.1", "--rationale", "Duplicate.",
        ]
    ) == 1

    assert "appears more than once" in capsys.readouterr().err
    assert not (tmp_path / "grades/scores.jsonl").exists()


def test_grade_record_stores_parts_in_rubric_order(tmp_path: Path) -> None:
    make_assignment(tmp_path)

    assert main(
        [
            "grade", "record", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-analysis", "--checkpoint", "e-primary",
            "--evidence", "p.1", "--rationale", "Primary and analysis.",
        ]
    ) == 0

    record = read_ledger(tmp_path / "grades/scores.jsonl")[0]

    assert record.parts == ("e-primary", "e-analysis")
    assert record.points == 8


def test_grade_adjust_compares_part_sets_not_order(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-primary", "--checkpoint", "e-analysis",
            "--grader", "Yuan Jack Yao",
            "--reason", "Primary and analysis.",
            "--evidence-note", "Both are present.",
        ]
    ) == 0

    before = len(read_ledger(tmp_path / "grades/scores.jsonl"))
    capsys.readouterr()

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-analysis", "--checkpoint", "e-primary",
            "--grader", "Yuan Jack Yao",
            "--reason", "Same set.",
            "--evidence-note", "Same set.",
        ]
    ) == 0

    assert "nothing to adjust" in capsys.readouterr().out
    assert len(read_ledger(tmp_path / "grades/scores.jsonl")) == before


def test_grade_adjust_swaps_a_checkpoint_set(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "e-secondary",
            "--grader", "Yuan Jack Yao",
            "--reason", "Primary and analysis were not met.",
            "--evidence-note", "Counts secondary alone.",
        ]
    ) == 0

    out = capsys.readouterr().out

    assert "adjusted 1001 / evidence: 9 -> 4" in out

    record = read_ledger(tmp_path / "grades/scores.jsonl")[-1]

    assert record.parts == ("e-secondary",)
    assert record.grader == "Yuan Jack Yao"
    assert "Counts secondary alone." in record.evidence
    assert main(["grade", "check", "--root", str(tmp_path)]) == 0


def test_grade_adjust_refuses_an_unknown_part(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--item", "evidence",
            "--checkpoint", "nope",
            "--grader", "Yuan Jack Yao",
            "--reason", "Typo.",
            "--evidence-note", "Typo.",
        ]
    ) == 2

    assert "no checkpoint nope" in capsys.readouterr().err


def test_grade_adjust_refuses_a_submission_with_no_record(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    before = len(read_ledger(tmp_path / "grades/scores.jsonl"))

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "9999", "--item", "evidence",
            "--checkpoint", "e-secondary",
            "--grader", "Yuan Jack Yao",
            "--reason", "No record.",
            "--evidence-note", "No record.",
        ]
    ) == 1

    assert "9999: no record for evidence" in capsys.readouterr().err
    assert len(read_ledger(tmp_path / "grades/scores.jsonl")) == before


def test_grade_adjust_skips_a_needs_human_base_by_name(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    write_ledger(
        tmp_path,
        [
            record(
                "1001",
                "evidence",
                0,
                status="needs_human",
                evidence="",
                rationale="The scan is blank.",
            ),
            record("1002", "evidence", 12, evidence="p.2"),
        ],
    )

    assert main(
        [
            "grade", "adjust", "--root", str(tmp_path),
            "--submission", "1001", "--submission", "1002",
            "--item", "evidence",
            "--checkpoint", "e-secondary",
            "--grader", "Yuan Jack Yao",
            "--reason", "Secondary only.",
            "--evidence-note", "Counts secondary alone.",
        ]
    ) == 0

    out = capsys.readouterr().out

    assert "adjusted 1002 / evidence: 12 -> 4" in out
    assert "skipped 1001 / evidence: latest record is needs_human, not scored" in out
    records = read_ledger(tmp_path / "grades/scores.jsonl")
    assert [record.status for record in records if record.submission == "1001"] == ["needs_human"]


def test_status_lists_what_is_still_open(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    ledger_with_a_gap(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path)]) == 0

    output = capsys.readouterr().out

    assert "1001" in output
    assert "needs_human: thesis" in output
    assert "1002" not in output


def test_status_json_is_the_fan_out_shape(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    ledger_with_a_gap(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    entry = payload["submissions"][0]

    assert payload["complete"] is False
    assert entry["submission"] == "1001"
    assert entry["students"] == ["alice", "bob"]
    assert entry["missing"] == []
    assert entry["needs_human"] == ["thesis"]
    assert entry["scored"] == 4
    assert entry["expected"] == 5
    assert entry["path"].endswith("1001.pdf")


def test_status_names_a_roster_conflict(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=GRADEBOOK.replace(
            '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,85'
        ),
    )
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)
    entry = payload["submissions"][0]

    assert payload["complete"] is False
    assert entry["roster"] == "conflict"
    assert entry["conflicts"] == [{"login": "alice", "roster": "85", "ledger": 28}]


def test_an_agreeing_cell_leaves_the_queue_empty(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=GRADEBOOK.replace(
            '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,28'
        ),
    )
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    assert json.loads(capsys.readouterr().out) == {
        "complete": True,
        "submissions": [],
        "preexisting": [],
        "unmapped": [],
    }


def test_a_report_is_written_even_when_the_roster_already_agrees(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=GRADEBOOK.replace(
            '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,28'
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "docs", "--root", str(tmp_path)]) == 0

    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()


def test_a_report_is_written_for_a_conflicting_cell_too(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=GRADEBOOK.replace(
            '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,85'
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "docs", "--root", str(tmp_path)]) == 0

    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()


def test_a_mixed_group_is_agrees_when_one_member_holds_the_total(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=GRADEBOOK.replace(
            '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,28'
        ),
    )
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    assert json.loads(capsys.readouterr().out) == {
        "complete": True,
        "submissions": [],
        "preexisting": [],
        "unmapped": [],
    }


def test_status_is_empty_when_nothing_is_open(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path)]) == 0

    assert "nothing is open" in capsys.readouterr().out

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload == {
        "complete": True,
        "submissions": [],
        "preexisting": [],
        "unmapped": [],
    }


def test_status_names_an_unmapped_pdf(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, pdfs=("1001", "1002", "1003"))
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload["complete"] is False
    assert [entry["submission"] for entry in payload["unmapped"]] == ["1003"]

    assert main(["grade", "status", "--root", str(tmp_path)]) == 0

    assert "1 unmapped PDF(s): 1003" in capsys.readouterr().out


def test_grade_check_and_summary(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(["grade", "check", "--root", str(tmp_path)]) == 0
    assert main(["grade", "summary", "--root", str(tmp_path)]) == 0


def test_report_csv_writes_a_copy(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "28"
    assert filled.rows[4][5] == "28"
    assert filled.rows[5][5] == "40"
    assert filled.rows[6][5] == ""
    assert "3 student(s) scored, 0 kept, 1 blank" in capsys.readouterr().out


def test_report_csv_writes_into_grades_and_leaves_the_roster_alone(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)
    roster = (tmp_path / "roster/roster.csv").read_text(encoding="utf-8")

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    assert (tmp_path / "grades/grades.csv").is_file()
    assert (tmp_path / "roster/roster.csv").read_text(encoding="utf-8") == roster

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "28"


ALICE_FILLED = '"Zhang, Alice",101,alice,Section A,,85'


def filled_gradebook(value: str = "85") -> str:
    from helpers import GRADEBOOK

    return GRADEBOOK.replace('"Zhang, Alice",101,alice,Section A,,', ALICE_FILLED.replace("85", value))


def test_the_export_refuses_a_cell_that_already_holds_a_different_score(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 1

    err = capsys.readouterr().err

    assert "already hold a different score" in err
    assert "alice" in err and "85" in err
    assert not (tmp_path / "grades/grades.csv").exists()


def test_the_export_replaces_a_conflict_when_the_policy_says_report(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "report"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    out = capsys.readouterr().out

    assert "replaced alice" in out and "85 -> 28" in out
    assert (tmp_path / "grades/grades.csv").is_file()


def test_a_marker_is_replaced_and_reported(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook("EX"))
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    assert "replaced alice" in capsys.readouterr().out


def test_an_agreeing_cell_is_not_a_conflict(tmp_path: Path) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook("28"))
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0


def test_the_column_can_be_ignored(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting = "none"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0


def test_status_calls_a_roster_score_with_no_ledger_preexisting(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload["complete"] is True
    assert payload["submissions"] == []
    assert payload["preexisting"] == [
        {
            "submission": "1001",
            "path": str(tmp_path / "submissions/1001.pdf"),
            "students": ["alice", "bob"],
            "scores": [{"login": "alice", "roster": "85"}],
            "blank": ["bob"],
        }
    ]

    assert main(["grade", "status", "--root", str(tmp_path)]) == 0

    out = capsys.readouterr().out

    assert "preexisting 1001 (alice, bob): alice 85; bob blank — left alone" in out


def test_status_ignores_the_column_when_the_policy_says_none(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting = "none"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["grade", "status", "--root", str(tmp_path), "--json"]) == 0

    payload = json.loads(capsys.readouterr().out)

    assert payload["complete"] is True
    assert payload["submissions"] == []


def test_grade_check_does_not_wait_for_a_preexisting_submission(tmp_path: Path) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["grade", "check", "--root", str(tmp_path)]) == 0


def test_status_reads_a_column_passed_on_the_command_line(tmp_path: Path, capsys) -> None:
    policy = POLICY.replace('column = "Essay 1 Written"', 'column = ""')
    make_assignment(tmp_path, policy=policy, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(
        [
            "grade", "status", "--root", str(tmp_path),
            "--column", "Essay 1 Written", "--json",
        ]
    ) == 0

    payload = json.loads(capsys.readouterr().out)

    assert [entry["submission"] for entry in payload["preexisting"]] == ["1001"]


def test_grade_check_reads_a_column_passed_on_the_command_line(tmp_path: Path) -> None:
    policy = POLICY.replace('column = "Essay 1 Written"', 'column = ""')
    make_assignment(tmp_path, policy=policy, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["grade", "check", "--root", str(tmp_path)]) == 1
    assert main(
        ["grade", "check", "--root", str(tmp_path), "--column", "Essay 1 Written"]
    ) == 0


def test_the_export_leaves_a_preexisting_submission_alone(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "85"
    assert filled.rows[4][5] == ""
    assert filled.rows[5][5] == "40"

    out = capsys.readouterr().out

    assert "left 1001 (alice 85; bob blank) alone" in out
    assert "1 student(s) scored, 1 kept, 2 blank" in out


def test_a_marker_is_preexisting_when_the_policy_reads_any_marker(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook("EX"),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting = "any"',
        ),
    )
    second_submission_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "EX"
    assert filled.rows[4][5] == ""


def test_keep_leaves_a_conflicting_group_whole(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "keep"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "85"
    assert filled.rows[4][5] == ""
    assert filled.rows[5][5] == "40"

    out = capsys.readouterr().out

    assert "kept alice (1001)" in out
    assert "1 student(s) scored, 1 kept, 2 blank" in out


def test_keep_fills_the_blank_members_of_an_agreeing_group(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook("28"),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "keep"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "28"
    assert filled.rows[4][5] == "28"
    assert filled.rows[5][5] == "40"


def test_keep_is_ignored_when_the_column_is_ignored(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting = "none"\nexisting_conflict = "keep"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 0

    filled = load_gradebook(tmp_path / "grades/grades.csv")

    assert filled.rows[3][5] == "28"
    assert filled.rows[4][5] == "28"


def test_report_docs_leaves_a_preexisting_student_alone(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["report", "docs", "--root", str(tmp_path)]) == 0

    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert not (tmp_path / "grades/reports/bob/grade_report.md").exists()
    assert (tmp_path / "grades/reports/carol/grade_report.md").is_file()

    assert "no report for 1001 (alice 85; bob blank)" in capsys.readouterr().out


def test_report_docs_reads_a_column_passed_on_the_command_line(tmp_path: Path) -> None:
    policy = POLICY.replace('column = "Essay 1 Written"', 'column = ""')
    make_assignment(tmp_path, policy=policy, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(
        ["report", "docs", "--root", str(tmp_path), "--column", "Essay 1 Written"]
    ) == 0

    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert (tmp_path / "grades/reports/carol/grade_report.md").is_file()


def test_report_docs_uses_the_policy_template(tmp_path: Path) -> None:
    policy = POLICY.replace(
        'out = "grades/grades.csv"',
        'out = "grades/grades.csv"\ntemplate = ".eyeliner/report.md"',
    )
    make_assignment(tmp_path, policy=policy)
    full_ledger(tmp_path)
    write(
        tmp_path,
        ".eyeliner/report.md",
        "# $student_name\n\n**$total / $max_points**\n\n$items_table\n\n$items_details\n",
    )

    assert main(["report", "docs", "--root", str(tmp_path)]) == 0

    text = (tmp_path / "grades/reports/alice/grade_report.md").read_text()

    assert text.startswith("# Zhang, Alice")
    assert "**28 / 40**" in text
    assert "| Thesis | 9 | 12 |" in text


def test_report_docs_refuses_a_missing_template(tmp_path: Path, capsys) -> None:
    policy = POLICY.replace(
        'out = "grades/grades.csv"',
        'out = "grades/grades.csv"\ntemplate = ".eyeliner/report.md"',
    )
    make_assignment(tmp_path, policy=policy)
    full_ledger(tmp_path)

    assert main(["report", "docs", "--root", str(tmp_path)]) == 2

    assert "no report template at" in capsys.readouterr().err
    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()


def test_report_docs_refuses_a_template_without_the_details(tmp_path: Path, capsys) -> None:
    policy = POLICY.replace(
        'out = "grades/grades.csv"',
        'out = "grades/grades.csv"\ntemplate = ".eyeliner/report.md"',
    )
    make_assignment(tmp_path, policy=policy)
    full_ledger(tmp_path)
    write(tmp_path, ".eyeliner/report.md", "# $student_name\n")

    assert main(["report", "docs", "--root", str(tmp_path)]) == 2

    assert "missing required placeholder" in capsys.readouterr().err
    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()


def test_canvas_send_renders_the_policy_template(tmp_path: Path) -> None:
    policy = POLICY.replace(
        'out = "grades/grades.csv"',
        'out = "grades/grades.csv"\ntemplate = ".eyeliner/report.md"',
    ) + '\n[canvas]\nbase_url = "https://example.invalid"\n'
    make_assignment(tmp_path, policy=policy)
    full_ledger(tmp_path)
    write(
        tmp_path,
        ".eyeliner/report.md",
        "# $student_name\n\n_Custom page._\n\n$total / $max_points\n\n$items_table\n\n$items_details\n",
    )

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path)]) == 0

    text = (tmp_path / "grades/reports/alice/grade_report.md").read_text()

    assert text.startswith("# Zhang, Alice")
    assert "_Custom page._" in text


def test_submissions_check_names_a_preexisting_score(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path, gradebook=filled_gradebook())
    second_submission_ledger(tmp_path)

    assert main(["submissions", "check", "--root", str(tmp_path)]) == 0

    assert "1001 (alice 85; bob blank) already in the roster" in capsys.readouterr().out


def test_canvas_send_requires_a_regenerate_choice(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["canvas", "send", "--root", str(tmp_path)])

    assert error.value.code == 2


def test_canvas_send_no_regenerate_preserves_existing_reports(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    for login in ("alice", "bob", "carol"):
        target = tmp_path / "grades/reports" / login
        target.mkdir(parents=True)
        (target / "grade_report.md").write_text("post-processed", encoding="utf-8")
        (target / "grade_report.json").write_text("{}", encoding="utf-8")

    assert main(["canvas", "send", "--root", str(tmp_path), "--no-regenerate"]) == 0

    assert (tmp_path / "grades/reports/alice/grade_report.md").read_text() == "post-processed"


def test_canvas_send_can_attach_only_markdown(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path), "--format", "md"]) == 0

    assert (tmp_path / "grades/reports/alice/grade_report.md").is_file()
    assert not (tmp_path / "grades/reports/alice/grade_report.json").exists()


def test_canvas_send_can_attach_only_json(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path), "--format", "json"]) == 0

    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert (tmp_path / "grades/reports/alice/grade_report.json").is_file()


def test_canvas_send_leaves_a_preexisting_submission_alone(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    second_submission_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path)]) == 0

    out = capsys.readouterr().out

    assert "left 1 submission(s) alone" in out
    assert "1 student(s), 1 report(s) to send" in out
    assert "carol: 40 (1002)" in out
    assert "alice: 85" not in out
    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert (tmp_path / "grades/reports/carol/grade_report.md").is_file()


def test_canvas_send_only_a_kept_student_sends_nothing(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "keep"',
        )
        + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path), "--only", "alice"]) == 0

    assert "alice is already in the roster; nothing to send" in capsys.readouterr().out


def test_canvas_send_with_everything_preexisting_sends_nothing(tmp_path: Path, capsys) -> None:
    book = GRADEBOOK.replace(
        '"Zhang, Alice",101,alice,Section A,,', '"Zhang, Alice",101,alice,Section A,,85'
    ).replace('"Kim, Carol",103,carol,Section B,,', '"Kim, Carol",103,carol,Section B,,40')
    make_assignment(
        tmp_path,
        gradebook=book,
        policy=POLICY + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path)]) == 0

    assert "nothing to send" in capsys.readouterr().out


def test_report_docs_leaves_a_kept_conflict_alone(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "keep"',
        ),
    )
    full_ledger(tmp_path)

    assert main(["report", "docs", "--root", str(tmp_path)]) == 0

    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert not (tmp_path / "grades/reports/bob/grade_report.md").exists()
    assert (tmp_path / "grades/reports/carol/grade_report.md").is_file()

    assert "the roster score was kept; the ledger says 28" in capsys.readouterr().out


def test_canvas_send_leaves_a_kept_conflict_alone(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path,
        gradebook=filled_gradebook(),
        policy=POLICY.replace(
            'column = "Essay 1 Written"',
            'column = "Essay 1 Written"\nexisting_conflict = "keep"',
        )
        + '\n[canvas]\nbase_url = "https://example.invalid"\n',
    )
    full_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path)]) == 0

    out = capsys.readouterr().out

    assert "left 1 submission(s) alone" in out
    assert not (tmp_path / "grades/reports/alice/grade_report.md").exists()
    assert (tmp_path / "grades/reports/carol/grade_report.md").is_file()


def test_report_csv_refuses_an_unfinished_submission(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    write_ledger(tmp_path, [record("1001", "thesis", 12)])

    assert main(["report", "csv", "--root", str(tmp_path)]) == 1
    assert "not finished" in capsys.readouterr().err


def test_report_csv_names_a_bad_column(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    full_ledger(tmp_path)

    code = main(["report", "csv", "--root", str(tmp_path), "--column", "Essay 9 Written"])

    assert code == 2
    assert "no column matches" in capsys.readouterr().err


def test_a_folder_without_a_policy_is_bad_input(tmp_path: Path, capsys) -> None:
    assert main(["grade", "check", "--root", str(tmp_path)]) == 2
    assert "policy problem" in capsys.readouterr().err


def test_a_missing_gradebook_is_bad_input(tmp_path: Path, capsys) -> None:
    make_assignment(tmp_path)
    (tmp_path / "roster/roster.csv").unlink()

    assert main(["submissions", "check", "--root", str(tmp_path)]) == 2
    assert "no roster at" in capsys.readouterr().err


def test_two_assignments_keep_their_own_totals(tmp_path: Path, capsys) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    make_assignment(first)
    make_assignment(
        second,
        rubric="""
[rubric]
id = "small"
title = "A 12-point reflection"
total_points = 12

[[items]]
id = "reflection"
title = "Reflection"
points = 12
mode = "binary"
evidence = "none"
""",
        policy=POLICY.replace("total_points = 40", "total_points = 12"),
    )

    assert main(["rubric", "check", "--root", str(first)]) == 0
    assert main(["rubric", "check", "--root", str(second)]) == 0

    output = capsys.readouterr().out
    assert "40 points" in output
    assert "12 points" in output


def test_report_csv_refuses_an_unmapped_pdf(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path, mapping="submission,login\n1001,alice\n1001,bob\n"
    )
    full_ledger(tmp_path)

    assert main(["report", "csv", "--root", str(tmp_path)]) == 1
    assert "the mapping has" in capsys.readouterr().err
    assert not (tmp_path / "grades/grades.csv").exists()


def test_grade_check_refuses_an_unmapped_pdf(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path, mapping="submission,login\n1001,alice\n1001,bob\n"
    )
    full_ledger(tmp_path)

    assert main(["grade", "check", "--root", str(tmp_path)]) == 1
    assert "1002.pdf is not mapped" in capsys.readouterr().err


def test_canvas_send_refuses_an_unmapped_pdf(tmp_path: Path, capsys) -> None:
    make_assignment(
        tmp_path, mapping="submission,login\n1001,alice\n1001,bob\n"
    )
    full_ledger(tmp_path)

    assert main(["canvas", "send", "--regenerate", "--root", str(tmp_path)]) == 1
    assert "the mapping has" in capsys.readouterr().err


def test_init_writes_the_agent_protocol(tmp_path: Path) -> None:
    assert main(["init", "--root", str(tmp_path), "--total", "30"]) == 0
    assert (tmp_path / ".eyeliner/AGENTS.md").is_file()

    pointer = (tmp_path / "AGENTS.md").read_text()
    assert ".eyeliner/AGENTS.md" in pointer


def test_init_keeps_an_existing_root_agents_md(tmp_path: Path) -> None:
    (tmp_path / "AGENTS.md").write_text("# mine\n", encoding="utf-8")

    assert main(["init", "--root", str(tmp_path), "--total", "30"]) == 0
    assert (tmp_path / "AGENTS.md").read_text() == "# mine\n"


def test_the_shipped_protocol_matches_the_repository() -> None:
    repo = Path(__file__).resolve().parents[1]
    shipped = repo / "src/eyeliner/templates/AGENTS.md"

    assert shipped.read_text() == (repo / "AGENTS.md").read_text()
