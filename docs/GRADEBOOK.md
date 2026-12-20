# The gradebook

`roster/roster.csv` is a Canvas gradebook export. It is the only file the engine writes a score into, and it
is written from the ledger — nothing else. This page is about its shape, how a column is chosen, and
what the filled copy promises.

## The shape

A Canvas export has three header rows and then one row per student:

| row | example | what it is |
| --- | --- | --- |
| 1 | `Student,ID,SIS Login ID,Section,Essay 1 Written (1234568),...` | the column names; each assignment carries its Canvas id in parentheses |
| 2 | `,,,,Manual Posting,...` | a marker row, one cell per column |
| 3 | `    Points Possible,,,,40.00,40.00,...` | the points each column is worth; `(read only)` for computed columns |
| 4+ | `"Zhang, Alice",101,alice,Section A,,` | one student: name, Canvas id, login, section, then scores |

The engine finds `Student` and `SIS Login ID` (or `login`), keeps every row with a non-empty login,
and refuses a file where a login appears twice.

## Choosing the column

```
eyeliner gradebook columns                       # index, name, points possible
eyeliner report csv --column "Essay 1 Written"
```

`--column` is matched in this order:

1. **exact name**, ignoring case and surrounding spaces: `essay 1 written` matches
   `Essay 1 Written (1234568)`;
2. **a fragment that matches exactly one column**: `1 Written` works when only one column contains it;
3. **anything else is an error**, and the message lists what it matched or suggests the closest names.

Three columns are refused even when they match:

- a **computed** column — its points cell says `(read only)` (`Current Score`, `Assignments Final
  Score`, ...). Writing there would be overwritten by Canvas or rejected by the import.
- an **ambiguous** fragment, with the candidates listed.
- a column the export does not have. The engine will not create one: Canvas matches an imported CSV
  by the assignment id in the header, so the assignment must exist in Canvas first and be in the
  export.

`gradebook.column` in the policy can name the default; `--column` wins when both are present.

## Writing

```
eyeliner report csv --column "Essay 1 Written"              # -> grades/grades.csv
eyeliner report csv --column "Essay 1 Written" --out mine.csv
```

The roster is never written: `roster/roster.csv` is what came in, `grades/grades.csv` is what goes
out, and a bad run costs a rerun rather than an export. `--out` writes somewhere else when a person
asks for it.

Rows the export did not have, and columns it did not have, are never invented. Header rows, the
`Points Possible` row, section text and every other column are written back exactly as they were read.

## What lands in the cells

Every student on a submission gets that submission's total:

```
1001  "Zhang, Alice" (alice), "Lee, Bob" (bob)   both get 28
1002  "Kim, Carol" (carol)                       gets 40
      "Patel, Dave" (dave)                       stays blank (no submission)
```

A student on no submission keeps an empty cell. The engine does not write a zero for work it never
saw; whether a non-submission is a zero is a grading decision, not an engine one. The export's
closing line counts the cells in the filled column: a value written from the ledger is `scored`, a
value left as it was is `kept`, and an empty cell is `blank`, whether or not that student submitted.

A submission that is not finished — a `needs_human` item, a missing item — is not written at all: the
export refuses the whole run and names what is holding it up.

An unmapped PDF does the same: a hand-in in `submissions/` that nobody has been assigned to is a
mapping problem, and it stops the export before a single cell is written. Writing a column with that
submission's students silently blank would look like a grade of zero.

### A cell that already holds something

The roster is not always empty in the column being filled: a TA may have graded part of the class by
hand, or an earlier run may have been imported. The export reads every mapped cell first.

- **A submission with no ledger record, whose cell already holds a value, is `preexisting`.** The
  export leaves it entirely as it is — it never writes a score the ledger did not produce — and names
  it, including any member whose cell is blank. `grade status` lists it apart from open work,
  `grade check` does not wait for its items, and `report docs` and `canvas send` produce nothing for
  it. A person sees the gap instead of receiving a zero report.
- A cell that parses as a number and equals the total is agreement; it is written again, unchanged.
- Anything else is a conflict. With `existing_conflict = "refuse"`, the default, the export writes
  nothing and lists them — `alice (1001): the roster says 85, the ledger says 28` — so a person
  decides. With `"report"`, the column is filled and every replaced cell is named. With `"keep"`,
  every cell the policy counts as a value is left alone, and a submission with any conflicting cell
  is left whole, so one PDF never produces two totals; a group whose existing values all agree still
  gets its blank members filled. A kept cell is named, with both numbers.
- A marker such as `EX` is not a number. `existing = "number"` (the default) therefore treats it as
  fillable, and says so when it replaces it; `existing = "any"` treats it as a value and a conflict;
  `existing = "none"` ignores the column altogether.

The roster itself is never written either way: the export only ever writes `grades/grades.csv`.

A kept conflict gets no report and no Canvas comment, because the ledger's total is not the grade that
stands; `report docs` names the student instead. The commands that read the roster take the column
from `[gradebook] column`, and `--column` overrides it; when the policy names none, pass it to
`submissions check`, `grade check`, `grade summary`, `grade status`, `report csv`, `report docs` and
`canvas send`.

## What it does not do

- It does not post to Canvas. The filled CSV is the deliverable; importing it is a click in Canvas.
- It does not create, rename or rescale a column.
- It does not touch any column but the one named.
- It does not fill a student twice. A login on two submissions is refused before any score is written.
