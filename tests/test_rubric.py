"""The rubric reader, and every rule it enforces."""

from __future__ import annotations

from pathlib import Path

import pytest

from eyeliner.rubric import (
    RubricError,
    load_rubric,
    parse_rubric,
    to_markdown,
)
from helpers import DEDUCTION_RUBRIC, RUBRIC, make_assignment


def load(tmp_path: Path, text: str = RUBRIC):
    (tmp_path / "rubric.toml").write_text(text, encoding="utf-8")

    return load_rubric(tmp_path / "rubric.toml")


def test_reads_the_rubric(tmp_path: Path) -> None:
    rubric = load(tmp_path)

    assert rubric.id == "essay-1"
    assert rubric.total_points == 40
    assert [item.id for item in rubric.items] == [
        "thesis",
        "evidence",
        "structure",
        "style",
        "citations",
    ]


def test_levels_are_enumerated(tmp_path: Path) -> None:
    item = load(tmp_path).item("thesis")

    assert item.allowed_points() == (12, 9, 6, 0)
    assert item.allows(9)
    assert not item.allows(11)


def test_checkpoint_sums_are_enumerated(tmp_path: Path) -> None:
    item = load(tmp_path).item("evidence")

    assert item.allowed_points() == (12, 9, 8, 7, 5, 4, 3, 0)
    assert item.allows(5)
    assert not item.allows(6)


def test_binary_allows_full_or_zero(tmp_path: Path) -> None:
    item = load(tmp_path).item("citations")

    assert item.allowed_points() == (2, 0)
    assert not item.allows(1)


def test_range_allows_steps(tmp_path: Path) -> None:
    item = load(tmp_path).item("style")

    assert item.allowed_points() is None
    assert item.allows(0)
    assert item.allows(4)
    assert not item.allows(5)
    assert not item.allows(2.5)


def test_items_must_add_up(tmp_path: Path) -> None:
    text = RUBRIC.replace("total_points = 40", "total_points = 45")

    with pytest.raises(RubricError, match="add up to 40"):
        load(tmp_path, text)


def test_levels_need_a_full_credit_level(tmp_path: Path) -> None:
    text = RUBRIC.replace('''[[items.levels]]
points = 12
descriptor = "Clear, specific thesis that answers the prompt."

[[items.levels]]
points = 9''', '''[[items.levels]]
points = 9''')

    with pytest.raises(RubricError, match="no level worth the full"):
        load(tmp_path, text)


def test_duplicate_item_ids_are_refused(tmp_path: Path) -> None:
    text = RUBRIC.replace('id = "evidence"', 'id = "thesis"')

    with pytest.raises(RubricError, match="duplicate item id"):
        load(tmp_path, text)


def test_checkpoints_must_cover_the_item(tmp_path: Path) -> None:
    text = RUBRIC.replace('''[[items.checkpoints]]
id = "e-analysis"
points = 3''', '''[[items.checkpoints]]
id = "e-analysis"
points = 2''')

    with pytest.raises(RubricError, match="add up to 11"):
        load(tmp_path, text)


def test_levels_on_a_binary_item_are_refused(tmp_path: Path) -> None:
    text = RUBRIC.replace(
        '''[[items]]
id = "citations"
title = "Citations"
points = 2
mode = "binary"
evidence = "none"
''',
        '''[[items]]
id = "citations"
title = "Citations"
points = 2
mode = "binary"
evidence = "none"

[[items.levels]]
points = 2
descriptor = "x"
''',
    )

    with pytest.raises(RubricError, match="only for mode"):
        load(tmp_path, text)


def test_unknown_key_is_refused(tmp_path: Path) -> None:
    text = RUBRIC.replace("mode = \"levels\"", "mode = \"levels\"\ndesciptor = \"typo\"")

    with pytest.raises(RubricError, match="unknown key"):
        load(tmp_path, text)


def test_a_zero_point_item_is_refused(tmp_path: Path) -> None:
    text = RUBRIC.replace(
        '''id = "citations"
title = "Citations"
points = 2''',
        '''id = "citations"
title = "Citations"
points = 0''',
    ).replace("total_points = 40", "total_points = 38")

    with pytest.raises(RubricError, match="more than 0"):
        load(tmp_path, text)


def test_markdown_names_every_level(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path))

    assert "# Essay 1 — Written" in text
    assert "`evidence`" in text
    assert "Clear, specific thesis that answers the prompt." in text
    assert "| 0 | Missing. |" in text


def test_markdown_for_one_item(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path), "citations")

    assert "Citations" in text
    assert "Thesis" not in text


