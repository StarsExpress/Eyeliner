# The grading protocol

This is the contract between the engine and whatever grades — an agent, a TA, or two of them. The
operational copy an agent loads as a skill is `plugin/skills/eyeliner-grading/SKILL.md`; this page is
the reasoning behind it.

## The shape of the work

Grading happens in three passes, and the passes never mix:

1. **Map.** Decide which students are on each PDF and record it. The engine will not let a score be
   written against a PDF whose students are unknown.
2. **Grade one PDF at a time.** Read the scan, find the evidence for one item, choose a score the
   rubric allows, append it. Never hold two hand-ins in view at once.
3. **Export.** Validate the ledger, resolve `needs_human`, fill exactly one column of the gradebook.

The unit of work is the **hand-in**, not the person. A group report is one PDF; it is graded once, and
every student mapped to it receives that score.

## Before any student

```
eyeliner rubric check        # exit 0 required
eyeliner gradebook columns   # does the assignment's column exist? what is it worth?
eyeliner submissions check   # every PDF mapped? every login real? who did not submit?
eyeliner rubric show         # read this once, into context
```

If `rubric check` fails, stop and report. If `submissions check` lists unmapped PDFs, map them before
grading anything — an unmapped PDF cannot receive a score at all.

A student who submitted nothing is not an error. The engine reports them and leaves their cell blank;
whether that is a zero is a grading decision.

## Mapping a PDF to its students

The file name is an opaque submission id (`1001.pdf`). The students are on the first page.

1. Read the cover page and write down every name exactly as printed.
2. Resolve each name against the gradebook:

   ```
   eyeliner gradebook find "Alice Zhang"
   ```

   The matcher accepts `Last, First`, `First Last`, and a unique fragment. If two students match, it
   refuses and lists both — never guess. If a distinguishing field does not settle it (section, login
   printout, the email on the cover page), leave that PDF unmapped and carry on with the next one:
   `submissions check` and `grade status` keep naming it, and `report csv` waits for it, so one doubtful
   cover page does not stall a run over forty.
3. Record the mapping:

   ```
   eyeliner submissions map 1001 --student alice --student bob
   ```

4. Two things to check before moving on:
   - **Nobody is missing.** A group of three where the cover page names three; a partner who dropped
     the class is a human question, not a guess.
   - **Nobody is doubled.** `submissions check` refuses a login that appears on two PDFs. If a student
     submitted twice, a human decides which hand-in counts, then one of the mappings is corrected.

The mapping can be edited by hand (`roster/mapping.csv`) — it is a plain two-column CSV. Re-running
`map` for a PDF replaces that PDF's rows and nothing else.

## Grading one item

For each PDF, for each item:

1. **Read the page, not the name.** The hand-in is `1001`. If the scan carries names, ignore them
   except when the rubric is about attribution.
2. **Find the evidence first.** Locate the plot, the paragraph, the quote the item is about. If you
   cannot find it, that is information: either they did not do the part, or the scan is unreadable.
   The two are different answers and must not both become 0.
3. **Choose from the allowed set.** `eyeliner rubric show` lists the scores each item allows. Pick
   one. Do not average two levels, do not prorate, do not award "8 of 20".
4. **Write the record.**

```
eyeliner grade record \
  --submission 1001 \
  --item evidence \
  --checkpoint e-primary \
  --checkpoint e-secondary \
  --evidence "p.3, 'the two sources disagree about the date'" \
  --rationale "Two sources quoted and tied to the claim; the third is listed but not interpreted."
```

A `deductions` item reads like the Gradescope screen it came from:

```
eyeliner grade record --submission 1001 --item structure --points 2 \
  --deduction insufficient --evidence "p.2" \
  --rationale "The paragraphs are in no order, and nothing links the two claims."
```

The command validates against the rubric and the mapping before writing. If it prints a refusal, fix
the argument; do not try to find another way to write the file.

## `needs_human` is an answer

Use it when:

