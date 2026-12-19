"""The runbook's shape: the task pages, and the two phases a plan moves through."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
RUNBOOK = REPO / "runbook"
PHASES = ("discussions", "next_steps")


def test_every_page_opens_with_a_load_when_line() -> None:
    pages = sorted(RUNBOOK.glob("*.md"))

    assert pages

    for page in pages:
        text = page.read_text(encoding="utf-8")

        assert text.startswith("# "), page.name
        assert "> **Load when:**" in text, page.name


@pytest.mark.parametrize("phase", PHASES)
def test_a_plan_file_opens_with_a_title_and_a_summary(phase: str) -> None:
    folder = RUNBOOK / phase

    assert folder.is_dir(), phase

    for page in sorted(folder.glob("*.md")):
        lines = page.read_text(encoding="utf-8").splitlines()

        assert lines[0].startswith("# "), page.name
        assert len(lines) >= 3, page.name
        assert lines[1].strip() == "", page.name
        assert lines[2].strip(), page.name
