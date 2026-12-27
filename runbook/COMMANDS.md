# Commands

> **Load when:** you are about to run something rather than change something.

| Command | Why this one |
|---|---|
| `python -m pytest -q` | the suite |
| `eyeliner rubric add-item --from block.toml` | appends one item, and writes only if the whole file still validates |
| `eyeliner grade record ... --resolve` | closes a `needs_human` by superseding its record, keeping the history |
| `eyeliner grade status [--json]` | what is still open, in the shape a fan-out runner wants |
| `contour check` | the policy file parses and its values are legal |
| `contour check --branch <name>` | before pushing a branch |
| `contour check --message <file> --as commit` | before committing, when the message was written by hand |
| `blusher check .` | formatting, style and naming |
| `blusher check src/eyeliner/cli.py` | one file, while fixing a finding |
| `python3 tools/gate/gate.py --root .` | all three, the way the hook runs them |
| `python3 tools/gate/install.py` | generate the DeepSeek Harness profile row for this checkout |

## Releasing

1. Bump the version in five places: `src/eyeliner/__init__.py`, `plugin/.claude-plugin/plugin.json`,
   `dsh/package.json`, the `pip install "git+…@vX.Y.Z"` line in `README.md`, and the two install
   lines in `docs/QUICKSTART.md`. Also bump `eyeliner @ git+…` in each grading folder's
   `requirements-dev.txt`, so every grader on an assignment keeps the same version.
2. Add the `CHANGELOG.md` entry. A version is tagged only when behavior changes, and the entry names
   what changed, including the migrations a grader has to do.
3. Run the three gates.
4. Land through a pull request, then tag `vX.Y.Z` on the merged commit — never before.

The install section of `README.md` is the only place that names the current tag; other pages point at
it.

## The gate's two modes

```
python3 tools/gate/gate.py --mark   # after a write: prints a failure, never blocks
python3 tools/gate/gate.py          # on Stop: blocks once per distinct failure, then warns
```

`EYELINER_GATE_STATE_DIR` moves the per-session state files out of the temporary directory. A gate
that cannot run (no `contour` or `blusher` installed) warns instead of blocking, because a missing
tool is not a finding.