- the scan is illegible at the place the item is about (page 3 is a grey rectangle);
- the work is legible but the rubric does not cover what is there;
- the rubric is ambiguous for this hand-in.

```
eyeliner grade record --submission 1001 --item evidence --status needs_human \
  --rationale "Page 3 is blank in the scan; the evidence may continue on the cut-off p.4."
```

A `needs_human` is not a zero and never becomes one on its own. It counts in `grade summary`, blocks
`report csv`, and is the list a TA works down.

A person closes it with a resolution record, which replaces the note instead of rewriting it:

```
eyeliner grade record --submission 1001 --item evidence \
  --checkpoint e-primary --checkpoint e-secondary \
  --evidence "p.3, from the re-scan" \
  --rationale "The re-scan arrived; the claim is supported." --resolve
```

The new line carries an `id`, and its `supersedes` names the record it replaces; every later read takes
the latest record for a submission and item. Without `--resolve`, `grade record` still refuses a second
record, because a score is never silently overwritten.

`excluded` is the other non-score: the item does not apply (an approved extension, a part the
assignment waived). It also needs a rationale, and it does not block the export.

`uncovered` is the third: the work is legible but the rubric does not cover it. Like `excluded` it
needs a rationale and closes the item without a score; unlike it, the missing thing is the rubric.

## When the rubric changes mid-run

Every record carries the rubric `version` it was scored under and two digests of the item it was
checked against:

- `shape` is everything that decides which scores exist — points, mode, step, combine, evidence, and
  the level, checkpoint and band **ids** as well as their points.
- `text` is everything a person reads — title, prompt, notes, group and the descriptors.

`grade check` treats them differently. A `shape` mismatch is a problem: the recorded score may no
longer be one this item allows, so `report csv` refuses until it is dealt with. A `text` mismatch is a
warning: the score still fits, but the words moved under it, so somebody should look.

Two ways out, both a normal write:

```
eyeliner grade record --submission 1001 --item thesis --points 6 --evidence "p.2" \
  --rationale "Re-scored against the sharpened band." --resolve

eyeliner grade record --submission 1001 --item thesis \
  --rationale "Read the new wording; the score stands." --confirm
```

`--confirm` copies the record it replaces — points, status, deduction, parts, evidence — and marks the new
line as a confirmation, so a reader can tell "re-scored" from "looked, and kept".

If a `shape` moved while `rubric.version` did not, `grade check` says so by name: an item that changed
without a bump makes every later reading of the ledger ambiguous.

## Adjusting a checkpoints or combine item

For a `checkpoints` item or a `combine = true` deductions item, the judgment is a set of parts, not
only a total. A person who disagrees with the set replaces it:

```
eyeliner grade adjust --submission 1001 --item evidence \
  --checkpoint e-secondary \
  --grader "Yuan Jack Yao" \
  --reason "Primary and analysis were not met; secondary is the one that is." \
  --evidence-note "The secondary source is the part that is actually quoted."
```

The new record is a normal scored record: it carries the target `parts`, keeps the person in
`grader`, copies the old evidence and appends the note, and names the old record in `supersedes`.
`--submission` repeats for a batch. A submission with no record for the item refuses the batch as a
probable typo; a latest record that is `needs_human`, `excluded` or `uncovered` is skipped by name and
the rest still runs. The score is computed from the set, so it is always a score the item allows.

`grade adjust` always names at least one part and refuses an empty target set. To say that no
checkpoint was earned, resolve with the evidence and the person's name:

```
eyeliner grade record --submission 1001 --item evidence --points 0 \
  --grader "Yuan Jack Yao" \
  --evidence "p.2, the checklist has none of the three parts" \
  --rationale "No checkpoint was earned." --resolve
```

On a combine item an empty set is full marks; to give another score, name the bands that produce it —
for zero, the bands that take the whole item away.

`--reason` and `--evidence-note` are printed in the student's report; do not put an internal remark
there.

## What a record is

