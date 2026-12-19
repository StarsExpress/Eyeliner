# The gradebook

`grades.csv` is a Canvas gradebook export. It is the only file the engine writes a score into, and it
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
eyeliner report csv --column "Essay 1 Written"              # -> grades.filled.csv
eyeliner report csv --column "Essay 1 Written" --out mine.csv
eyeliner report csv --column "Essay 1 Written" --in-place   # -> grades.csv, plus .bak
```

The default is a **copy**: the file a grader downloaded is never the file that gets edited, so a bad run
costs a rerun, not an export. `--in-place` copies `grades.csv` to `grades.csv.bak` first and then
writes in place; the message says which happened.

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
saw; whether a non-submission is a zero is a grading decision, not an engine one.

A submission that is not finished — a `needs_human` item, a missing item — is not written at all: the
export refuses the whole run and names what is holding it up.

So does an unmapped PDF. A hand-in in `submissions/` that nobody has been assigned to is a mapping
problem, and it stops the export before a single cell is written: writing a column with that
submission's students silently blank would look like a grade of zero.

## What it does not do

- It does not post to Canvas. The filled CSV is the deliverable; importing it is a click in Canvas.
- It does not create, rename or rescale a column.
- It does not touch any column but the one named.
- It does not fill a student twice. A login on two submissions is refused before any score is written.
