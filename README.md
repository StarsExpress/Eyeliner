<p align="center">
  <img src="assets/logo.png" alt="Eyeliner" width="120">
</p>

<h1 align="center">Eyeliner: PDF Autograder Guide</h1>

<p align="center">
  <a href="dsh/README.md"><img src="https://img.shields.io/badge/DeepSeek%20Harness-plugin-5364F0?logo=deepseek&logoColor=white&labelColor=1F2328" alt="DeepSeek Harness plugin"></a>
  <a href="#install"><img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=claude&logoColor=white&labelColor=1F2328" alt="Claude Code plugin"></a>
  <a href="#grading-protocol"><img src="https://img.shields.io/badge/AGENTS.md-supported-2EA043" alt="AGENTS.md supported"></a>
  <a href="https://github.com/StarsExpress/Eyeliner/actions/workflows/ci.yml"><img src="https://github.com/StarsExpress/Eyeliner/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-3776AB" alt="Python 3.10 to 3.13"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2EA043" alt="License: MIT"></a>
  <a href="https://github.com/StarsExpress/Eyeliner/releases"><img src="https://img.shields.io/badge/version-0.13.0-blue" alt="Version 0.13.0"></a>
</p>

<!-- The version badge moves with src/eyeliner/__init__.py's __version__. -->

> [!TIP]
> **First time here?** [QUICKSTART.md](docs/QUICKSTART.md) is the one-page version for a grader:
> install, check the folder, let the agent map and grade, then export. Come back to this page when you
> need to know *why* something is refused.

## Contents