```json
{"submission": "1001", "item": "evidence", "points": 4, "status": "scored",
 "evidence": "p.3, 'the two sources disagree about the date'",
 "rationale": "The secondary source is quoted; primary and analysis are not.",
 "deduction": "", "parts": ["e-secondary"],
 "grader": "eyeliner/agent", "at": "2026-12-08T09:50:00-05:00"}
```

- `submission` — the PDF's name without `.pdf`, never a student.
- `item` — the rubric item id.
- `points` — one of the values the item allows.
- `status` — `scored`, `needs_human` or `excluded`.
- `evidence` — the page or quote the score stands on; required by the item. A page is the PDF's own
  index, cover as page 1; when the printed number differs, write `p.3 (printed 2)`.
- `rationale` — one sentence a TA could defend to the student.
- `deduction` — the one severity band applied, for a single-band `deductions` item; checked against
  the score.
- `parts` — the checkpoint ids earned, or the band ids applied on a `combine = true` item; checked
  against the score. Empty for every other mode, and for a record written before 0.13.0.

The ledger is append-only JSON Lines. Never rewrite a line by hand; a wrong score is corrected
deliberately and visibly, not by editing history.

## After all submissions

```
eyeliner grade check        # 0 = every item scored, every score supported
eyeliner grade summary      # totals and open items per submission
eyeliner grade status       # what is left: missing items and needs_human ones
eyeliner report csv --column "Essay 1 Written"   # grades/grades.csv
```

`grade check` is the gate. It fails on an unsupported score, a missing evidence, a duplicate, an
unknown submission, a submission missing an item, and a `needs_human` without a reason. Read every
line it prints; each one is a grading decision that was never made.

Then read the filled copy before importing it. `report csv` refuses to write while anything is
unfinished, but it will happily write a wrong-but-complete score; the CSV is where a human looks last.

## Resuming a run

The ledger is the only state, so a resumed run re-reads it and skips what is already there.
`grade status` is the front door: it lists every submission that still has an item with no record or
one waiting on a person, and exits `0` whether or not anything remains — a run that has nothing left is
not a failure.

```
eyeliner grade status --json
```

One entry per open submission, with its PDF path, its students, `missing`, `needs_human`, `scored` and
`expected`, so a harness can hand one submission to one agent without parsing prose.

An entry also carries `roster`, decided for the group rather than per student, because a hand-in has
one total: `conflict` if any member holds a different number, otherwise `agrees` if any member already
holds the total (that member's value is the group's), and `ungraded` when every cell is empty. A
submission that agrees is complete and is not listed; one that conflicts is listed even when every item
is scored, because the default export stops on it.

A submission whose ledger has no record and whose roster cell already holds a value is not in
`submissions` at all. It is `preexisting`, in a separate top-level array with its `scores` and `blank`
members: the work a person already scored, which this run must not overwrite. `grade check` skips its
missing items, `report csv` keeps its cells, and `report docs` and `canvas send` name it and write
nothing. With `existing_conflict = "keep"`, a recorded submission that conflicts is still reported, but
the export keeps its cell and no report is written for it — the ledger's total is not the grade that
stands. When the policy does not set `[gradebook] column`, pass `--column "<the column>"` to
`grade status`, `grade check` and `report docs`; otherwise the roster cannot be read.

Grading stays single-writer: one agent, one ledger. Nothing locks the ledger or the mapping, so two
agents recording at once is not supported; a fan-out runner should give each agent its own submission
and record the scores itself, in one process.

## Grading two ways

There is no built-in second grader. The convention that works today is two ledgers
(`grades/scores.jsonl` and `grades/scores.b.jsonl`), each written by a different grader, then a human
diffing the two summaries. A score that differs by more than one level is worth a look; an item where
one grader says `needs_human` and the other says `20` is worth a longer one.

## Things that are never allowed

- Grading by handwriting, name or file order instead of by the rubric.
- Writing a score the item does not allow, then fixing it later.
- Writing a zero because the scan was unreadable.
- Copying a score from another submission because the work "looks similar".
- Editing `scores.jsonl` in place.
- Guessing a mapping when two students match a name.
- Filling the gradebook before `grade check` is clean.
