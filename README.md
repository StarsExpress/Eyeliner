<p align="center">
  <img src="assets/logo.png" alt="Eyeliner" width="120">
</p>

<h1 align="center">Eyeliner: PDF Autograder Guide</h1>

<p align="center">
  <a href="dsh/README.md"><img src="https://img.shields.io/badge/DeepSeek%20Harness-plugin-5364F0?logo=deepseek&logoColor=white&labelColor=1F2328" alt="DeepSeek Harness plugin"></a>
  <a href="plugin/README.md"><img src="https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=claude&logoColor=white&labelColor=1F2328" alt="Claude Code plugin"></a>
  <a href="#talking-to-the-agent"><img src="https://img.shields.io/badge/AGENTS.md-supported-2EA043" alt="AGENTS.md supported"></a>
  <a href="https://github.com/StarsExpress/Eyeliner/actions/workflows/ci.yml"><img src="https://github.com/StarsExpress/Eyeliner/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/StarsExpress/Eyeliner/releases"><img src="https://img.shields.io/github/v/tag/StarsExpress/Eyeliner" alt="Version"></a>
</p>

> [!TIP]
> **First time here?** [QUICKSTART.md](docs/QUICKSTART.md) is the one-page version for a grader:
> install, check the folder, let the agent map and grade, then export. The pages under `docs/` and
> `runbook/` say *why* something is refused; this page holds the shortest version.

## Contents

