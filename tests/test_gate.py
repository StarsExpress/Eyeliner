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


def test_the_version_agrees_in_every_place() -> None:
    init = (REPO / "src/eyeliner/__init__.py").read_text(encoding="utf-8")
    found = re.search(r'__version__ = "([^"]+)"', init)
    plugin = json.loads((REPO / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    bundle = json.loads((REPO / "dsh/package.json").read_text(encoding="utf-8"))

    assert found is not None
    version = found.group(1)

    assert plugin["version"] == version
    assert bundle["version"] == version

    # Every three-part version string on the two install pages must name this release, with or
    # without the tag's "v" prefix: the install lines, the requirements-dev example, the publish
    # line, and prose such as "# prints 0.13.0". The breadth is the point: these pages are copied
    # into grading folders, so a dependency's version or any other stray number fails the suite.
    pattern = re.compile(r"v?\d+\.\d+\.\d+")
    # The README carries two Eyeliner pins (the pip install line and the requirements-dev example)
    # and QUICKSTART carries two (its two install commands); every one of them ends in the exact
    # tag, v included, so no reference can stand in for another.
    ref = r"git\+https://github\.com/StarsExpress/Eyeliner@[^\"\s`]*"
    pip_line = f'pip install "git+https://github.com/StarsExpress/Eyeliner@v{version}"'
    dev_pin = f"eyeliner @ git+https://github.com/StarsExpress/Eyeliner@v{version}"

    readme = (REPO / "README.md").read_text(encoding="utf-8")
    quickstart = (REPO / "docs/QUICKSTART.md").read_text(encoding="utf-8")

    for name, page in (("README.md", readme), ("docs/QUICKSTART.md", quickstart)):
        named = pattern.findall(page)
        pinned = re.findall(ref, page)

        assert named, name
        assert all(v in (version, f"v{version}") for v in named), (name, named)
        assert len(pinned) == 2, (name, pinned)
        assert all(p.endswith(f"@v{version}") for p in pinned), (name, pinned)
        assert pip_line in page, name

    assert dev_pin in readme


def test_the_marketplace_points_at_the_shipped_plugin() -> None:
    marketplace = json.loads(
        (REPO / ".claude-plugin/marketplace.json").read_text(encoding="utf-8")
    )

    assert marketplace["name"] == "eyeliner"
    assert marketplace["owner"]["name"] == "StarsExpress"
    assert [plugin["name"] for plugin in marketplace["plugins"]] == ["eyeliner"]

    source = Path(marketplace["plugins"][0]["source"])

    assert not source.is_absolute()
    assert ".." not in source.parts
    assert (REPO / source / "commands").is_dir()
    assert (REPO / source / "skills").is_dir()

    manifest = json.loads(
        (REPO / source / ".claude-plugin/plugin.json").read_text(encoding="utf-8")
    )

    assert manifest["name"] == marketplace["plugins"][0]["name"]

    readme = (REPO / "README.md").read_text(encoding="utf-8")
    plugin_readme = (REPO / "plugin/README.md").read_text(encoding="utf-8")

    assert "/plugin marketplace add StarsExpress/Eyeliner" in readme
    assert "/plugin install eyeliner@eyeliner" in readme
    assert "dsh plugin --profile web add ./dsh" in readme
    assert "/plugin marketplace add StarsExpress/Eyeliner" in plugin_readme


def test_the_dev_tools_are_pinned_to_the_same_release() -> None:
    requirements = (REPO / "requirements-dev.txt").read_text(encoding="utf-8")
    workflow = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    for repository in ("Contour", "Blusher"):
        pattern = rf"github\.com/StarsExpress/{repository}@(v[0-9][0-9.]*)"
        required = set(re.findall(pattern, requirements))
        checked = set(re.findall(pattern, workflow))

        assert required, repository
        assert required == checked, repository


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
