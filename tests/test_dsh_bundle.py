"""The DeepSeek Harness bundle: its manifest, and the skill copies it carries."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BUNDLE = REPO / "dsh"
SKILLS = ("eyeliner-grading", "eyeliner-rubric")


def test_the_manifest_points_at_the_patch_row() -> None:
    manifest = json.loads((BUNDLE / "package.json").read_text(encoding="utf-8"))
    patch = BUNDLE / "cordis.patch.yml"

    assert manifest["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert patch.is_file()
    assert manifest["name"] in patch.read_text(encoding="utf-8")


def test_the_bundle_carries_a_copy_of_each_skill() -> None:
    for name in SKILLS:
        shipped = BUNDLE / "assets" / "skills" / name / "SKILL.md"
        source = REPO / "plugin" / "skills" / name / "SKILL.md"

        assert shipped.read_text(encoding="utf-8") == source.read_text(encoding="utf-8"), name
