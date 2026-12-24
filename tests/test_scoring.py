"""The ledger: what a record may say, and what validation refuses."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.gradebook import load_gradebook
from eyeliner.policy import load_policy
from eyeliner.rubric import rubric_from_policy
from eyeliner.scoring import (
    Record,
    ScoringError,
    append_ledger,
    drift,
    item_stamps,
    read_ledger,
    summary_line,
    totals,
    validate,
)
from eyeliner.submissions import build_submissions, read_mapping
from helpers import DEDUCTION_RUBRIC, POLICY, full_ledger, make_assignment, record, write, write_ledger


def context(tmp_path: Path):
    make_assignment(tmp_path)
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))

    return rubric_from_policy(policy), submissions


def test_a_complete_ledger_is_clean(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(full_ledger(tmp_path))

    assert validate(ledger, rubric, submissions) == []


def test_an_unsupported_score_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(write_ledger(tmp_path, [record("1001", "thesis", 11)]))

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("not a score this item allows" in problem for problem in found)


def test_a_checkpoint_sum_is_allowed(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(tmp_path, [record("1001", "evidence", 4, evidence="p.1")])
    )

    assert validate(ledger, rubric, submissions, require_all_items=False) == []


def test_a_checkpoints_record_with_parts_is_clean(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = [
        Record("1001", "evidence", 4, evidence="p.1", parts=("e-secondary",))
    ]

    assert validate(ledger, rubric, submissions, require_all_items=False) == []


def test_parts_that_do_not_add_up_are_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = [
        Record("1001", "evidence", 9, evidence="p.1", parts=("e-secondary",))
    ]

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("parts add up" in problem for problem in found)


def test_an_unknown_part_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = [
        Record("1001", "evidence", 4, evidence="p.1", parts=("nope",))
    ]

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("no checkpoint 'nope'" in problem for problem in found)


def test_parts_on_a_levels_item_are_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = [Record("1001", "thesis", 9, evidence="p.1", parts=("x",))]

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("parts are only" in problem for problem in found)


def test_a_combine_record_with_bands_is_clean(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))
    ledger = [
        Record(
            "1001",
            "structure",
            3,
            evidence="p.2",
            parts=("partial", "mostly-correct"),
        )
    ]

    assert validate(
        ledger, rubric_from_policy(policy), submissions, require_all_items=False
    ) == []


def test_a_combine_record_whose_bands_do_not_add_up_is_refused(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "deductions"\ncombine = true'),
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))
    ledger = [
        Record("1001", "structure", 8, evidence="p.2", parts=("partial", "mostly-correct"))
    ]

    found = validate(
        ledger, rubric_from_policy(policy), submissions, require_all_items=False
    )

    assert any("parts add up" in problem for problem in found)


def test_a_score_without_evidence_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(tmp_path, [record("1001", "thesis", 12, evidence="")])
    )

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("no evidence" in problem for problem in found)


def test_evidence_is_not_required_for_a_none_item(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(tmp_path, [record("1001", "citations", 2, evidence="")])
    )

    assert validate(ledger, rubric, submissions, require_all_items=False) == []


def test_a_duplicate_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(
            tmp_path,
            [record("1001", "thesis", 12), record("1001", "thesis", 9)],
        )
    )

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("more than once" in problem for problem in found)


def test_a_duplicate_without_a_supersedes_is_still_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    first = Record("1001", "thesis", 0, status="needs_human", evidence="", rationale="blank", id="aaa")
    second = Record("1001", "thesis", 9, evidence="p.3", id="bbb")

    found = validate([first, second], rubric, submissions, require_all_items=False)

    assert any("scored more than once" in problem for problem in found)


def test_a_superseding_record_replaces_the_earlier_one(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    first = Record("1001", "thesis", 0, status="needs_human", evidence="", rationale="blank", id="aaa")
    second = Record("1001", "thesis", 9, evidence="p.3", id="bbb", supersedes="aaa")

    assert validate([first, second], rubric, submissions, require_all_items=False) == []
    assert totals([first, second], rubric, submissions)[0].scored_points == 9


def test_a_supersedes_naming_nothing_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    stray = Record("1001", "thesis", 9, evidence="p.3", id="ccc", supersedes="nope")

    found = validate([stray], rubric, submissions, require_all_items=False)

    assert any("nothing earlier" in problem for problem in found)


def test_uncovered_closes_an_item_without_a_score(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    records = [
        Record("1001", "thesis", 0, status="uncovered", evidence="", rationale="the prompt has no thesis"),
        Record("1001", "evidence", 9, evidence="p.2"),
        Record("1001", "structure", 5, evidence="p.1", deduction="partial"),
        Record("1001", "style", 3, evidence=""),
        Record("1001", "citations", 2, evidence=""),
    ]

    assert validate(records, rubric, submissions, require_all_items=False) == []
    row = totals(records, rubric, submissions)[0]

    assert row.uncovered == 1
    assert row.resolved


DECIMAL_RUBRIC = """
[rubric]
id = "decimal"
title = "Decimal bands"
total_points = 1