- [What is Eyeliner](#what-is-eyeliner)
- [How a grading folder is laid out](#how-a-grading-folder-is-laid-out)
- [Principles](#principles)
- [Status](#status)
- [Install](#install)
- [Use](#use)
- [Rubric](#rubric)
- [Grading protocol](#grading-protocol)
- [Gradebook](#gradebook)
- [Develop](#develop)
- [Known limits](#known-limits)
- [Docs](#docs)

## What is Eyeliner

An eyeliner is drawn by hand, one stroke at a time, along a line that is already there. It is the
first thing a reader sees, and a wobbly line is obvious. This repo is that layer for a written
assignment: **the rubric is the line, each stroke is one item's score with its evidence, and the
ledger is where a wobbly grade shows up before it reaches the gradebook.**

It covers the half a person grades with a pen: the scanned PDFs a class hands in, whatever they are
worth (40 points for an essay, 10 for a short response), and the Canvas gradebook a grader
downloaded. Pairs with [Primer](https://github.com/StarsExpress/Primer) v0.6.1 for the coding half.

## How a grading folder is laid out

The plugin is dropped into the folder a grader downloads. Everything it needs is around it:

```
grading-folder/
├── AGENTS.md               Protocol for an agent (start here).
├── README.md               Same story for a human.
├── .eyeliner/
│   ├── eyeliner.toml       How this assignment is graded.
│   ├── rubric.toml         What each point is for.
│   └── AGENTS.md           Protocol an agent follows (also written by `init`).
├── roster/
│   ├── roster.csv          Canvas export: every student, every column.
│   └── mapping.csv         Submission,login — the mapping, written once.
├── submissions/            One PDF per hand-in, named by its submission id.
│   ├── 1001.pdf            A group report: two students, one document.
│   └── 1002.pdf
└── grades/                 Output: grades.csv, the ledger, the reports.
```

> [!NOTE]
> The PDF name says nothing about who wrote it. The cover page does, and a grader reads it; that
> reading is recorded in `roster/mapping.csv`. One PDF may carry several students — a group report is graded
> once and every member gets the score. See [GRADEBOOK.md](docs/GRADEBOOK.md) for what lands in whose cell.

## Principles

> [!IMPORTANT]
> **A score the rubric can't express is refused, and a score without evidence is refused.** There is no
> "just this once" flag: the way to award an unusual score is to fix the rubric, not to bypass it.

1. **A score is never invented.** Every item says in advance which scores it allows — listed levels,
   a sum of checkpoints, a set of deduction bands, full-or-zero, or a step. The validator refuses
   anything else.
2. **Every score carries its evidence.** A record names the page or quotes the line it stands on. A
   score that cannot point at the work is `needs_human`, never a silent zero.
3. **A group is graded once.** The ledger is keyed by the hand-in, so two members of one group can
   never disagree about their shared score.
4. **The mapping is the only place a PDF meets a person.** It is checked before anything is scored:
   a PDF with no students, a student on two PDFs, a login that is not in the gradebook — all refused.
5. **Fail closed.** No policy, an unknown key, a rubric that does not add up, a missing gradebook, an
   ambiguous column name: each stops the run.
6. **The engine is shared; the rubric belongs to the assignment.** Modes and checks live here. Points,
   descriptors and groups live in `<assignment>/.eyeliner/rubric.toml`.
7. **The download is not the output.** `roster/roster.csv` is what came in; the filled table is
   `grades/grades.csv`, and nothing writes back over the roster.
8. **Leave the next grader room.** What is built, what is not, and why are written down, not implied.
9. **A score already in the roster is not silently replaced.** A submission the ledger has never seen
   keeps its cell and is named; a disagreement is refused, kept, or replaced only by an explicit
   `[gradebook] existing_conflict`.

## Status

Built: policy reader, rubric reader and validator (five item modes, including Gradescope-style
deduction bands), Canvas gradebook reader and column writer, submission mapping, ledger
reader/validator, `grade record` (validate one score before appending it), filled CSV export,
per-student grading reports, and the Canvas report sender (dry run by default; the real client has
not been run against a live Canvas instance), plus the Claude Code plugin under
[`plugin/`](plugin/README.md) (two skills and three commands).

Not built yet: PDF page splitting or OCR (an agent reads the scan with its own file tools), reading
the submitters off the cover page automatically, per-student adjustment inside a group, re-grading
after a rubric edit, and any similarity check between submissions.

<a id="install"></a>

## Install

Python 3.10 or newer. The engine and the agent plugin are separate: install the engine, then the
plugin for the agent you use (optional).

### The engine (required)

Install it pinned to a tag, so everyone grading a folder runs the same version:

```
pip install "git+https://github.com/StarsExpress/Eyeliner@v0.13.0"   # Or: pip install -e . from a checkout.
```

Put the pinned line in the grading folder's `requirements-dev.txt` so every grader gets the same
version. In that file the line is written
`eyeliner @ git+https://github.com/StarsExpress/Eyeliner@v0.13.0`.

> [!IMPORTANT]
> The tag must exist where `pip` fetches from, or the install fails with "no matching distribution".
> Publish it with the release (`git push origin v0.13.0`). This section is the only place that names
> the current tag; other docs point here.

When you release, change the tag here, `__version__` in
[`src/eyeliner/__init__.py`](src/eyeliner/__init__.py), `"version"` in
[`plugin/.claude-plugin/plugin.json`](plugin/.claude-plugin/plugin.json) and
[`dsh/package.json`](dsh/package.json), and each grading folder's `requirements-dev.txt`. Tag only
when behavior changes. What changed in each release, including the migrations a grader has to do, is
in [CHANGELOG.md](CHANGELOG.md).

On Python 3.10 `tomli` is installed automatically; on 3.11+ it is not needed.

> [!WARNING]
> Do not install from inside hooks. A hook that upgrades the engine mid-run makes two graders on the
> same assignment run two different rule sets.

### The Claude Code plugin (optional)

The repository is its own marketplace, with the plugin under [`plugin/`](plugin/README.md):

```bash
/plugin marketplace add StarsExpress/Eyeliner
/plugin install eyeliner@eyeliner
```

It adds the two skills and the `/eyeliner:*` commands. It does not install the engine.

### The DeepSeek Harness bundle (optional)

The bundle under [`dsh/`](dsh/README.md) registers the same two skills for every session. From a
checkout of this repository:

```bash
dsh plugin --profile web add ./dsh
```

The bundle is not published to npm; the command points at a checkout. It does not install the engine.

## Use

The full workflow, in the order it is run. These commands are the deterministic half; the half that
reads the scans and picks scores needs an agent — see [Talking to the agent](#talking-to-the-agent).

```
eyeliner init --total 40               # Policy + rubric scaffold at THIS assignment's total.
eyeliner rubric check                  # Rubric must add up before anyone grades.
eyeliner rubric show                   # Rubric as Markdown: what an agent reads.
eyeliner gradebook columns             # Every column in roster/roster.csv and its points possible.
eyeliner submissions check             # Every PDF mapped, every login real, who did not submit.
```

For each PDF, the agent reads it and records who is on it:

```
eyeliner gradebook find "Alice Zhang"          # Name on the PDF -> SIS Login ID.
eyeliner submissions map 1001 \
    --student alice --student bob              # A group report.
```

Then one score per item, for the hand-in rather than the person:

```
eyeliner grade record --submission 1001 --item structure --points 5 \
    --deduction partial --evidence "p.2" --rationale "Ordered, but no transitions between parts."
eyeliner grade record --submission 1001 --item evidence \
    --checkpoint e-secondary --evidence "p.2" --rationale "The secondary source is quoted."
eyeliner grade check                   # No unsupported score, no missing item.
eyeliner grade summary                 # One line per submission, with its members.
eyeliner grade status                  # What is left, and --json for a fan-out runner.
```

And out:

```
eyeliner report csv --column "Essay 1 Written"   # Writes grades/grades.csv
eyeliner report docs                             # grades/reports/<login>/grade_report.{md,json}
eyeliner canvas send --regenerate                # Dry run: who would receive which report.
eyeliner canvas send --regenerate --execute      # Really attach them on Canvas.
```

The gradebook carries the number; the grading report carries the reason. `report docs` writes one
Markdown page and one JSON record per student — the same ledger records the CSV was built from, so a
score and its justification cannot disagree. `canvas send` attaches them to each student's submission
as a comment; it never posts a grade.

> [!WARNING]
> `canvas send` requires `--regenerate` (rebuild from the ledger) or `--no-regenerate` (attach the
> files already in `grades/reports/`, for a post-processing step); there is no default.
> Adding `--execute` to `canvas send` posts to every student's submission. That is a decision for a human; the
> agent should stop at the dry run unless asked.

Exit codes: `0` clean, `1` the check ran and found a problem (an invalid rubric, an unmapped PDF, an
unsupported score, an unfinished submission), `2` the command could not start because the input is
wrong (no policy, a gradebook that is not a Canvas export, a column that does not exist), `3` is only
used by `canvas send` (could not run). Neither `1` nor `2` ever means clean.

## Rubric

One file per assignment: `<assignment>/.eyeliner/rubric.toml`. Five item modes, and nothing else:

```toml
[[items]]
id = "thesis"
group = "Essay"
title = "Thesis"
points = 12
mode = "levels"          # Exactly the scores listed below.
evidence = "page"

[[items.levels]]
points = 12
descriptor = "Clear, specific thesis that answers the prompt."
# ... 9, 6, 0
```

`checkpoints` makes an item the sum of its parts, `deductions` is the table of severity bands,
`binary` is full or zero, and `range` is a step. `group` makes `rubric show` print one section per question.

`eyeliner init` writes one grouped example: `Q1` with `q1-1` and `q1-2`, each a two-band deduction
table, adding up to the total you pass. Copy the pair for the rest, or append one at a time with
`eyeliner rubric add-item --from block.toml`, which writes only when the file still adds up.
`--template single` keeps the one-item scaffold for an assignment with a single gradable thing.

> [!NOTE]
> The total is per assignment. `rubric.total_points` is this assignment's number, and every command
> takes it from there — nothing in the engine assumes 40, 10 or any other value. The full format,
> including how to port a Gradescope manual rubric, is in [RUBRIC-FORMAT.md](docs/RUBRIC-FORMAT.md).

<a id="grading-protocol"></a>

## Grading protocol

The agent-facing contract is [GRADING-PROTOCOL.md](docs/GRADING-PROTOCOL.md); the operational version
an agent loads is [`plugin/skills/eyeliner-grading/SKILL.md`](plugin/skills/eyeliner-grading/SKILL.md).
In short: map each PDF to its students, then for each PDF read the scan, find the evidence first,
choose a score from the item's allowed set, and append it with `eyeliner grade record`.

> [!NOTE]
> A page you cannot read is a `needs_human` with a reason, never a zero. The difference between "did
> not do it" and "we could not read it" is the reason the status exists.

### Talking to the agent

The CLI never reads a PDF and never picks a score; that is the agent's half. Any agent will do —
ChatGPT, Claude, DeepSeek, Gemini, a desktop app, or a coding harness — because the folder explains
itself.

Give the agent **this folder** — open it, upload it, or grant it access — and say one sentence:

> Grade the submissions in `submissions/` against `.eyeliner/rubric.toml`.

That is the whole instruction. The agent starts from [`AGENTS.md`](AGENTS.md) — the full copy lives
at `.eyeliner/AGENTS.md`, and `eyeliner init` writes it there with a pointer at the folder root. It is
the protocol in the order it is run: check the rubric, map each cover page to a login, read `eyeliner
rubric show` for the scores each item allows, and write every score with `grade record`. `CLAUDE.md`
is the same pointer for Claude Code; a tool that reads neither file only needs to be told *"read
AGENTS.md first"*.

Useful variations:

> Grade only `1001`; it is the group of alice and bob.

> Continue from the ledger; do not re-grade what already has a score.

> Re-read `structure` for `1001`; I think the deduction band is wrong.

> [!NOTE]
> The plugins are optional. [`plugin/`](plugin/README.md) is the Claude Code one: it adds `/eyeliner:*`
> commands and loads the same protocol as a skill. [`dsh/`](dsh/README.md) is the DeepSeek Harness
> bundle with the same two skills. Every other agent just follows `AGENTS.md`; nothing above depends on
> either.

> [!IMPORTANT]
> The rubric the agent grades from is the rendered one (`rubric show`), not the assignment handout and
> not its memory. If the TOML and the handout disagree, the TOML wins and the handout is the bug —
> `grade record` will refuse any score the TOML does not allow.

## Gradebook

`roster/roster.csv` is the Canvas export, with its three header rows and the `Points Possible` row intact.
The engine reads it, picks exactly one column, writes each submission's total into every member's
cell of `grades/grades.csv`, and never touches `roster/roster.csv`. A column that does not
exist, is ambiguous, or is computed (`(read only)`) is refused with the candidates listed.

> [!IMPORTANT]
> An unfinished submission, or a PDF nobody is mapped to, stops the export before a single cell is
> written. A blank cell means "no score", not "zero" — the engine will not write a zero for work it
> never saw.

A roster can arrive with part of the column already scored. A submission with no ledger record whose
cell already holds a value is left alone and named; `grade check` does not wait for it, and
`report docs` and `canvas send` produce nothing for it. A cell that disagrees with the ledger is
refused by default, or kept/replaced when `[gradebook] existing_conflict` says so. See
[GRADEBOOK.md](docs/GRADEBOOK.md).

The number goes into the CSV; the reason goes to the student. `report docs` writes one grading report
per student and `canvas send` attaches it to their submission. A folder can replace the Markdown page
with `[report] template`; the JSON record and the scores stay the same. Both are described in
[GRADEBOOK.md](docs/GRADEBOOK.md) and [REPORTS.md](docs/REPORTS.md).

## Develop

```
pip install -e .
pip install -r requirements-dev.txt
pytest
```

The repository keeps two gates of its own, pinned to `contour v1.4.0` and `blusher v1.1.0` in
[`requirements-dev.txt`](requirements-dev.txt) and run by
[`.github/workflows/ci.yml`](.github/workflows/ci.yml):

```
contour check      # The commit, branch and pull-request policy in `.contour/policy.toml`.
blusher check .    # Formatting, style and naming, configured by [tool.blusher] in `pyproject.toml`.
```

`contour` is how a change lands: `main` is the trunk, a side branch is short-lived and named
`{type}/{slug}`, a commit is conventional, and a merge arrives through a pull request. `blusher` reads
`[tool.blusher]` from `pyproject.toml`, where `tests/**` may skip the four rules that do not fit test
code — type hints, abbreviations (pytest's `tmp_path`), constants above functions, and statement
walls.

Formatting, style and naming belong to Blusher, not to a separate formatter: a line stops at 120
characters, a module starts with a docstring, and a branch (`elif` / `else` / `except` / `finally`)
has one blank line above it. There is no `black` configuration here, so an editor that formats on save
should read `[tool.blusher]` rather than apply a width of its own.

Contour needs Python 3.11 or newer; on 3.10 the tests and Blusher still run, and only `contour check`
is skipped.

The maintainer's pages are in [`runbook/`](runbook/README.md): the invariants, the commands and the
release steps. [`tools/gate/`](tools/gate/README.md) turns the three gates into two hooks — a fast
check after a write, and the full check on Stop — for Claude Code (`.claude/settings.json`) and for
DeepSeek Harness (`python3 tools/gate/install.py`).

Every student in the examples, fixtures and tests is invented. No real login, name, section or
Canvas id is written into this repo; that is why the examples use `alice`, `bob`, `carol` and `dave`.

## Known limits

> [!NOTE]
> The engine does not read PDFs. Page images, OCR and "who is on the cover page" are the agent's job;
> the engine's job is to refuse a score that is not evidence-backed and a mapping that is ambiguous.

- `needs_human` is counted and closes with `grade record --resolve`, but it is not routed: nothing
  assigns it to a person or tracks it to zero.
- A group has one score. Individual adjustments inside a group are not modelled.
- The engine never creates a column. Canvas imports match on the assignment id in the header, so the
  assignment must already exist in Canvas and be in the exported CSV.
- The Canvas sender has been exercised against a fake client in tests, not against a live Canvas instance.

## Docs

| Document | Read it when |
| --- | --- |
| [AGENTS.md](AGENTS.md) | You are the agent: the protocol, in the order it is run.|
| [QUICKSTART.md](docs/QUICKSTART.md) | You are grading, not maintaining: install, four commands, Canvas import, common errors. |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | You are changing how the pieces connect: diagrams of the folder, one run, the refusals, the modules. |
| [RUBRIC-FORMAT.md](docs/RUBRIC-FORMAT.md) | You are writing or changing a rubric: five modes, the checks, worked examples. |
| [GRADING-PROTOCOL.md](docs/GRADING-PROTOCOL.md) | You need the agent contract in prose: map, read, score, evidence, append, verify. |
| [GRADEBOOK.md](docs/GRADEBOOK.md) | You are filling the CSV: column rules, what lands in whose cell. |
| [REPORTS.md](docs/REPORTS.md) | You are sending reports: what a student receives, and the Canvas attachment rules. |
| [POLICY.md](docs/POLICY.md) | You are editing `.eyeliner/eyeliner.toml`: every key, with its default. |
| [DECISIONS.md](docs/DECISIONS.md) | Something looks odd and you are about to change it: why it is that way, and what was rejected. |
| [plugin/README.md](plugin/README.md) | You are installing the Claude Code plugin or changing a skill/command. |