- [What is Eyeliner](#what-is-eyeliner)
- [How a grading folder is laid out](#how-a-grading-folder-is-laid-out)
- [Principles](#principles)
- [Status](#status)
- [Install](#install)
- [Use](#use)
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
downloaded. Pairs with [Primer](https://github.com/StarsExpress/Primer) for the coding half.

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
> reading is recorded in `roster/mapping.csv`. One PDF may carry several students — a group report is
> graded once and every member gets the score. See [GRADEBOOK.md](docs/GRADEBOOK.md) for what lands
> in whose cell.

## Principles

> [!IMPORTANT]
> **A score the rubric can't express is refused, and a score without evidence is refused.** There is no
> "just this once" flag: the way to award an unusual score is to fix the rubric, not to bypass it.

1. **A score is never invented.** Every item says in advance which scores it allows; the validator refuses anything else.
2. **Every score carries its evidence.** A record names the page or quotes the line it stands on; work nobody could read is `needs_human`, never a silent zero.
3. **A group is graded once.** The ledger is keyed by the hand-in, so members of one group cannot disagree about their shared score.
4. **The mapping is the only place a PDF meets a person.** It is checked before anything is scored, and an ambiguous name leaves that PDF unmapped; the export waits for it.
5. **Fail closed.** No policy, an unknown key, a rubric that does not add up, a missing gradebook, an ambiguous column name: each stops the run.
6. **The engine is shared; the rubric belongs to the assignment.** Modes and checks live here; points, descriptors and groups live in `<assignment>/.eyeliner/rubric.toml`.
7. **The download is not the output.** `roster/roster.csv` is what came in; the filled table is `grades/grades.csv`, and nothing writes back over the roster.
8. **Leave the next grader room.** What is built, what is not, and why are written down, not implied.
9. **A score already in the roster is not silently replaced.** A submission the ledger has never seen keeps its cell and is named; a disagreement is refused by default.

## Status

What is built, release by release, and the migrations a grader has to do, are in
[CHANGELOG.md](CHANGELOG.md). What is not built, and what was rejected, is in
[DECISIONS.md](docs/DECISIONS.md).

## Install

Python 3.10 or newer. The engine and the agent plugin are separate: install the engine, then the
plugin for the agent you use (optional).

### Required Engine

Install it pinned to a tag, so everyone grading a folder runs the same version:

```
pip install "git+https://github.com/StarsExpress/Eyeliner@v0.13.0"   # Or: pip install -e . from a checkout.
```

Put the pinned line in the grading folder's `requirements-dev.txt` so every grader gets the same
version. In that file the line is written
`eyeliner @ git+https://github.com/StarsExpress/Eyeliner@v0.13.0`.

> [!IMPORTANT]
> The tag must exist where `pip` fetches from, or the install fails with "no matching distribution".
> Publish it with the release (`git push origin v0.13.0`). This section and QUICKSTART are the only
> places that name the current tag; other docs point here.

On Python 3.10 `tomli` is installed automatically; on 3.11+ it is not needed.

> [!WARNING]
> Do not install from inside hooks. A hook that upgrades the engine mid-run makes two graders on the
> same assignment run two different rule sets.

### Optional Claude Code plugin

The repository is its own marketplace, with the plugin under [`plugin/`](plugin/README.md):

```bash
/plugin marketplace add StarsExpress/Eyeliner
/plugin install eyeliner@eyeliner
```

It adds the two skills and the `/eyeliner:*` commands. It does not install the engine.

### Optional DeepSeek Harness bundle

The bundle under [`dsh/`](dsh/README.md) registers the same two skills for every session. From a
checkout of this repository:

```bash
dsh plugin --profile web add ./dsh
```

The bundle is not published to npm; the command points at a checkout. It does not install the engine.

## Use

The full workflow is in [QUICKSTART.md](docs/QUICKSTART.md). The shortest flow:

```
eyeliner init --total 40               # Policy + rubric scaffold at THIS assignment's total.
eyeliner rubric check                  # Rubric must add up before anyone grades.
eyeliner gradebook columns             # Every column in roster/roster.csv and its points possible.
eyeliner submissions check             # Every PDF mapped, every login real, who did not submit.
eyeliner gradebook find "Alice Zhang"  # Name on the PDF -> SIS Login ID.
eyeliner submissions map 1001 --student alice --student bob   # A group report.
```

A fresh `init` leaves `[gradebook] column` and `[canvas] base_url` empty. Set the column as soon as
the scaffold exists, before anyone grades: without it, `grade status` and `grade check` treat work
already in the roster as unfinished, and an agent can re-grade it. A differing total then makes
`report csv` refuse, or replace the roster's score under `existing_conflict = "report"`. Without the
setting, pass `--column` to each roster command (`submissions check`, `grade check`, `grade status`,
`grade summary`, `report csv`, `report docs`, `canvas send`); `base_url` must be set before
`canvas send`.

The agent reads each scan and records one score per item, with its evidence:

```
eyeliner grade record --submission 1001 --item q1-1 --points 0 \
    --deduction missing --evidence "p.2" --rationale "The part is not in the hand-in."
eyeliner grade check                   # No unsupported score, no missing item.
```

`init` writes a scaffold with `q1-1` and `q1-2` under group `Q1`; the real items come from the
assignment's rubric. On the scaffold a `deductions` band names the score: `missing` on a 20-point
item means 0. What the flags allow is in [RUBRIC-FORMAT.md](docs/RUBRIC-FORMAT.md) and
[GRADING-PROTOCOL.md](docs/GRADING-PROTOCOL.md).

And out:

```
eyeliner report csv --column "Essay 1 Written"   # Writes grades/grades.csv
eyeliner canvas send --regenerate                # Dry run: who would receive which report.
```

`canvas send` attaches the reports to each student's submission as a comment; it never posts a grade.
Adding `--execute` posts to every submission — a decision for a human, and the agent stops at the
dry run unless asked.

<a id="talking-to-the-agent"></a>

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

> [!IMPORTANT]
> The rubric the agent grades from is the rendered one (`rubric show`), not the assignment handout and
> not its memory. If the TOML and the handout disagree, the TOML wins and the handout is the bug —
> `grade record` will refuse any score the TOML does not allow.

## Gradebook

`roster/roster.csv` is the Canvas export, with its three header rows and the `Points Possible` row
intact. The engine reads it, picks exactly one column, writes each submission's total into every
member's cell of `grades/grades.csv`, and never touches `roster/roster.csv`. A blank cell means "no
score", not "zero" — the engine will not write a zero for work it never saw.

The number goes into the CSV; the reason goes to the student. `report docs` writes one grading report
per student and `canvas send` attaches it to their submission. Column rules and what lands in whose
cell are in [GRADEBOOK.md](docs/GRADEBOOK.md); what a student receives is in
[REPORTS.md](docs/REPORTS.md).

## Develop

```
pip install -e .
pip install -r requirements-dev.txt
pytest
```

The repository keeps two gates of its own, run by
[`.github/workflows/ci.yml`](.github/workflows/ci.yml) alongside the tests:

```
contour check      # The commit, branch and pull-request policy in `.contour/policy.toml`.
blusher check .    # Formatting, style and naming, configured by [tool.blusher] in `pyproject.toml`.
```

The maintainer's pages are in [`runbook/`](runbook/README.md).

## Known limits

> [!NOTE]
> The engine does not read PDFs. Page images, OCR and "who is on the cover page" are the agent's job;
> the engine's job is to refuse a score that is not evidence-backed and a mapping that is ambiguous.

- `needs_human` is counted and closes with `grade record --resolve`, but it is not routed: nothing
  assigns it to a person or tracks it to zero.
- One writer at a time. Two agents appending to the ledger at once produced duplicate records, which
  `grade check` caught; take turns.
- A group has one score. Individual adjustments inside a group are not modelled.
- The engine never creates a column. Canvas imports match on the assignment id in the header, so the
  assignment must already exist in Canvas and be in the exported CSV.
- The Canvas sender has been exercised against a fake client in tests, not against a live Canvas
  instance.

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

License: [MIT](LICENSE).
