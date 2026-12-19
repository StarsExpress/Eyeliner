---
name: eyeliner-rubric
description: Author, validate, or change a eyeliner rubric (`.eyeliner/rubric.toml`). Use when asked to write a grading rubric, translate a Gradescope manual rubric or a prose rubric into data, adjust point values, add an item, or diagnose why `eyeliner rubric check` fails.
---

# Writing or changing a rubric

A rubric is the document every grade is checked against, so it is written in a form a machine can
enumerate: each item says which scores exist, and the items add up to the assignment total. Prose
descriptors still do the real work; they just live next to an exact point value.

## The shape

```toml
[rubric]
id = "essay-1"                      # lowercase slug
title = "Essay 1 — Written"
assignment = "Essay 1"
version = "1"
total_points = 40                   # this assignment's total: equals the sum of the items,
                                    # differs per assignment (a short response may be 10)

[[items]]
id = "thesis"                       # lowercase slug, unique, stable forever (the ledger keys on it)
title = "Thesis"
points = 12
mode = "levels"
evidence = "page"                   # page | quote | none

[[items.levels]]
points = 12
descriptor = "What earns exactly this."
```

## Choosing a mode

| the rubric says | mode |
| --- | --- |
| "4: excellent / 3: good / 2: partial / 0: missing" | `levels` |
| "3 errors (9) + boundary analysis (8) + fixes (5)" | `checkpoints` |
| "5 points if the disclosure is present" | `binary` |
| "up to 5, one point per labelled figure" | `range` with `step = 1` |
| "−15 missing / −12 insufficient / −8 partial / −4 mostly / −0 correct" | `deductions`, one `[[items.deductions]]` per row |

Never reach for `range` because an item is hard to describe — that reintroduces the invented score
the rubric exists to prevent.

## Porting a Gradescope manual rubric

Gradescope's manual rubric is a list of questions, each worth N, each with numbered rows that subtract
points. That screen maps one-to-one:

- one Gradescope question (or sub-question) → one `[[items]]`, with `points` = the question's value;
- the question's number → `group = "Q1"`, so `rubric show` prints Q1 and Q2 as separate sections;
- each numbered row → one `[[items.deductions]]`, with `points` = the amount subtracted (write it as a
  positive number: a `-12.0 Points` row is `points = 12`);
- the row's text → `descriptor`, verbatim; students see it.

Keep `combine` off when the rows are severity levels of the same failure (the usual case): only one
applies, and the engine then accepts full credit plus one score per row. Turn `combine = true` only
when a TA would genuinely tick several rows for one answer.

After transcribing, run `eyeliner rubric show --file .eyeliner/rubric.toml` and check that the rendered
table has the same rows and the same resulting scores as the screen you copied.

## Rules the validator enforces

- every item id unique; every checkpoint id unique inside its item;
- `levels`: at least two, distinct values, one worth the full `points`, all within `0..points`;
- `checkpoints`: at least one, each above zero, summing exactly to the item's `points`;
- `binary`: nothing else listed;
- `range`: `points` is a whole number of `step`s;
- items sum to `rubric.total_points`;
- no unknown keys (a typo must not silently empty a level);
- no zero-point item.

## Procedure

1. Read the source rubric in full before writing a line of TOML. Note the total and how it splits.
2. Write one `[[items]]` per gradable unit. If two TAs would grade them together, they are one item.
3. For each item, pick the mode from the table above, then write every level/checkpoint exactly as
   the source states it. Keep the descriptors' wording — students see them.
4. Set `evidence`: `page` unless the item is about a specific quote (`quote`) or is genuinely
   self-evident (`none`, rarely).
5. Run `eyeliner rubric check`. Fix every error; do not work around one.
6. Run `eyeliner rubric show` and read it as a grader would. If a score is impossible to pick
   from that rendering, the rubric is still wrong.

## Changing a rubric after grading started

1. Bump `rubric.version`.
2. Run `eyeliner grade check` afterwards. It will report records whose points no longer exist.
3. Decide, explicitly and in writing, what happens to those records — re-score, keep, or drop. The
   engine will not renumber them for you.

## What not to do

- Do not put the same paragraph under two items without saying which item owns it.
- Do not use `points = 30` for "three things worth 10" — use `checkpoints`.
- Do not leave `total_points` at the old value after editing an item.
- Do not encode a deduction rule ("−2 if late") inside the rubric; deductions are a policy or Canvas
  concern, and hiding one in a level descriptor makes it unenforceable.
