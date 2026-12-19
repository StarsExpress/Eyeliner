"""The repository gate: a fast check after a write, and the full check on Stop.

Dev-only. The wheel carries `src/eyeliner/` and nothing from `tools/`, `runbook/` or `.claude/`. This
file decides what a hook does with a failed gate: mid-turn it reports without blocking, on Stop it
blocks once per distinct failure and then warns, because a file the agent cannot fix must not trap the
session.

The bundle loads for every repository in the profile, so the hook acts only where the session sits
inside a checkout that carries `.contour/policy.toml` and `pyproject.toml`.

    python3 tools/gate/gate.py --mark     # after a write: report, never block
    python3 tools/gate/gate.py            # on Stop: block a real failure once
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

OPT_IN_FILES = (".contour/policy.toml", "pyproject.toml")
STATE_VARIABLE = "EYELINER_GATE_STATE_DIR"
MAXIMUM_BLOCKS = 5
MAXIMUM_OUTPUT_LINES = 12
NOT_INSTALLED = 127
FAST_TIMEOUT_SECONDS = 120
GATE_TIMEOUT_SECONDS = 900
FAST_COMMANDS = (("style", ["blusher", "check", "."]),)
GATE_COMMANDS = (
    ("policy", ["contour", "check"]),
    ("style", ["blusher", "check", "."]),
    ("tests", [sys.executable, "-m", "pytest", "-q"]),
)


def read_event() -> dict[str, Any]:
    """Read the JSON the hook runner sends on stdin; an empty or broken input gives an empty event."""
    try:
        event = json.load(sys.stdin)

    except (json.JSONDecodeError, OSError):
        return {}

    return event if isinstance(event, dict) else {}


def find_root(start: Path) -> Path | None:
    """The nearest ancestor that opted in, or None when this session is somewhere else."""
    directory = start.expanduser().resolve()

    for candidate in (directory, *directory.parents):
        if all((candidate / name).is_file() for name in OPT_IN_FILES):
            return candidate

    return None


def state_directory() -> Path:
    """Where the per-session files live; never inside the repository, whose status stays clean."""
    override = os.environ.get(STATE_VARIABLE, "").strip()

    if override:
        return Path(override).expanduser()

    return Path(tempfile.gettempdir()) / "eyeliner_gate"


def state_path(root: Path, session_id: str) -> Path:
    """The state file of one repository and one session."""
    root_key = hashlib.sha256(str(root).encode("utf-8")).hexdigest()[:16]
    session_key = re.sub(r"[^A-Za-z0-9_-]", "_", session_id or "unknown")[:64]

    return state_directory() / f"{root_key}-{session_key}.json"


def load_state(root: Path, session_id: str) -> dict[str, Any]:
    """The stored state, or an empty one when it is missing or unreadable."""
    try:
        payload = json.loads(state_path(root, session_id).read_text(encoding="utf-8"))

    except (OSError, json.JSONDecodeError):
        return {}

    return payload if isinstance(payload, dict) else {}


def store_state(root: Path, session_id: str, state: dict[str, Any]) -> None:
    """Save the state; a failed write only costs one repeated block."""
    path = state_path(root, session_id)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state), encoding="utf-8")

    except OSError:
        return


def forget_state(root: Path, session_id: str) -> None:
    """Forget this session, so the next failure counts as new."""
    try:
        state_path(root, session_id).unlink(missing_ok=True)

    except OSError:
        return


def run(name: str, command: list[str], root: Path, timeout: int) -> tuple[int, str]:
    """Run one gate command and return its exit code with its combined output."""
    try:
        completed = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    except subprocess.TimeoutExpired:
        return 1, f"{name}: did not finish within {timeout} seconds"

    except FileNotFoundError:
        return NOT_INSTALLED, f"{name}: {command[0]} is not installed"

    except OSError as error:
        return NOT_INSTALLED, f"{name}: could not start: {error}"

    output = "\n".join(part for part in (completed.stdout, completed.stderr) if part)

    return completed.returncode, output


def collect(
    commands: tuple[tuple[str, list[str]], ...], root: Path, timeout: int
) -> tuple[int, str]:
    """Run the commands in order and return the failures, or the tools that could not be run."""
    failures: list[str] = []
    missing: list[str] = []

    for name, command in commands:
        code, output = run(name, command, root, timeout)

        if code == NOT_INSTALLED:
            missing.append(output)

        elif code != 0:
            failures.append(output.strip() or f"{name}: exit {code}")

    if failures:
        return 1, "\n".join(failures)

    if missing:
        return NOT_INSTALLED, "\n".join(missing)

    return 0, ""


def signature(output: str) -> str:
    """A stable digest of what failed, so a different failure counts as a new one."""
    lines = [re.sub(r"\d+", "#", line.strip()) for line in output.splitlines() if line.strip()]

    return hashlib.sha256("\n".join(lines[:MAXIMUM_OUTPUT_LINES]).encode("utf-8")).hexdigest()


def tail(output: str) -> list[str]:
    """The last lines of the output, which is where the failing assertion lives."""
    lines = output.strip().splitlines()

    if len(lines) <= MAXIMUM_OUTPUT_LINES:
        return lines

    return ["...", *lines[-MAXIMUM_OUTPUT_LINES:]]


def report(root: Path, output: str, mode: str) -> str:
    """What the model or the user reads: the failure, then what the hook will do next."""
    headers = {
        "loop": f"The gate fails under {root}; fix this before going further.",
        "block": f"The gate fails under {root}.",
        "same": f"The gate still fails under {root} with the same failure; not blocking again.",
        "cap": (
            f"The gate has blocked {MAXIMUM_BLOCKS} times since the last clean stop and still fails "
            f"under {root}; not blocking again."
        ),
        "missing": f"The gate could not run under {root}.",
    }
    lines = [headers[mode], ""]
    lines.extend(tail(output))

    if mode in ("block", "same", "cap"):
        lines.extend(
            [
                "",
                "Fix these, then stop again. The gate blocks once per distinct failure, at most "
                f"{MAXIMUM_BLOCKS} times before a clean stop resets the count.",
            ]
        )

    return "\n".join(lines)


def decide(root: Path, session_id: str, code: int, output: str) -> dict[str, Any] | None:
    """One stop's decision: none when clean, a block for a new failure, a warning otherwise."""
    if code == 0:
        forget_state(root, session_id)

        return None

    if code == NOT_INSTALLED:
        return {"systemMessage": report(root, output, "missing")}

    state = load_state(root, session_id)
    digest = signature(output)
    blocks = int(state.get("blocks") or 0)

    if state.get("signature") == digest:
        return {"systemMessage": report(root, output, "same")}

    if blocks >= MAXIMUM_BLOCKS:
        return {"systemMessage": report(root, output, "cap")}

    state.update({"signature": digest, "blocks": blocks + 1, "root": str(root)})
    store_state(root, session_id, state)

    return {"decision": "block", "reason": report(root, output, "block")}


