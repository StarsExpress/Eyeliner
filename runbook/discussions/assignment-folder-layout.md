# Assignment folder layout

The exact tree a TA creates at an assignment's root before an agent can grade it unattended, and which of it `init` should build.

## Situation

`AGENTS.md` tells an agent what to run, and the rubric tells it what a score is, but neither says who put
the folder there. Today a TA assembles it by hand: the Canvas export, the PDFs, `init`'s four files, and
a rubric. Every one of those has a prerequisite the next command fails on, so the order matters and
nothing states it.

## What exists today

The documented tree (README, `AGENTS.md`) is:

```
grading-folder/
├── AGENTS.md               the protocol pointer
├── README.md               the same story for a human
├── grades.csv              the Canvas export
├── submissions/            one PDF per hand-in
├── mapping.csv             submission,login
├── .eyeliner/              eyeliner.toml, rubric.toml, AGENTS.md
└── grades/                 the ledger, the reports, the filled copy
```

What `eyeliner init` actually writes: `.eyeliner/eyeliner.toml`, `.eyeliner/rubric.toml`,
`.eyeliner/AGENTS.md`, `mapping.csv`, `AGENTS.md`. It creates **no `submissions/`**, **no `grades/`**,
and no `README.md`.

What happens on a fresh folder: `submissions check` stops on `cannot read the gradebook ... grades.csv`
before it ever looks for `submissions/`, because the export is missing too. The first failure names one
of three prerequisites, chosen by argument order rather than by what the TA is most likely missing.

## The gap

1. `submissions/` is a documented input that nothing creates; the TA must `mkdir`.
2. `grades/` is created lazily by `grade record` and `report docs`, so it does not appear until the
   first score — harmless, but it means the documented tree never matches the real one at rest.
3. `README.md` in the grading folder is in the diagram and is never written.
4. There is no copyable example folder in this repository, so "what should this look like" is answered
   by prose only.
5. Nothing states the order: export first, then PDFs, then `init`, then the rubric.

## Questions for the owner

1. One folder per assignment, or one folder per course with a shared `.eyeliner/` of defaults and one
   subfolder per assignment? The policy reader already walks upward and lets the nearest file win key by
   key, so both work; the second needs the rubric path to stay relative to each assignment.
2. Should `init` create `submissions/` and `grades/` empty (with a `.gitkeep`, since the TA's folder is
   often a git checkout), and should it refuse to run when `grades.csv` is absent, naming all three
   prerequisites at once instead of failing one at a time?
3. Should `init` also write the grading folder's `README.md` — the human half of the pointer — or is
   `AGENTS.md` alone enough?
4. Submission names: numeric ids (`1001.pdf`), or the id the export already carries? The stem is the
   ledger key and the mapping key, so it must be stable before grading starts and never renamed after.
5. Does `submissions/` ever nest (per section, per week)? `scan()` reads one level today; nesting would
   need a rule for the submission id.
6. Is a committed `examples/grading-folder/` worth carrying — fake `grades.csv`, fake `mapping.csv`, a
   two-item rubric, and a placeholder where a PDF would go — so a TA can copy the shape instead of
   reading it?

## Leaning

**Per assignment, with `init` building the whole tree and refusing early.** The TA's first command
should either work or list everything missing in one message; discovering prerequisites one `exit 2` at
a time is the failure mode this tool exists to remove. An `examples/grading-folder/` pays for itself the
first time someone asks "what does it look like", and it doubles as the fixture the tests already build
by hand.
