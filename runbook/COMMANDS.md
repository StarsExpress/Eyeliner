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
| `contour check --current --new` | before a push that answers review findings; this repository's CI runs plain `contour check`, so this stricter check is the agent's to run, not CI's |
| `contour check --message <file> --as commit` | before committing, when the message was written by hand |
| `blusher check .` | formatting, style and naming |
| `blusher check src/eyeliner/cli.py` | one file, while fixing a finding |
| `python3 tools/gate/gate.py --root .` | all three, the way the hook runs them |
| `python3 tools/gate/install.py` | generate the DeepSeek Harness profile row for this checkout |

## Releasing

1. Bump the version. `src/eyeliner/__init__.py` is the source of truth; mirror it in
   `plugin/.claude-plugin/plugin.json` and `dsh/package.json`. Then run
   `git grep -nE 'v?[0-9]+\.[0-9]+\.[0-9]+'` and replace only the hits that name the released tag:
   the install lines in `README.md` and `docs/QUICKSTART.md`, the `requirements-dev.txt` example in
   `README.md`, the publish line, the sentence beginning "If pip says it cannot find" in
   `docs/QUICKSTART.md`, and the `# prints` line — the pattern finds the last one without a `v`.
   Leave every other hit alone: `CHANGELOG.md` headings and its migration notes name past versions
   on purpose, as do minimum-version lines such as `>=0.13.0` — with one exception: the scaffold's
   `assignment.engine` in `src/eyeliner/templates/eyeliner.toml` is a minimum the engine enforces,
   and it names the release that wrote the policy, so bump it as this step's last hit: a grader
   pinned to an older tag then cannot open a folder from the new release. The pins in each grading
   folder's `requirements-dev.txt` are outside this repository, so `git grep` cannot find them:
   bump each assignment folder you manage by hand, or graders on it run two rule sets.
2. Add the `CHANGELOG.md` entry. A version is tagged only when behavior changes, and the entry names
   what changed, including the migrations a grader has to do.
3. Run the three gates.
4. Land through a pull request, then tag `vX.Y.Z` on the merged commit — never before.

The version lives in `__version__`; the README and QUICKSTART install lines and the grading folders'
pins repeat it, and step 1 keeps them in step. A page that wants to point at the release without an
install line links to the README's install section instead of writing its own copy.

## The gate's two modes

```
python3 tools/gate/gate.py --mark   # after a write: prints a failure, never blocks
python3 tools/gate/gate.py          # on Stop: blocks once per distinct failure, then warns
```

`EYELINER_GATE_STATE_DIR` moves the per-session state files out of the temporary directory. A gate
that cannot run (no `contour` or `blusher` installed) warns instead of blocking, because a missing
tool is not a finding.
