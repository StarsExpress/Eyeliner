# The rubric format

One file per assignment: `<assignment>/.eyeliner/rubric.toml`. The policy points at it
(`rubric.path`), `eyeliner rubric check` validates it, `eyeliner rubric show` renders it as
Markdown for a grading agent, and every ledger record is checked against it. If the rubric is wrong,
stop — do not grade around it.

```
eyeliner rubric check                 # validate the file the policy names
eyeliner rubric check --file path.toml  # validate one file, no policy needed
eyeliner rubric show                  # full Markdown
eyeliner rubric show --item part-b    # one item
eyeliner rubric list                  # one line per item
```

## Header

The one number that changes per assignment is `total_points`. There is no default and no maximum:
set it from the assignment handout, and let the items add up to it.

```toml
[rubric]
id = "essay-1"              # lowercase slug; also the name of the assignment in reports
title = "Essay 1 — Written"
assignment = "Essay 1"      # free text; shown in the grading report
version = "1"               # change it whenever any point value changes
total_points = 40           # THIS assignment's total: it must equal the sum of the items, and it
                            # differs from assignment to assignment; no number is assumed.
instructions = """          # shown at the top of `rubric show`
Grade one student at a time.
"""
```

`version` is not decoration. When a rubric changes after some students were graded, bump it and
decide explicitly what happens to the old records; the engine will not guess.

## An item

| key | required | meaning |
| --- | --- | --- |
| `id` | yes | lowercase slug; the key every ledger record uses |
| `title` | yes | what a student and a TA read |
| `points` | yes | the item's maximum, more than 0 |
| `mode` | yes | `levels`, `checkpoints`, `binary`, `range` or `deductions` |
| `prompt` | no | what the student was asked to do |
| `evidence` | no | `page` (default), `quote` or `none` |
| `notes` | no | grader guidance, rendered as a block quote |
| `group` | no | which question this item belongs to; `rubric show` prints a section per group |
| `step` | no | `range` only; the score increment, default `0.5` |

The five modes exist so that a score is always *enumerable*. A grader, human or agent, picks from a
set; it never computes a fraction of a vibe.

### `levels` — the analytic rubric

Every score the item allows is written down, highest first or not, and each has a descriptor.

```toml
[[items]]
id = "thesis"
title = "Thesis"
points = 12
mode = "levels"
evidence = "page"

[[items.levels]]
points = 12
descriptor = "Clear, specific thesis that answers the prompt."

[[items.levels]]
points = 9
descriptor = "A thesis is present but broader than the prompt asks."

[[items.levels]]
points = 0
descriptor = "No thesis."
```

Checked: at least two levels; no two levels worth the same; every level within `0..points`; **one
level must be worth the full `points`** (a rubric that cannot award full credit is usually a mistake);
`levels` may not appear on any other mode.

### `checkpoints` — an item made of parts

The item is the sum of named parts; a grader earns parts, and the sum is the score. Use it when the
rubric reads "3 errors (9) + boundary analysis (8) + fixes (5) + honesty (3)".

```toml
[[items]]
id = "evidence"
title = "Evidence"
points = 12
mode = "checkpoints"

[[items.checkpoints]]
id = "e-primary"
points = 5
descriptor = "Primary source quoted and tied to the claim."

# ...
```

Checked: at least one checkpoint; unique ids inside the item; each above zero; **the checkpoints add
up to the item's `points` exactly**. The ledger accepts any sum of a subset, so `17` is expressible
here but `8 out of 20` on a `levels` item is not.

The record carries the set, not only the sum:

```
eyeliner grade record --submission 1001 --item evidence --points 4 \
  --checkpoint e-secondary --evidence "p.2" \
  --rationale "The secondary source is quoted; primary and analysis are not."
```

The score may be omitted when `--checkpoint` is given; the engine sums the parts. A later person can
replace the set with `grade adjust --checkpoint ...`; the old record stays in the `supersedes` chain.

