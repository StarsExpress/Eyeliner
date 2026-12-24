# AGENTS.md — grading this folder

You are grading scanned or handwritten submissions for one written assignment. Everything you need is in this
folder; nothing needs to be installed on the agent side. Read this page once, then work the loop.

This file is written for any agent — ChatGPT, Claude, DeepSeek, Gemini, a desktop app, a coding
harness, or a script with a model behind it. If your tool auto-reads `AGENTS.md` or `CLAUDE.md`, it
will find this on its own. If not, the human will point you here.

## What is in the folder

| path | what it is |
| --- | --- |
| `roster/roster.csv` | the Canvas export: every student, every column. Never edit it. |
| `submissions/*.pdf` | one hand-in per file, named by submission id. One file may belong to several students. |
| `roster/mapping.csv` | `submission,login` — which students are on which PDF. You write it as you read cover pages. |
| `.eyeliner/rubric.toml` | the rubric: what each point is for and which scores exist. |
| `.eyeliner/eyeliner.toml` | this assignment's settings (column, paths, strictness). |
| `grades/` | output: the ledger, one report per student, the filled copy. |
| `docs/` | the long version of everything below, when something is refused. |

## The rubric is the only source of scores

Run this first and keep its output in view:

```
eyeliner rubric show
```

It prints every item with **exactly the scores that item allows** — listed levels, sums of
checkpoints, deduction bands, full-or-zero, or a step. A score comes from that table. It never comes
from the assignment handout, from the student's name, or from your own sense of what a score "should"
be.

If `eyeliner rubric check` fails, stop: the rubric does not add up, and every grade would inherit
the mistake.

## Reading the scan

You are the only thing that opens the PDF. Before the first score, open one submission and answer
two questions: who is named on page 1, and how many pages the file has. If you cannot answer both,
say so and stop — a score written without seeing the page is a guess, and no command can catch it.

Evidence cites the PDF's own page index: the cover is page 1, whatever number is printed on it.
When the printed number differs, cite the file's index and mention the other — `p.3 (printed 2)`.

## The loop

1. **Check the folder.** `eyeliner rubric check` must pass; `eyeliner submissions check` lists
   PDFs nobody is mapped to and students who did not submit. When the folder does not set
   `[gradebook] column`, add `--column "<the column>"` to `submissions check`, `grade check` and
   `grade status`, so a score already in the roster is recognized.
2. **Map each PDF.** Read page 1 and note every submitter's name. Then, for each name:
   `eyeliner gradebook find "<name>"`. If it returns more than one student, never pick one: leave
   that PDF unmapped and go on to the next, so one doubtful cover page does not stall the run. Record
   the whole group at once:
   `eyeliner submissions map <submission> --student <login> [--student <login> ...]`.
   `submissions check` and `grade status` keep naming whatever is left unmapped, and the export waits
   for it, so nothing is forgotten by moving on.
3. **Grade one PDF at a time.** For each rubric item: find the evidence on the page first, then pick a
   score the item allows, then write it:
   `eyeliner grade record --submission <id> --item <id> --points <n> --evidence "<page or quote>" --rationale "<one sentence>"`.
   A `deductions` item also takes `--deduction <band>`, repeated on a `combine = true` item. A
   `checkpoints` item takes `--checkpoint <id>` for each part earned; the score may be omitted and is
   summed from them.
4. **Finish.** `eyeliner grade check` must exit 0; `eyeliner grade summary` shows the totals and
   each submission's members.
   `eyeliner grade status` lists what is still open — the items with no record, and the ones
   waiting on a person — and a resumed run starts there. A submission it calls `preexisting` is not
   open: the roster already holds a score and the ledger has no record, so leave it alone; the export
   keeps that cell and names it.
5. **Export.** `eyeliner report csv --column "<the column>"` writes the filled gradebook;
   `eyeliner report docs` (same `--column` when the policy names none) writes one report per student;
   `eyeliner canvas send --regenerate` is a dry run that shows who would receive which report.
   `canvas send` has no default: `--regenerate` rebuilds the reports, `--no-regenerate` attaches the
   files already on disk. Use the second only when a person says they post-processed them.

## Hard rules

- Never write a score the item does not allow; never average two levels.
- Never write a zero for a page you could not read. Use `--status needs_human` with a reason that tells
  a human exactly what to open.
- A `needs_human` stays a question until a human answers it; close it with `grade record --resolve`,
  never by rewriting the ledger.
- Run `grade adjust` only on a person's instruction given in this session; put their name in
  `--grader`, their words in `--reason`, and never use it to correct your own scoring (that is
  `--resolve`).
- When the rubric changes under scores already written, `grade check` names them. A changed shape is
  re-scored or confirmed with `--resolve` / `--confirm`; a changed wording is confirmed.
- Never guess a student when a name matches more than one person.
- Never edit `grades/scores.jsonl` or `roster/mapping.csv` by hand instead of using the commands.
- Never grade one submission by comparing it to another.
- Never add `--execute` to `canvas send` unless the human asked for it.
- Never attach reports to Canvas before `grade check` is clean.

## When something is missing

`eyeliner: command not found` means the CLI is not installed in this environment. Tell the human;
the install line is in `README.md`. Do not reimplement the rules by hand — the engine is the thing
that refuses an unsupported score, and that protection disappears if you bypass it.

`no submissions folder` or `no roster/roster.csv` means the human has not finished setting up the folder.
Say what is missing instead of inventing it.

## The longer version

- `docs/GRADING-PROTOCOL.md` — why the loop is shaped this way, and what a record contains.
- `docs/RUBRIC-FORMAT.md` — the five item modes and the rules each is checked by.
- `docs/GRADEBOOK.md` — how a column is chosen and what lands in whose cell.
- `docs/REPORTS.md` — what a student receives.
- `docs/DECISIONS.md` — why a rule exists, what looks wrong but is intentional, and what was already
  rejected. Read it before "fixing" something odd.

When this file and a document disagree, this file and `.eyeliner/rubric.toml` win.
