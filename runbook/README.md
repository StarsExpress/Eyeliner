# Eyeliner runbook

> **Load when:** you are about to change this repository rather than grade with it; this page says
> which other page to read.

Task-scoped knowledge, read on demand, in the style the agent skills use: every page opens with the
situation that makes it worth loading, holds one topic, and is short enough to read in full.

`docs/` describes the product for the person using it. This folder describes the repository for the
person changing it. Nothing here restates the code: where a page and the code disagree, the code wins
and the page is wrong.

## Read This First, By Task

| If you are about to... | Read |
|---|---|
| Start any change, or check what "done" means | [INVARIANTS.md](INVARIANTS.md) |
| Run the gates, cut a release, or bump the version | [COMMANDS.md](COMMANDS.md) |
| Shape a commit, a branch or a pull request | [../.contour/FORMATS.md](../.contour/FORMATS.md) |
| Ask "why is it like this?" about the engine | [../docs/DECISIONS.md](../docs/DECISIONS.md) |
| Change how grading works | [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md) |

## The Three Gates

```
contour check        # the version-control policy in .contour/policy.toml
blusher check .      # formatting, style and naming, from [tool.blusher]
pytest -q            # the suite
```

`tools/gate/gate.py` runs the same three, and the hooks run it after a write and on Stop. A change is
done when all three pass and the page that describes it is updated in the same change.

## Keeping This Folder Healthy

- A rule that must stay true gets a row in `INVARIANTS.md`, and the enforcement column says what
  checks it or "none, by design" and why.
- A decision goes into `docs/DECISIONS.md`; how the pieces fit goes into `docs/ARCHITECTURE.md`.
- A behaviour change updates the page that disagrees with it, in the same change.
- `AGENTS.md` at the root is the **product** protocol: it ships into grading folders and stays
  byte-identical to `src/eyeliner/templates/AGENTS.md`. It is not the entry point for maintaining this
  repository; this folder is.