### `deductions` — the Gradescope manual-rubric screen

Gradescope writes its manual rubric the other way round: the question is worth N, and each row is a
severity band that takes points away. The `deductions` mode is that screen as data, so the file can
be transcribed almost literally.

```toml
[[items]]
id = "structure"
title = "Structure"
points = 10
mode = "deductions"
evidence = "page"

[[items.deductions]]
id = "missing"
points = 10
descriptor = "Missing or incorrect: the argument has no discernible organization."

[[items.deductions]]
id = "insufficient"
points = 8
descriptor = "Insufficient: paragraphs in no order, or a claim with no support."

[[items.deductions]]
id = "partial"
points = 5
descriptor = "Partial credit: an organization exists but the transitions are missing."

[[items.deductions]]
id = "mostly-correct"
points = 2
descriptor = "Mostly correct: ordered, with one misplaced paragraph."

[[items.deductions]]
id = "correct"
points = 0
descriptor = "Correct"
```

This item allows `10, 8, 5, 2, 0` — full credit plus one score per band. A grader picks the band that
fits, and the ledger stores both the resulting score and the band id:

```
eyeliner grade record --submission 1001 --item structure --points 2 \
  --deduction insufficient --evidence "p.2" --rationale "Unordered, no transitions."
```

The band is checked against the score: `insufficient` must come with exactly 2 points. Because the
band id is recorded, "which failure was most common this term" is a query over the ledger, not a
re-reading of fifty scans.

