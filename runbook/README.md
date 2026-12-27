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

Blusher owns formatting, style and naming: a line stops at 120 characters, a module starts with a
docstring, and a branch (`elif` / `else` / `except` / `finally`) has one blank line above it. There is
no `black` configuration here, so an editor that formats on save should read `[tool.blusher]` in
`pyproject.toml` rather than apply a width of its own. Contour needs Python 3.11 or newer; on 3.10
the tests and Blusher still run, and only `contour check` is skipped.

## The Two Phases

Work moves in one direction, and a plan file exists only while its work does.

```text
discussions/<TOPIC>.md  ->  next_steps/<TOPIC>.md  ->  code + tests + runbook  ->  delete the file
    talk it through          the owner names it         the change lands            the owner confirms
```

- **Discuss first.** A `discussions/` file is one open topic: what is being weighed, what each option
  costs, and what the session leans toward. Nothing there is decided, so **never act on it**.
- **Decide, then move the file.** When the owner decides, `mv` the same file into `next_steps/`,
  keeping its name. What it records is now the work order.
- **Execute only what is named.** Work on the file in `next_steps/` the owner names, and nothing else.
  A session that finds two plausible plans asks; it does not pick.
- **Delete after the owner confirms.** When the owner says the work is done, delete the plan file in
  that same turn. Do not archive it, do not mark it done, do not leave a summary behind: a plan that
  survives its work is a lie about what is next.
- **Keep the plan current.** If a decision replaces earlier text, rewrite or delete that text in
  place. Revision notes stacked on top of old text are how a plan stops being true.

A file in either folder opens the same way, so the folder can be skimmed with `head -n 3`:

```text
line 1: # Title
line 2: (blank)
line 3: one-line summary: what it is and where it stands
```

`tests/test_runbook.py` fails the gate when a file in either folder breaks that shape.

## What Is In This Folder

| File | What it holds |
|---|---|
| `README.md` | this map, and the two-phase rule |
| `INVARIANTS.md` | the working rules, then the rules that must stay true and what enforces each |
| `COMMANDS.md` | every command worth running, with the reason it is the one to run |
| `discussions/` | the phase before a decision: one file per open topic, never acted on |
| `next_steps/` | the phase after it: one file per decided item, executed only when the owner names it |

## Keeping This Folder Healthy

- A rule that must stay true gets a row in `INVARIANTS.md`, and the enforcement column says what
  checks it or "none, by design" and why.
- A decision goes into `docs/DECISIONS.md`; how the pieces fit goes into `docs/ARCHITECTURE.md`.
- A behaviour change updates the page that disagrees with it, in the same change.
- `AGENTS.md` at the root is the **product** protocol: it ships into grading folders and stays
  byte-identical to `src/eyeliner/templates/AGENTS.md`. It is not the entry point for maintaining this
  repository; this folder is.