def parse_arguments(arguments: list[str] | None) -> argparse.Namespace:
    """The hook's two modes and the root a test may name."""
    parser = argparse.ArgumentParser(
        description="Run this repository's gates after a write, or block a stop while they fail."
    )
    parser.add_argument(
        "--mark",
        action="store_true",
        help="report the fast checks after a write and never block",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="the checkout to gate; default is the nearest opted-in ancestor of the session",
    )

    return parser.parse_args(arguments)


def main(arguments: list[str] | None = None) -> int:
    """Read the event, gate the checkout when there is one, and always exit 0."""
    options = parse_arguments(arguments)
    event = read_event()
    start = Path(str(event.get("cwd") or Path.cwd()))
    root = options.root or find_root(start)

    if root is None:
        return 0

    root = root.resolve()
    session_id = str(event.get("session_id") or "unknown")

    if options.mark:
        code, output = collect(FAST_COMMANDS, root, FAST_TIMEOUT_SECONDS)

        if code not in (0, NOT_INSTALLED):
            print(
                json.dumps(
                    {
                        "hookSpecificOutput": {
                            "hookEventName": "PostToolUse",
                            "additionalContext": report(root, output, "loop"),
                        }
                    }
                )
            )

        return 0

    code, output = collect(GATE_COMMANDS, root, GATE_TIMEOUT_SECONDS)
    decision = decide(root, session_id, code, output)

    if decision:
        print(json.dumps(decision))

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())

    except SystemExit:
        raise

    except Exception as error:  # A hook must never crash the session.
        print(json.dumps({"systemMessage": f"The Eyeliner gate crashed: {error}"}))
        raise SystemExit(0) from error
