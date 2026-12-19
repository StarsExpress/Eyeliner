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
├── roster/mapping.csv             submission,login — written while reading cover pages
├── .eyeliner/              eyeliner.toml, rubric.toml, AGENTS.md
├── submissions/            one PDF per hand-in, named by its submission id
├── roster/
│   └── roster.csv          the Canvas export: three header rows, one assignment column
└── grades/
    ├── roster/roster.csv          the same table with that column filled
    ├── scores.jsonl        the ledger
    └── reports/<login>/    one grading report per student
```

`roster/roster.csv` carries the export's own headers — `Student,ID,SIS Login ID,Section`, then the
assignment column naming its Canvas id, then a `Points Possible` row — so the engine reads it exactly as
it reads today's `roster/roster.csv`. The worked example is `runbook/discussions/example_roster.csv`.

## What exists today

`init` writes `.eyeliner/{eyeliner.toml,rubric.toml,AGENTS.md}`, `roster/mapping.csv` and `AGENTS.md`. It
creates neither `submissions/` nor a `roster/` nor `grades/`. The policy still calls the input
`roster/roster.csv` at the root, and `report csv` writes `grades/grades.csv` beside it.

## Decisions

- **One folder per assignment.** Assignments differ in points, so nothing is shared at course level.
- **`init` builds the tree** and says what each directory is for, because the shipped example is the
  template a TA copies. It creates `submissions/`, `roster/` and `grades/` rather than refusing.
- **`roster/roster.csv` is a fixed name**, not "the one CSV in the folder".
- **`roster/roster.csv` may carry several assignment columns**; a run still writes exactly one of them,
  so the column stays required and stays the thing an operator picks.
- **No fallback** to 0.2.0's root `roster/roster.csv`: a folder built by 0.2.0 is re-laid out, not half-read.
- **`roster/mapping.csv` lives in `roster/`**, beside the roster it joins to.
- **`submissions/` does not nest.**
- The shipped example roster uses the same fake assignment as the rest of the repository.

## The work

1. `[gradebook] path` defaults to `roster/roster.csv`; `[submissions] mapping` to `roster/mapping.csv`;
   `[report] out` to `grades/grades.csv`.
2. `init` creates `submissions/`, `roster/` and `grades/`, writes `roster/mapping.csv`, and prints one
   line per directory saying what belongs in it.
3. `--in-place` and its `.bak` go: the output no longer sits on top of the input, so there is nothing to
   overwrite.
4. The documentation tree, `AGENTS.md` (with its template copy), the plugin text and the runbook move to
   the new paths.
5. A worked `examples/grading-folder/` ships with the fake roster, the fake mapping and a two-item
   rubric; `.gitignore` needs an exception for it, since `*.csv` is ignored everywhere.
6. The release becomes 0.3.0 with the migration in `CHANGELOG.md`.
