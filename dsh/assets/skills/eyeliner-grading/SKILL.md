---
name: eyeliner-grading
description: Grade scanned or handwritten assignment PDFs against a rubric with eyeliner. Use when asked to grade written work, score scanned submissions, map submissions to students, fill a rubric, or export grades to a Canvas gradebook. Enforces evidence-backed, rubric-enumerated scores, one hand-in at a time.
---

# Grading handwritten submissions

You are grading scanned PDFs against a rubric that is already decided. Your job is not to decide what
is worth points — the rubric has — but to read each hand-in, find the evidence, and pick the score the
rubric allows. The `eyeliner` command refuses everything else, so a refusal is a message to you.

## 0. Establish the context

Run these from the grading folder (the one holding `roster/roster.csv`, `submissions/` and `.eyeliner/`):

```
eyeliner rubric check         # must exit 0
eyeliner gradebook columns    # the assignment's column must exist; note its points
eyeliner submissions check    # every PDF mapped? every login real? who did not submit?
eyeliner rubric show          # read this once, carefully, into context
```

If `rubric check` fails, stop and report the error. Do not grade with a rubric that does not add up.
If `submissions check` lists unmapped PDFs, map them first — an unmapped PDF cannot receive a score.
When the folder does not set `[gradebook] column`, pass `--column "<the column>"` to
`submissions check`, `grade check` and `grade status`; `report docs` takes it too.

## 1. Map each PDF to its students

The PDF's name is an opaque submission id (`1001.pdf`); the students are on its cover page.

1. Read page 1 and write down every submitter's name exactly as printed.
2. Resolve each name:

   ```
   eyeliner gradebook find "Alice Zhang"
   ```

   It accepts `Last, First`, `First Last`, and a unique fragment. If it lists more than one student,
   **stop and ask** — never pick one. If it finds nobody, the name on the page may be a nickname or a
   legal/Canvas mismatch; report the name and the closest candidates.
3. Record the mapping, once, for the whole group:

   ```
   eyeliner submissions map 1001 --student alice --student bob
   ```

4. Re-read the cover page against what you recorded. A group of three must have three `--student`
   flags. `submissions check` will then refuse if anyone is on two PDFs.

## 2. Grade one PDF at a time

Never hold two hand-ins in view at once. Never carry a judgement from one to the next.

For each mapped PDF, for each rubric item:

1. **Read the page, not the name.** Work from the page the item is about. Names on the scan are only
   for the mapping, never for the score.
2. **Find the evidence before the score.** Locate the plot, the paragraph, the sentence the item
   describes. Quote it or note its page.
3. **Pick from the allowed set.** `rubric show` lists, per item, exactly which scores exist:
   - `levels`: one of the listed values. Never average two levels, never prorate.
   - `checkpoints`: the parts you name with `--checkpoint`, summed.
   - `binary`: full or zero.
   - `range`: 0 to max in the given step.
   - `deductions`: full credit minus one severity band, named with `--deduction`; a `combine = true` item repeats it.
4. **Append the record.**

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

A `checkpoints` item records the parts it earned; the score may be omitted and is summed from them:

```
eyeliner grade record --submission 1001 --item evidence \
  --checkpoint e-secondary --evidence "p.2" \
  --rationale "The secondary source is quoted; primary and analysis are not."
```

The command validates against the rubric and the mapping before writing. If it prints a refusal, fix
the argument; do not try to find another way to write the file.

## 3. When you cannot score

Use `--status needs_human`, never a zero:

- the place the item is about is illegible or missing from the scan;
- the work is clear but the rubric does not cover it;
- two interpretations of the rubric are both defensible for this hand-in.

```
eyeliner grade record --submission 1001 --item evidence --status needs_human \
  --rationale "Page 3 is blank in the scan; the evidence may continue on the cut-off p.4."
```

`needs_human` needs a rationale that tells a TA exactly what to open and what question to answer.
`excluded` is for an item that does not apply, and also needs a rationale.

## 4. When you are done

```
eyeliner grade check         # must exit 0
eyeliner grade summary       # read the totals and the members of each PDF
eyeliner report docs         # one grading report per student, with the reason for every item
eyeliner report csv --column "Essay 1 Written"
eyeliner canvas send --regenerate  # dry run: who would receive which report
```

`grade check` must be clean. A `needs_human` is not something to fix by changing the score: leave it
and tell the human which PDF and which item. `report csv` refuses to run while anything is unfinished;
once it runs, say which file it wrote and how many students were scored, kept and left blank.

`canvas send` requires `--regenerate` or `--no-regenerate`; use `--no-regenerate` only when the human
says the reports were post-processed.

If `grade status` calls a submission `preexisting`, leave it alone: the roster already holds a score
and the ledger has no record. The export keeps that cell and names it; do not grade it again.

Do not add `--execute` unless a human explicitly asks: it posts a comment with the
report on every student's Canvas submission.

## Hard rules

- Never write a score the item does not allow.
- Never write a zero for work you could not read.
- Never map a name to a student when the match is ambiguous.
- Never edit `grades/scores.jsonl` or `roster/mapping.csv` by hand instead of the commands.
- Never grade a student by matching their work to another submission's.
- Never skip an item because it is hard to find; that is `needs_human`.
- Never mention a student's name inside a rationale; refer to the page, not the person.
- Never overwrite `roster/roster.csv` without being asked.
- Never add `--execute` to `canvas send` without being asked.
- Run `grade adjust` only on a person's instruction given in this session; put their name in `--grader`, their words in `--reason`, and never use it to correct your own scoring (that is `--resolve`).
