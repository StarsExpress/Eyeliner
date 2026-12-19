"""The repository's own tooling: the gate's wiring and the runbook's shape."""

from __future__ import annotations

import importlib.util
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


def load_gate():
    """The gate module, loaded by path because `tools/` is not an importable package."""
    path = REPO / "tools/gate/gate.py"
    spec = importlib.util.spec_from_file_location("eyeliner_gate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


def test_the_two_hook_configs_stay_identical() -> None:
    claude = json.loads((REPO / ".claude/settings.json").read_text(encoding="utf-8"))
    bundle = json.loads((REPO / "tools/gate/hooks.json").read_text(encoding="utf-8"))

    assert claude == bundle


def test_an_opted_in_checkout_is_found_from_a_subdirectory(tmp_path: Path) -> None:
    gate = load_gate()
    nested = tmp_path / "src" / "eyeliner"
    nested.mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text("", encoding="utf-8")

    assert gate.find_root(nested) is None

    (tmp_path / ".contour").mkdir()
    (tmp_path / ".contour/policy.toml").write_text("contour = 1\n", encoding="utf-8")

    assert gate.find_root(nested) == tmp_path.resolve()


def test_a_new_failure_blocks_once_then_warns(tmp_path: Path, monkeypatch) -> None:
    gate = load_gate()
    monkeypatch.setenv("EYELINER_GATE_STATE_DIR", str(tmp_path))
    root = tmp_path / "checkout"
    root.mkdir()

    blocked = gate.decide(root, "session", 1, "tests: one failed")

    assert blocked["decision"] == "block"
    assert "Fix these" in blocked["reason"]

    repeated = gate.decide(root, "session", 1, "tests: one failed")

    assert "systemMessage" in repeated
    assert "decision" not in repeated


def test_a_clean_stop_forgets_the_failure(tmp_path: Path, monkeypatch) -> None:
    gate = load_gate()
    monkeypatch.setenv("EYELINER_GATE_STATE_DIR", str(tmp_path))
    root = tmp_path / "checkout"
    root.mkdir()

    gate.decide(root, "session", 1, "tests: one failed")
    gate.decide(root, "session", 1, "tests: one failed")

    assert gate.decide(root, "session", 0, "") is None

    again = gate.decide(root, "session", 1, "tests: one failed")

    assert again["decision"] == "block"


def test_the_gate_stops_blocking_after_five(tmp_path: Path, monkeypatch) -> None:
    gate = load_gate()
    monkeypatch.setenv("EYELINER_GATE_STATE_DIR", str(tmp_path))
    root = tmp_path / "checkout"
    root.mkdir()
    words = ["alpha", "bravo", "charlie", "delta", "echo"]

    for word in words:
        assert gate.decide(root, "session", 1, f"tests: {word} failed")["decision"] == "block"

    capped = gate.decide(root, "session", 1, "tests: foxtrot failed")

    assert "systemMessage" in capped
    assert "blocked 5 times" in capped["systemMessage"]


def test_a_missing_tool_warns_instead_of_blocking(tmp_path: Path, monkeypatch) -> None:
    gate = load_gate()
    monkeypatch.setenv("EYELINER_GATE_STATE_DIR", str(tmp_path))
    root = tmp_path / "checkout"
    root.mkdir()

    warned = gate.decide(root, "session", gate.NOT_INSTALLED, "policy: contour is not installed")

    assert "systemMessage" in warned
    assert "could not run" in warned["systemMessage"]


def test_the_signature_ignores_line_numbers_and_columns() -> None:
    gate = load_gate()

    assert gate.signature("tests/test_cli.py:12:3: failed") == gate.signature(
        "tests/test_cli.py:44:9: failed"
    )
    assert gate.signature("one failure") != gate.signature("another failure")
