# Grading reports

A gradebook cell holds a number. A student is owed the sentence behind it. Every student who submits
gets two files, generated from the same ledger the grade came from:

```
grades/reports/alice/grade_report.md     what a person reads
grades/reports/alice/grade_report.json   the same record, machine-checkable
```

A group report produces one copy per member: each file names that student, and every member's copy
shows the same total and the same reasons, because the ledger is keyed by the hand-in, not the person.

## What is in one

The Markdown page opens with the assignment, the submission id, the group, the rubric version and the
total. Then two sections:

- **Scores** — one table row per rubric item: score, maximum, the deduction band if one was applied,
  and the evidence the score stands on;
- **Details** — one section per item, repeating the evidence and the sentence that justifies the
  score. A `needs_human` item appears as `needs human` with its question, never as a zero. A
  `checkpoints` item shows `**Parts**` with each earned id and its points. A `combine = true` item
  shows `**Deduction**` with each band and the points it takes off, in the table and in Details.

The JSON record holds the same data with the keys a script can rely on. On a `combine = true` item
`deduction` is null; `part_points` carries each band and the points it takes off.

```json
{
  "assignment": "Essay 1 Written",
  "rubric": "essay-1",
  "rubric_version": "1",
  "submission": "1001",
  "student": {"login": "alice", "name": "Zhang, Alice"},
  "group": ["Zhang, Alice", "Lee, Bob"],
  "total": 28,
  "max_points": 40,
  "items": [
    {
      "id": "thesis",
      "title": "Thesis",
      "points": 9,
      "max_points": 12,
      "status": "scored",
      "deduction": null,
      "parts": [],
      "part_points": [],
      "evidence": "p.1",
      "rationale": "Mostly there."
    }
  ]
}
```

Nothing is invented at export time. If the ledger does not record a score, an evidence or a reason,
the report does not either — the item shows as ungraded and the export refuses to finish.

## A folder's own page

`[report] template` names a Markdown file inside the grading folder. Empty means the built-in page:

```toml
[report]
template = ".eyeliner/report.md"
```

The file is rendered with Python's `string.Template`: `$name` and `${name}` are placeholders, and
`$$` is a literal `$`. It is not a template language — there are no loops, conditionals or includes.
The engine renders the two blocks that carry the score and its evidence, and the template decides
everything around them.

```markdown
# $student_name — $assignment

**$total / $max_points**

## Scores

$items_table

## Details

$items_details

_Course policy: late work is not accepted._
```

| placeholder | value |
|---|---|
| `$assignment` | the rubric assignment, else the rubric id |
| `$rubric` | the rubric id |
| `$rubric_version` | the rubric version, empty when unset |
| `$rubric_label` | the rubric id, plus ` v<version>` when set |
| `$submission` | the submission id |
| `$student_login` | the student's SIS login |
| `$student_name` | the Canvas name, falling back to the login |
| `$group` | the group's names, comma-separated |
| `$group_size` | the number of members |
| `$group_label` | `group of <n>: <names>` |
| `$total` | the submission total |
| `$max_points` | the rubric total |
| `$items_table` | the Scores table, without its `##` heading |
| `$items_details` | the `###` item sections, without their `##` heading |

A template must use `$student_name`, `$total`, `$max_points`, `$items_table` and `$items_details`; a
page that hides the table or the reasoning is refused. The two blocks do not include their headings,
so the template owns `## Scores` and `## Details`.

A configured template that is missing, unreadable, uses an unknown placeholder or omits a required
one stops `report docs` and `canvas send` with exit `2`, before any report is written. The point is
that a typo must not reach a student. `grade_report.json` is unaffected; only the Markdown page is
templated. `canvas send` attaches the rendered page, and `[canvas] message` still only controls the
comment prefix.

## Generating them

```
eyeliner report docs
```

Writes `grades/reports/<login>/` for every student on a mapped submission the ledger has a record
for. This is the offline path: no network, no token, safe to run while grading is still in progress.
When the policy does not set `[gradebook] column`, pass `--column` so a roster score already there is
recognized and left alone.

One case writes nothing: a submission the roster already scores and the ledger has never seen
(`preexisting`), or one whose conflicting cell `existing_conflict = "keep"` leaves alone. The ledger's
total is not the grade that stands, so a report from it would contradict the gradebook; the command
names the student instead.

## Sending them to Canvas

```
eyeliner canvas send --regenerate          # dry run: rebuild from the ledger, list who would get what
eyeliner canvas send --regenerate --format md        # write and attach the Markdown page only
eyeliner canvas send --regenerate --format json      # write and attach the JSON record only
eyeliner canvas send --no-regenerate       # attach the files already in grades/reports/
eyeliner canvas send --regenerate --only alice --execute
eyeliner canvas send --regenerate --execute
```

The sender posts **one comment** on each student's Canvas submission carrying the report files that
are present — the Markdown page, the JSON record, or both. `--format md` and `--format json` write and
attach one of them; the default, `both`, keeps the two-file behavior. Grades still travel through the
filled CSV — this command does not post a grade.

Before anything is sent it refuses to run when:

1. the mapping has a problem — a PDF with no students, a student on two PDFs, a login outside the
   gradebook;
2. the ledger has any problem `eyeliner grade check` would report;
3. a submission is unfinished (`needs_human` or a missing item);
4. a student has neither `grade_report.md` nor `grade_report.json` — one of the two is enough;
5. the gradebook column has no Canvas assignment id in its header — the id is what tells Canvas which
   assignment to comment on, and it comes from the same column the CSV is written into;
6. a student on a submission has no numeric Canvas `ID` in the gradebook;
7. the state file or the `.env` holding the token could be committed to git.

`canvas send` has no default: it requires `--regenerate` or `--no-regenerate`.

- `--regenerate` rebuilds the selected report files from the ledger immediately before sending, so what
  a student receives is never a copy from an earlier run.
- `--no-regenerate` attaches the files already on disk. Use it when a post-processing script rewrites
  `grade_report.md` or `grade_report.json` after `report docs`: the ledger, mapping and column checks
  still run, but the page is yours, and it can be stale.

The choice is required so a send always says whether it rebuilt the page.

A preexisting submission, or a kept conflict, is skipped by `canvas send` for the same reason: no
report exists for it, and the dry run names it. A kept conflict that is still unfinished is not
skipped, so the run refuses the way the export would.

## Tokens, reruns and the state file

`CANVAS_TOKEN` is read from the environment, else from a git-ignored `.env` at the grading folder or
above it. It is never printed, logged or asked for.

`canvas.state` (default `grades/.eyeliner_canvas_state.json`) records, per login, the submission and
total that were last sent. A student whose submission and total have not changed is skipped, so a run
that died halfway can be re-run without double-posting.

A rejected token stops the run with exit `3` and the steps to renew it; students already sent are
skipped on the rerun.

## Exit codes

| code | meaning |
| --- | --- |
| `0` | sent (or a clean dry run) |
| `1` | refused: the ledger, a submission or a report is not ready, or some students failed |
| `2` | the column, the course id or a Canvas id is wrong |
| `3` | could not run: no token, token rejected, `canvasapi` missing, Canvas unreachable |

`3` is not a failure of the grade. It means the send did not happen, and re-running after the fix is
safe.

## Testing without Canvas

The tests use a fake client that records calls instead of making them. The real client wraps
`canvasapi`; that path has not been exercised against a live Canvas instance yet, so the first real send should
be `--only` one student, then a dry run, then the rest.
