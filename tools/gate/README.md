# gate

This repository's own gate, as two hooks: a fast check after a write, and the full check on Stop.

It is not the product. `src/eyeliner/` grades a folder of PDFs; this folder checks *this checkout* and
is development tooling only. The wheel does not carry it.

| File | Tracked? | What it is |
|---|---|---|
| `gate.py` | yes | the decision engine: run the gates, block once per distinct failure, warn, cap, forget on clean |
| `hooks.json` | yes | the two events, addressed through `${CLAUDE_PROJECT_DIR}` so the file is portable |
| `package.json` | yes | the DeepSeek Harness bundle manifest, pinning the bridge at `0.2.2-rc.5` |
| `install.py` | yes | writes the machine-specific `cordis.patch.yml` |
| `README.md` | yes | this page |
| `cordis.patch.yml` | no | generated and git-ignored: the profile row, which holds absolute paths |

## The two events

- **`PostToolUse` (`write|edit`) → `gate.py --mark`.** Runs `blusher check .` only. A failure is posted
  as `hookSpecificOutput.additionalContext`; it never blocks, because stopping an agent mid-write
  strands work it can still finish in the next step.
- **`Stop` → `gate.py`.** Runs all three gates. A new failure blocks the stop with the tail of the
  output; the second stop on the same failure only warns, and five blocks since the last clean stop is
  the cap, so a file the agent cannot fix costs a warning rather than a trapped session.

## Install

Claude Code reads the hooks from `.claude/settings.json`, which is committed and points at this
folder through `${CLAUDE_PROJECT_DIR}`. Nothing to install; open the repository.

DeepSeek Harness loads them as a bundle, which needs the generated profile row:

```
python3 tools/gate/install.py
dsh plugin --profile web add ./tools/gate
```