`combine = true` turns the bands into additive penalties (for genuinely independent mistakes, "−1 per
missing citation"): the score is the item minus any set of bands, floored at 0, and a zero band is
required so "no mistake" is still writable. Use it when a TA would tick more than one row; leave it
off when the rows are severity levels of the same failure, which is the usual case.

A combined record names the bands it applied, one `--deduction` per band:

```
eyeliner grade record --submission 1001 --item structure --points 3 \
  --deduction partial --deduction mostly-correct --evidence "p.2" \
  --rationale "Two independent mistakes."
```

The score may be omitted when the bands are given; the engine subtracts them. `grade adjust` replaces
the set the same way.

Checked: at least two bands, unique ids and unique amounts (two bands worth the same are two answers
to one question), and no band may take more than the item is worth.

### `binary` — full credit or nothing

```toml
[[items]]
id = "citations"
points = 2
mode = "binary"
```

The ledger accepts `2` or `0`. When a rubric wants "mostly there", it wants `levels`.

### `range` — a countable step

```toml
[[items]]
id = "style"
points = 4
mode = "range"
step = 1
evidence = "none"
```

Accepts `0, 1, 2, 3, 4`. Checked: `points` is a whole number of steps. Use it for the small,
genuinely continuous things (presentation, length, citation count) and never as an escape hatch for
an item you did not finish describing.

If an item needs judgement — "is this argument well made?" — write `levels` with a descriptor per score,
even if that is only three levels. A `range` item with no descriptors leaves the grader to invent its
own thresholds, and two graders (or one grader on two days) will invent different ones.

## Grouping a multi-question exam

`group` is a display label, not a key: items that share one are rendered under a single heading, and
numbering restarts inside it. An exam that reads Q1, Q2, ... maps directly, and `rubric list` grows a
group column.

```toml
[[items]]
id = "section-1"
group = "Section 1"
title = "Section 1.1 Thesis"
points = 12
mode = "levels"

[[items]]
id = "section-2"
group = "Section 2"
title = "Section 2.1 Evidence"
points = 10
mode = "checkpoints"
```

`rubric show` then renders:

```
## Section 1

### 1. Section 1.1 Thesis — 12 points
...

## Section 2

### 1. Section 2.1 Evidence — 10 points
...
```

Without `group`, the rendering stays the flat list it has always been, so a one-question assignment
needs no change. The ledger keys on `id`, never on the group: adding, renaming or reordering groups
does not touch a single score.

## A whole exam

What `eyeliner init` writes is one group with two sub-questions, each a two-band table, adding up to
the total you passed:

```toml
[rubric]
id = "replace-me"
title = "REPLACE — this assignment's rubric"
total_points = 40

[[items]]
id = "q1-1"
group = "Q1"
title = "REPLACE — Q1.1"
points = 20
mode = "deductions"
evidence = "page"

[[items.deductions]]
id = "missing"
points = 20
descriptor = "REPLACE — missing or incorrect."

[[items.deductions]]
id = "correct"
points = 0
descriptor = "Correct"

# q1-2 is the same shape, 20 points.
```

Copy the pair for every further sub-question, rename the ids, and move the points so the items still
add up. `init --template single` writes one whole-item `levels` scaffold instead, for an assignment
that has only one gradable thing in it.

## Adding an item

`rubric add-item` appends a block and refuses to write unless the whole file still validates:

```
eyeliner rubric add-item --from block.toml             # the total must still match
eyeliner rubric add-item --from block.toml --total 44  # accept the new total in the same command
```

`block.toml` holds what you would otherwise have pasted: one or more `[[items]]` tables with their
`[[items.levels]]`, `[[items.checkpoints]]` or `[[items.deductions]]` rows. `--from -` reads standard
input, so an agent can pipe the block it just wrote.

Nothing is written when the result does not add up; the refusal names the two numbers, and `--total`
is how a new total is accepted on purpose. The file stays hand-editable — the command adds the
check-before-write that `grade record` gives the ledger, not a second format.

## Evidence

`evidence` decides what a scored record must carry:

- `page`: the PDF's own page index, counting the cover as page 1. The default, because a scan has pages
  and a page is checkable. When the number printed on the paper differs from the file's index, cite the
  index and mention the printed one — `p.3 (printed 2)` — so a reviewer opens the page the score means.
- `quote`: a short verbatim quote. Use it when the item is about a specific sentence.
- `none`: nothing. Use it only when the work is unambiguous on its face — never to skip the work.

`grading.require_evidence = false` in the policy disables the check for a whole assignment when a
rubric genuinely cannot support it. That switch is a decision; write down why.

## What is refused, and why

| mistake | result |
| --- | --- |
| items sum to 35, `total_points` is 40 | refused: every total would be wrong the same way |
| a `levels` item with no full-credit level | refused: nobody could earn the item |
| a `checkpoints` item whose parts sum to 24 of 25 | refused: one point would be unearnable |
| two deduction bands worth the same | refused: two answers to one question |
| a band that takes more than the item | refused: the score would go below zero |
| `levels` on a `binary` item | refused: two answers to the same question |
| duplicate item or checkpoint ids | refused: the ledger could not tell them apart |
| an unknown key (`desciptor`, `ponts`) | refused: a typo must not empty a level |
| a zero-point item | refused: it grades nothing |

## From a Gradescope manual rubric

Gradescope's manual rubric is a list of items, each with point values, plus optional per-item
comments. The mapping is direct: one Gradescope question → one `[[items]]`; its rubric rows →
`[[items.levels]]` when they are descriptors with points, or `[[items.checkpoints]]` when they are
independent parts. Gradescope's "0 / 1 / 2 / 3" style rows are a `levels` item. The engine keeps no
Gradescope-specific format: exports are for the gradebook, the ledger is the record.

## After an edit

1. `eyeliner rubric check` must pass.
2. Bump `rubric.version`.
3. Run `eyeliner grade check`. Every record carries the version and the item's `shape` and `text` as
   they were when it was scored. A changed `shape` is reported as a problem and stops `report csv`; a
   changed `text` is a warning. Either is cleared with `grade record --resolve` (a new score) or
   `--confirm` (the same score, looked at again), so nothing is rewritten and the history stays
   readable.
