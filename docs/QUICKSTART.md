# Grader quickstart

One page for the person grading, not the person maintaining the repo. You need Python 3.10 or newer
and the grading folder you were given.

```
grading-folder/
├── AGENTS.md           the protocol the agent follows
├── roster/
│   ├── roster.csv      the Canvas export you downloaded
│   └── mapping.csv     which students are on which PDF (the mapping)
├── submissions/        every PDF the class handed in
├── grades/             where grades.csv and the reports come out
└── .eyeliner/          the rubric and the settings
```

## 1. Install, once

```
python3 -m pip install "git+https://github.com/StarsExpress/Eyeliner@v0.13.0"
eyeliner --version        # prints 0.13.0
```

If pip says it cannot find `v0.13.0`, the tag has not been published yet — ask the maintainer, or install
a checkout with `pip install -e .` while that is sorted out.

If `pip` refuses with `externally-managed-environment`, use a virtualenv:

```
python3 -m venv .venv && source .venv/bin/activate
pip install "git+https://github.com/StarsExpress/Eyeliner@v0.13.0"
```

## 2. Check the folder before anyone grades

Run from inside the grading folder:

```
eyeliner rubric check
eyeliner gradebook columns | grep -i "written"
eyeliner submissions check
```

- `rubric check` must say `OK`. If it does not, stop — the rubric is wrong and every grade would
  inherit the mistake.
- `gradebook columns` must list the assignment's column, for example `Essay 1 Written (1234568)`.
  If it is missing, the assignment has not been created in Canvas yet; create it, download
  `roster/roster.csv` again, and retry.
- `submissions check` must say `OK`. It lists PDFs nobody has been mapped to yet, and students who
  did not submit. The mapping is the agent's job (step 3), so run this again afterwards.

First time in a brand-new folder only:

```
eyeliner init --total 40     # 40 = the written total; writes one Q1 group (q1-1, q1-2) to copy
eyeliner init --template single --total 40   # or one item worth the whole total
```

## 3. Let the agent map and grade

Before it scores anything, check what it can see. Open this folder in the agent and ask:

> Open `submissions/1001.pdf`. Who is named on page 1, and how many pages does the file have?

If it cannot answer both, it cannot grade this assignment: the engine never reads a PDF, so the agent is
the only thing that does. A harness that can only see page images still works — it is just slower — and
one that cannot open the file at all cannot grade at all.

The engine ships no PDF library, so a harness that has none needs one installed **on its side** — a
renderer such as PyMuPDF is the usual answer, and it belongs in the agent's environment, not in this
package.

Then say one sentence:

> Grade the submissions in `submissions/` against `.eyeliner/rubric.toml`.

The agent starts from `AGENTS.md`, which spells out the order of work and the hard rules. `init`
writes the full copy to `.eyeliner/AGENTS.md` and leaves a pointer at the root, so the folder describes
itself even when the engine arrived through `pip`. There is
nothing to install on the agent side. The Claude Code plugin is optional; without it, the agent still
runs the same commands.

The agent reads each cover page, resolves every name with `eyeliner gradebook find`, records the
mapping with `eyeliner submissions map`, then writes one record per item with
`eyeliner grade record`.

Two things to watch while it works:

- **It must not guess a name.** If it says two students match a name, answer it — do not let it pick.
  A PDF it cannot resolve is left unmapped and the run continues; `submissions check` lists it.
- **It must not score what it cannot read.** That is `needs_human`, and it comes back to you.

## 4. The four commands you run yourself

```
eyeliner submissions check                        # 1. every PDF mapped, every login real
eyeliner grade check                              # 2. every item scored, every score supported
eyeliner grade summary                            # 3. totals per PDF, with its members
eyeliner report csv --column "Essay 1 Written"   # 4. grades/grades.csv
```

Read the output of each one. `grade check` printing `OK` is the gate; anything else is a decision that
has not been made yet.

`report csv` refuses to run while any submission is unfinished (`needs_human` or a missing item). That
is on purpose: a gradebook filled from half a ledger is a wrong gradebook.

A submission the roster already scores, and the ledger has never seen, is `preexisting`: `grade status`
lists it apart, `grade check` does not wait for its items, and `report csv` leaves its cell as it is.
Pass `--column "<the column>"` to `grade check`, `grade status` and `report docs` when the policy does
not set `[gradebook] column`; otherwise those commands cannot read the roster.

## 5. Attach the grading reports

Grades go through the CSV. The reason behind each grade goes to the student as a report, attached to
their Canvas submission:

```
eyeliner report docs             # writes one report per student under grades/reports/
eyeliner canvas send --regenerate             # dry run: who would get which report
eyeliner canvas send --regenerate --execute
```

`canvas send` requires `--regenerate` (rebuild from the ledger) or `--no-regenerate` (attach the files
already in `grades/reports/`); there is no default.

A report holds the total, one table row per rubric item with its evidence, and the sentence that
justifies each score. The sender regenerates the reports from the ledger before sending unless
`--no-regenerate` is given, so what a student receives always matches the grade.

Read the dry run before `--execute`. To try one student first:
`eyeliner canvas send --regenerate --only <login> --execute`.

`CANVAS_TOKEN` must be in a git-ignored `.env` (Canvas → Account → Settings → New Access Token). A
rejected token stops the run; renew it and run the same command again — students already sent are
skipped.

## 6. Before you import into Canvas

The default output is `grades/grades.csv`; your downloaded `roster/roster.csv` is untouched.

- Open it and confirm the header rows and every other column look untouched.
- Confirm the assignment's column holds numbers, and that the only blank cells belong to students who
  did not submit.
- Confirm the row count matches what you downloaded.

Then import it in Canvas (`Gradebook → Import`) and check a few students against
`eyeliner grade summary`.

The roster is never written: `roster/roster.csv` is the record of what came in, and
`grades/grades.csv` is the only file the engine fills.

## When something fails

| message | what it means | what to do |
| --- | --- | --- |
| `no column matches 'Essay 1 Written'` | Canvas does not have the assignment yet | create it in Canvas, download `roster/roster.csv` again |
| `1002.pdf is not mapped` | nobody read that cover page yet | map it: `gradebook find` then `submissions map` |
| `X is on two submissions` | one student appears on two PDFs | a human decides which hand-in counts, then fix the mapping |
| `'nobody' is not an SIS Login ID` | the name on the PDF does not match the gradebook | search by surname; if it still fails, ask the student or the maintainer |
| `N submission(s) are not finished` | `needs_human` or a missing item | run `grade summary`, resolve or re-grade those, then export |
| `no CANVAS_TOKEN` | no token in the environment or `.env` | create one in Canvas settings, put it in `.env` |
| `does not end with a Canvas assignment id` | the column is not an assignment column | pass the assignment's own column |
| `no grade_report.md` | the report was not generated | run `eyeliner report docs` |
| `a computed column` | you picked `Current Score` or similar | pick the assignment's own column |
| `the rubric … does not add up` | the rubric's items do not sum to its total | do not grade around it; report it to the maintainer |

Exit codes: `0` clean, `1` the check ran and found a problem, `2` the command could not start, `3`
only `canvas send`, which could not run. Neither `1` nor `2` ever means clean.

## Do not

- Do not edit `grades/scores.jsonl` by hand.
- Do not edit `roster/mapping.csv` by hand unless you are fixing one wrong login.
- Do not overwrite `roster/roster.csv` without being asked to.
- Do not import a gradebook that `grade check` has not passed.

The reasoning behind each rule is in `docs/GRADING-PROTOCOL.md`; the CSV rules are in
`docs/GRADEBOOK.md`.
