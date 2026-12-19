"""The repository's own tooling: the gate's wiring and the runbook's shape."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def test_the_hooks_point_at_files_that_exist() -> None:
    for name in ("tools/gate/hooks.json", ".claude/settings.json"):
        hooks = json.loads((REPO / name).read_text(encoding="utf-8"))
        commands = [
            hook["command"]
            for groups in hooks["hooks"].values()
            for group in groups
            for hook in group["hooks"]
        ]

        assert commands, name

        for command in commands:
            match = re.search(r"\$\{CLAUDE_PROJECT_DIR\}/(\S+)", command)

            assert match, command
            assert (REPO / match.group(1)).is_file(), command


def test_the_bundle_manifest_names_the_generated_patch() -> None:
    manifest = json.loads((REPO / "tools/gate/package.json").read_text(encoding="utf-8"))

    assert manifest["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert "cordis.patch.yml" in manifest["files"]


def test_every_runbook_page_opens_with_a_load_when_line() -> None:
    pages = sorted((REPO / "runbook").glob("*.md"))

    assert pages

    for page in pages:
        text = page.read_text(encoding="utf-8")

        assert text.startswith("# "), page.name
        assert "> **Load when:**" in text, page.name


def test_the_version_agrees_in_every_place() -> None:
    init = (REPO / "src/eyeliner/__init__.py").read_text(encoding="utf-8")
    found = re.search(r'__version__ = "([^"]+)"', init)
    plugin = json.loads((REPO / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    readme = (REPO / "README.md").read_text(encoding="utf-8")

    assert found is not None
    version = found.group(1)

    assert plugin["version"] == version
    assert f'@v{version}"' in readme