def test_unknown_item_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(RubricError, match="no rubric item"):
        to_markdown(load(tmp_path), "nope")


def test_policy_points_must_match_the_rubric(tmp_path: Path) -> None:
    make_assignment(tmp_path)
    from eyeliner.cli import _context

    assert _context(tmp_path) is not None

    policy = tmp_path / ".eyeliner/eyeliner.toml"
    policy.write_text(
        policy.read_text().replace("total_points = 40", "total_points = 50"), encoding="utf-8"
    )

    assert _context(tmp_path) is None


def test_parse_rubric_accepts_a_plain_dict() -> None:
    data = {
        "rubric": {"id": "x", "title": "X", "total_points": 1},
        "items": [{"id": "one", "title": "One", "points": 1, "mode": "binary"}],
    }

    rubric = parse_rubric(data, Path("inline.toml"))

    assert rubric.total_points == 1


def test_deductions_turn_into_awarded_scores(tmp_path: Path) -> None:
    item = load(tmp_path, DEDUCTION_RUBRIC).item("structure")

    assert item.allowed_points() == (10, 8, 5, 2, 0)
    assert item.allows(8)
    assert not item.allows(9)


def test_deductions_can_be_named(tmp_path: Path) -> None:
    item = load(tmp_path, DEDUCTION_RUBRIC).item("structure")

    assert item.deduction("insufficient").points == 8
    assert item.has_deduction("partial")
    assert not item.has_deduction("nope")


def test_combine_adds_bands_up(tmp_path: Path) -> None:
    text = DEDUCTION_RUBRIC.replace(
        'mode = "deductions"', 'mode = "deductions"\ncombine = true'
    )
    item = load(tmp_path, text).item("structure")

    assert item.allowed_points() == (10, 8, 5, 3, 2, 0)


def test_two_bands_with_the_same_amount_are_refused(tmp_path: Path) -> None:
    text = DEDUCTION_RUBRIC.replace(
        'id = "mostly-correct"\npoints = 2', 'id = "mostly-correct"\npoints = 8'
    )

    with pytest.raises(RubricError, match="deduction amount"):
        load(tmp_path, text)


def test_a_band_cannot_take_more_than_the_item(tmp_path: Path) -> None:
    text = DEDUCTION_RUBRIC.replace('id = "missing"\npoints = 10', 'id = "missing"\npoints = 15')

    with pytest.raises(RubricError, match="cannot take more"):
        load(tmp_path, text)


def test_a_single_band_is_not_a_table(tmp_path: Path) -> None:
    text = """
[rubric]
id = "structure-only"
title = "Structure only"
total_points = 10

[[items]]
id = "structure"
title = "Structure"
points = 10
mode = "deductions"

[[items.deductions]]
id = "missing"
points = 10
descriptor = "Missing."
"""

    with pytest.raises(RubricError, match="at least two bands"):
        load(tmp_path, text)


def test_deductions_are_refused_on_a_levels_item(tmp_path: Path) -> None:
    text = DEDUCTION_RUBRIC.replace('mode = "deductions"', 'mode = "levels"')

    with pytest.raises(RubricError, match="only for mode"):
        load(tmp_path, text)


def test_markdown_renders_the_band_table(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path, DEDUCTION_RUBRIC))

    assert "| -8 | 2 | Insufficient analysis. |" in text
    assert "Pick the one band that fits" in text


GROUPED = """
[rubric]
id = "midterm"
title = "Midterm"
total_points = 20

[[items]]
id = "q1-1"
group = "Q1"
title = "Q1.1"
points = 10
mode = "binary"

[[items]]
id = "q2-1"
group = "Q2"
title = "Q2.1"
points = 5
mode = "binary"

[[items]]
id = "q2-2"
group = "Q2"
title = "Q2.2"
points = 5
mode = "binary"
"""


def test_groups_become_sections(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path, GROUPED))

    assert "\n## Q1\n" in text
    assert "\n### 1. Q1.1 — 10 points" in text
    assert "\n## Q2\n" in text
    assert "\n### 1. Q2.1 — 5 points" in text
    assert "\n### 2. Q2.2 — 5 points" in text


def test_a_rubric_without_groups_stays_flat(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path))

    assert "\n## 1. Thesis — 12 points" in text
    assert "\n### " not in text


def test_one_item_of_a_group_keeps_its_heading(tmp_path: Path) -> None:
    text = to_markdown(load(tmp_path, GROUPED), "q2-2")

    assert "## Q2" in text
    assert "Q1.1" not in text
    assert "### 1. Q2.2" in text