[[items]]
id = "micro"
title = "Micro"
points = 1
mode = "deductions"
combine = true
evidence = "none"

[[items.deductions]]
id = "a"
points = 0.7
descriptor = "A."

[[items.deductions]]
id = "b"
points = 0.2
descriptor = "B."

[[items.deductions]]
id = "c"
points = 0.1
descriptor = "C."

[[items.deductions]]
id = "none"
points = 0
descriptor = "None."
"""


def test_decimal_bands_that_sum_to_zero_are_clean(tmp_path: Path) -> None:
    make_assignment(
        tmp_path,
        rubric=DECIMAL_RUBRIC,
        policy=POLICY.replace("total_points = 40", "total_points = 1"),
    )
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")
    submissions = build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv"))
    ledger = [
        Record("1001", "micro", 0.0, evidence="", parts=("a", "b", "c"))
    ]

    assert validate(
        ledger, rubric_from_policy(policy), submissions, require_all_items=False
    ) == []


def test_a_superseded_shape_does_not_block_its_replacement(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    item = rubric.item("thesis")
    old = Record(
        "1001", "thesis", 9, evidence="p.1", version="0", shape="dead", id="old"
    )
    new = Record(
        "1001",
        "thesis",
        12,
        evidence="p.2",
        version=rubric.version,
        shape=item_stamps(item)[0],
        id="new",
        supersedes="old",
    )

    assert validate([old, new], rubric, submissions, require_all_items=False) == []


def test_a_superseded_parts_error_does_not_block_its_replacement(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    old = Record(
        "1001", "evidence", 9, evidence="p.1", parts=("nope",), id="old"
    )
    new = Record(
        "1001",
        "evidence",
        4,
        evidence="p.2",
        parts=("e-secondary",),
        id="new",
        supersedes="old",
    )

    assert validate([old, new], rubric, submissions, require_all_items=False) == []


def test_a_shape_change_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    record = Record("1001", "thesis", 9, evidence="p.1", version="0", shape="deadbeef", text="x")

    found = validate([record], rubric, submissions, require_all_items=False)

    assert any("different shape" in problem for problem in found)


def test_a_shape_change_under_the_same_version_names_the_bump(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    record = Record("1001", "thesis", 9, evidence="p.1", version=rubric.version, shape="dead", text="x")

    found = validate([record], rubric, submissions, require_all_items=False)

    assert any("bump it" in problem for problem in found)


def test_a_wording_change_is_reported_but_not_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    shape, _ = item_stamps(rubric.item("thesis"))
    record = Record("1001", "thesis", 9, evidence="p.1", version="1", shape=shape, text="old")

    assert validate([record], rubric, submissions, require_all_items=False) == []
    assert any("wording moved" in line for line in drift([record], rubric))


def test_a_record_without_stamps_is_never_called_stale(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    record = Record("1001", "thesis", 9, evidence="p.1")

    assert validate([record], rubric, submissions, require_all_items=False) == []
    assert drift([record], rubric) == []


def test_an_unmapped_submission_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(write_ledger(tmp_path, [record("999", "thesis", 12)]))

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("is not a mapped submission" in problem for problem in found)


def test_a_missing_item_is_reported(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(write_ledger(tmp_path, [record("1001", "thesis", 12)]))

    found = validate(ledger, rubric, submissions)

    assert any("items not graded yet" in problem for problem in found)


def test_needs_human_needs_a_reason(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(
            tmp_path,
            [
                record(
                    "1001",
                    "thesis",
                    0,
                    status="needs_human",
                    evidence="",
                    rationale="",
                )
            ],
        )
    )

    found = validate(ledger, rubric, submissions, require_all_items=False)

    assert any("needs a rationale" in problem for problem in found)


def test_totals_count_needs_human_and_students_separately(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    ledger = read_ledger(
        write_ledger(
            tmp_path,
            [
                record("1001", "thesis", 12),
                record(
                    "1001",
                    "evidence",
                    0,
                    status="needs_human",
                    evidence="",
                    rationale="p.3 blank",
                ),
                record("1001", "citations", 2, evidence=""),
            ],
        )
    )

    rows = {row.submission.id: row for row in totals(ledger, rubric, submissions)}

    assert rows["1001"].scored_points == 14
    assert rows["1001"].needs_human == 1
    assert not rows["1001"].complete
    assert "2 submission(s), 3 student(s)" in summary_line(list(rows.values()), rubric)


def test_the_ledger_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "scores.jsonl"
    records = [
        Record("1001", "thesis", 9, evidence="p.1", rationale="ok"),
        Record("1001", "evidence", 4, evidence="p.1", parts=("e-secondary",)),
    ]

    append_ledger(path, records)
    read_back = read_ledger(path)

    assert read_back[0].points == 9
    assert read_back[0].submission == "1001"
    assert read_back[1].parts == ("e-secondary",)


def test_a_bad_line_names_its_number(tmp_path: Path) -> None:
    path = write(tmp_path, "scores.jsonl", '{"submission": "1"}\n')

    with pytest.raises(ScoringError, match="line 1"):
        read_ledger(path)


def test_an_unknown_field_is_refused(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "scores.jsonl",
        '{"submission": "1", "item": "thesis", "status": "scored", "points": 1, "pnoints": 2}\n',
    )

    with pytest.raises(ScoringError, match="unknown field") as error:
        read_ledger(path)

    assert "newer eyeliner" in str(error.value)
    assert "eyeliner.toml" in str(error.value)


def test_a_missing_ledger_is_empty_not_an_error(tmp_path: Path) -> None:
    assert read_ledger(tmp_path / "nope.jsonl") == []


def deduction_world(tmp_path: Path):
    make_assignment(
        tmp_path,
        rubric=DEDUCTION_RUBRIC,
        policy=POLICY.replace("total_points = 40", "total_points = 10"),
    )
    policy = load_policy(tmp_path)
    gradebook = load_gradebook(tmp_path / "roster/roster.csv")

    return (
        rubric_from_policy(policy),
        build_submissions(policy, gradebook, read_mapping(tmp_path / "roster/mapping.csv")),
    )


def test_a_named_band_must_match_the_score(tmp_path: Path) -> None:
    rubric, submissions = deduction_world(tmp_path)
    good = [Record("1001", "structure", 2, evidence="p.2", deduction="insufficient")]

    assert validate(good, rubric, submissions, require_all_items=False) == []

    bad = [Record("1001", "structure", 4, evidence="p.2", deduction="insufficient")]
    found = validate(bad, rubric, submissions, require_all_items=False)

    assert any("means 2 points, not 4" in problem for problem in found)


def test_an_unknown_band_is_refused(tmp_path: Path) -> None:
    rubric, submissions = deduction_world(tmp_path)
    crooked = [Record("1001", "structure", 2, evidence="p.2", deduction="vibes")]

    found = validate(crooked, rubric, submissions, require_all_items=False)

    assert any("no band 'vibes'" in problem for problem in found)


def test_a_band_on_an_item_without_bands_is_refused(tmp_path: Path) -> None:
    rubric, submissions = context(tmp_path)
    confused = [Record("1001", "thesis", 9, evidence="p.1", deduction="insufficient")]

    found = validate(confused, rubric, submissions, require_all_items=False)

    assert any("has none" in problem for problem in found)
