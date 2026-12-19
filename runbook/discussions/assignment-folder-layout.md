# Assignment folder layout

The exact tree a TA creates at an assignment's root, and which parts `init` checks or builds.

## Situation

`AGENTS.md` tells an agent what to run, and the rubric says what a score is, but neither says who put the
folder there. A TA assembles it by hand, and every command fails on a prerequisite the previous one
should have named.

## The tree

One folder per assignment (assignments differ in points, so nothing is shared at course level):

```
assignment/
├── AGENTS.md               the protocol pointer
├── mapping.csv             submission,login — written while reading cover pages
├── .eyeliner/              eyeliner.toml, rubric.toml, AGENTS.md
├── submissions/            one PDF per hand-in, named by its submission id
├── roster/
│   └── roster.csv          the Canvas export: three header rows, one assignment column
└── grades/
    ├── grades.csv          the same table with that column filled
    ├── scores.jsonl        the ledger
    └── reports/<login>/    one grading report per student
```

`roster/roster.csv` carries the export's own headers — `Student,ID,SIS Login ID,Section`, then the
assignment column naming its Canvas id, then a `Points Possible` row — so the engine reads it exactly as
it reads today's `grades.csv`. The worked example is `runbook/discussions/example_roster.csv`.

## What exists today

`init` writes `.eyeliner/{eyeliner.toml,rubric.toml,AGENTS.md}`, `mapping.csv` and `AGENTS.md`. It
creates neither `submissions/` nor a `roster/` nor `grades/`. The policy still calls the input
`grades.csv` at the root, and `report csv` writes `grades.filled.csv` beside it.

## Decisions so far

- **One folder per assignment.**
- `init` checks the root for `submissions/`, `roster/` and `grades/` rather than assuming them.
- `roster/roster.csv` is the input; `grades/grades.csv` is the output. The engine fills the roster's one
  assignment column; it does not create rows or columns.

## What that changes in the engine

1. `[gradebook] path` defaults to `roster/roster.csv` instead of `grades.csv`.
2. `[report] out` defaults to `grades/grades.csv` instead of `grades.filled.csv`.
3. `--in-place` and its `.bak` lose their meaning: the output no longer sits on top of the input, so
   there is nothing to overwrite. Either drop the flag or redefine it as "write into `roster/`", which
   nothing should do.
4. `grades/` now holds the ledger, the reports and the output, so one ignored directory covers all the
   student data.
5. A folder built by 0.2.0 has `grades.csv` at the root. A 0.3.0 engine either falls back to it or stops
   with a message pointing at the new path.

## Open questions

1. Does `init` **create** the three directories when they are missing, or **refuse** and tell the TA to
   make them? (Creating them means a fresh folder passes `init` but still has no roster.)
2. Is the input always `roster/roster.csv` by name, or "the one CSV in `roster/`"? The name in the tree
   says the first; the loader could accept the second and refuse on two.
3. Should a `roster.csv` with exactly one assignment column make that column the default, so a TA does
   not also have to set `gradebook.column`? Today the column is required.
4. Do we keep a fallback for a 0.2.0 folder whose input is `grades.csv` at the root?
5. The example roster's header is course-flavoured (`Assignment 3 Written (2680158)`, 55 points). If it
   ships as the example, should it become the same fake assignment the rest of the repo uses
   (`Essay 1 Written (1234568)`, 40 points)?
6. Does `submissions/` ever nest, and does `mapping.csv` stay at the root or move beside the PDFs?
