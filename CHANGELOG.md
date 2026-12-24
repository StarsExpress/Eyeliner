# Changelog

Every release is a git tag, and every grading folder pins one. Read the entry for the version you are
upgrading to before you re-run anything on a folder that already has grades in it.

## 0.13.0

### Added

- **A `checkpoints` or `combine = true` deductions record now carries the parts it used.** `grade record`
  takes repeatable `--checkpoint` / `--deduction`, and the score may be omitted and computed from the
  set. The ids are checked against the rubric and the score.
- **`grade adjust`** replaces the set on one submission or a batch, as a normal scored record: it keeps
  the person in `grader`, copies the old evidence and appends `--evidence-note`, and names the old
  record in `supersedes`.
- Reports show `**Parts**` in the Markdown and `parts` in the JSON.

### Changed

- `grade record --points N` alone is refused on a `checkpoints` item scoring above 0, and on a
  `combine = true` item scoring below full: pass `--checkpoint` or `--deduction`. Records already in a
  ledger are not affected.

### Fixed

- `grade adjust` keeps multi-line evidence inside one report table cell, so the rows after it still render.
- A `combine = true` item refuses `--points 0` without the bands that took it there.
- Blank `--grader`, `--reason` or `--evidence-note` is refused.
- `validate` applies the rubric shape, score and parts checks to the latest record only, so a superseded record no longer blocks `--resolve`, `--confirm` or `adjust` after a rubric change.
- Decimal part sums are rounded to three places, so a `0.7 + 0.2 + 0.1` combine set can reach zero.

### Notes

- A record written before this release has no `parts` and still validates from its score. A 0.13.0
  ledger with `parts` is refused by an older engine, because the field is unknown there.
- A `combine = true` record stores its bands in `parts`, so the report's `deduction` is null and
  `part_points` carries each band's points. A script that read `deduction` should read `part_points`
  for those items.
- `--deduction` on a non-scored status is now refused; it used to be accepted.
- This is the first half of the human review loop. Acceptance, rulings, `hard`/`soft` and the ordered
  tier move are not in this release.

## 0.12.1

### Added

- `canvas send --no-regenerate` attaches the report files already in `grades/reports/`, so a
  post-processing step is not overwritten by the send.

### Changed

- **`canvas send` now requires `--regenerate` or `--no-regenerate`.** `--regenerate` rebuilds the
  reports from the ledger; `--no-regenerate` uses the files on disk. There is no default, so a send
  always says which one it is.

## 0.12.0

### Added

- **The repository is a Claude Code marketplace.** `/plugin marketplace add StarsExpress/Eyeliner` and
  `/plugin install eyeliner@eyeliner` install the plugin without a checkout. The DeepSeek Harness
  bundle still installs from a checkout because it is not published to npm.
- **`canvas send --format md|json|both`** chooses which report files are written and attached. The
  default stays `both`, and `report docs` still writes both; one file is enough for a send.

### Changed

- `canvas send` no longer requires both `grade_report.md` and `grade_report.json`. It attaches the
  selected files that are present and refuses only when neither is.

## 0.11.0

### Added

- **`[report] template` lets an assignment replace the Markdown report page.** The file is rendered
  with `string.Template`; `$items_table` and `$items_details` carry the scores and the reasoning, and
  `$student_name`, `$total` and `$max_points` are required too. `grade_report.json` is unchanged.
- The built-in page is the default: an empty `template`, or none at all, writes exactly what 0.10.1
  wrote.

### Notes

- A configured template that is missing, unreadable, or uses a missing or unknown placeholder stops
  `report docs` and `canvas send` with exit `2` before any report is written.

## 0.10.1

### Fixed

- **The export's closing line separates `scored`, `kept` and `blank`.** A roster score the run did not
  produce is no longer counted as scored: two kept cells turn `44 scored, 1 blank` into
  `42 scored, 2 kept, 1 blank`.

## 0.10.0

### Added

- **A submission the ledger has never seen, whose roster cell already holds a score, is `preexisting`.**
  `grade status` lists it apart from open work (a `preexisting` array in `--json`), `grade check` no
  longer waits for its missing items, and `report csv` leaves every one of its cells as it is and names
  the submission. `report docs` and `canvas send` write and send nothing for it, and say whose report
  is missing.
- **`[gradebook] existing_conflict = "keep"`** fills empty cells and leaves every cell the policy calls
  a value alone. A submission with any conflicting cell is left whole, so one PDF never produces two
  totals; a group whose existing values all agree still gets its blank members filled.
- `--column` on `submissions check`, `grade check`, `grade summary`, `grade status` and `report docs`,
  so a folder that names the column only on the command line still reads the roster.

### Changed

- A kept conflicting submission gets no report and no Canvas comment: the ledger's total is not the
  grade that stands, so a report from it would contradict the gradebook. `report docs` and
  `canvas send` name the student instead.
- `grade status --json` always carries a top-level `preexisting` array.

### Notes

- `existing_conflict` keeps `refuse` as its default, and `existing` keeps `number`, so a folder that
  sets neither behaves as it did in 0.9.0: a marker such as `EX` is still fillable, and is named when
  replaced. `existing = "any"` treats a marker as a value.

## 0.9.0

### Added

- **A DeepSeek Harness bundle** under `dsh/`: the same two skills the Claude Code plugin carries
  (`eyeliner-grading`, `eyeliner-rubric`), registered for every session so a grading folder only has to
  carry its own `.eyeliner/rubric.toml`. Install it with `dsh plugin --profile web add ./dsh`.
- A test keeps `dsh/assets/skills/<name>/SKILL.md` identical to `plugin/skills/<name>/SKILL.md`, and the
  version test now covers the bundle's manifest as well.

## 0.8.0

### Added

- **The export reads the target column before it writes.** `[gradebook] existing` says what counts as a
  score already there — `number` (the default), `any` (markers included) or `none` — and
  `existing_conflict` says what happens when it disagrees with the ledger: `refuse` (the default, which
  writes nothing and lists the cells) or `report` (fills the column and prints what it replaced).
- Every replaced cell is named in the output (`replaced alice (1001): 85 -> 28`), so an overwrite is
  never silent.
- **`grade status` reports the roster as `agrees`, `conflict` or `ungraded`**, and lists a submission
  that conflicts even when every item is scored, so the export's refusal is visible before it runs.

### Changed

- `report csv` can now stop on a roster somebody already graded, instead of quietly overwriting it.

## 0.7.1

### Fixed

- **`grade record --status needs_human` (or `excluded`, or `uncovered`) no longer demands `--points`.**
  The documented example — `--status needs_human --rationale "page 3 is blank"` — was refused, which is
  the one command a grader reaches for when a scan cannot be read.
- **`--status uncovered` is accepted.** The status shipped in 0.4.0 but the command's list of choices
  was never widened, so the only way to write one was a hand edit.
- The list of statuses now comes from `scoring.STATUSES`, so a new status cannot be added to the model
  and forgotten by the command again.

## 0.7.0

### Added

- **`grade status` names unmapped PDFs**, in the human line and in an `unmapped` array of the `--json`
  payload. `complete` is true only when no submission is open *and* no PDF is unmapped, because the
  export waits for both.

### Changed

- A PDF whose cover-page name cannot be resolved is left unmapped and the run carries on, instead of
  stopping on it. `submissions check` and `grade status` keep naming it, and `report csv` still refuses
  until every PDF has a student.

## 0.6.0

### Added

- **`grade status`** prints what is still open — the items with no record and the ones waiting on a
  person — and exits `0` whether or not anything remains. `--json` is the shape a fan-out runner wants:
  one entry per open submission with its PDF path, its students, `missing`, `needs_human`, `scored` and
  `expected`.

### Notes

- Grading stays single-writer: one agent, one ledger. Nothing locks the ledger or the mapping, so a
  resumed run re-reads the ledger and `grade status` is how it finds out where it stopped.

## 0.5.0

### Added

- **Every record carries the rubric `version` and two digests of the item it was scored against**:
  `shape` (the scores it allows, including band and checkpoint ids) and `text` (the words it uses).
- **`grade record --confirm`** keeps the score a record already holds and marks the new line as looked
  at, so a reader can tell "re-scored" from "looked, and kept".
- **`report docs` names the version a score was graded under** when it differs from today's rubric.

### Changed

- `grade check` refuses a record whose item's `shape` changed — which also blocks `report csv` — names
  an item that changed without a `version` bump, and only warns when the wording moved.
- `--points` is optional when `--confirm` copies the score it keeps.

## 0.4.0

### Added

- **`grade record --resolve`** closes a `needs_human` without rewriting anything: the new record names
  the one it replaces in `supersedes`, and every later read takes the latest record for a submission
  and item.
- **`uncovered`** joins the statuses, for an item the rubric does not cover. It closes the item without
  a score and needs a rationale, the way `excluded` does, and it says the rubric is what is missing.
- Every record carries a short `id`, computed on read for ledgers written before the field existed, so
  a resolution has something to name.

### Changed

- A second record for the same submission and item is refused unless it names its predecessor, and the
  message now points at `--resolve` instead of at editing the file.

## 0.3.0

### Breaking

- **The folder layout changed.** The Canvas export is `roster/roster.csv`, the mapping is
  `roster/mapping.csv`, and the filled table is `grades/grades.csv`. A folder built by 0.2.0 is not
  half-read: move the files, or point `[gradebook] path`, `[submissions] mapping` and `[report] out` at
  the old ones.
- **`report csv --in-place` is gone**, and so is the `.bak`. The output no longer sits on top of the
  input, so there is nothing to overwrite and no flag to forget.

### Added

- **`init` builds the tree**: `submissions/`, `roster/` and `grades/`, each with one line saying what
  belongs in it, and `roster/mapping.csv` beside the roster it joins.

## 0.2.0

### Added

- **A scaffold shaped like an exam.** `init` writes one `Q1` group with `q1-1` and `q1-2`, each a
  two-band `deductions` table, adding up to the total you pass. `--template single` keeps the one-item
  `levels` form.
- **`rubric add-item --from block.toml`**, which appends one item block and writes only when the whole
  file still validates; `--total N` accepts a new total in the same command. A person and an agent
  add an item the same way.

### Changed

- `init` writes the exam-shaped rubric by default; the one-item scaffold is now `--template single`.
- The scaffold's `assignment.engine` requirement is `>=0.2.0`, so a policy written today names the
  release that wrote it.

## 0.1.0

First release.

### Added

- **A rubric as data.** Five item modes — `levels`, `checkpoints`, `deductions` (severity bands),
  `binary` and `range` — validated before any student is read: the items must add up to
  `rubric.total_points`, a `levels` item needs a full-credit level, and a `checkpoints` item's parts
  must cover it exactly.
- **`eyeliner rubric show`**, which renders the rubric as Markdown — the only thing a grading agent is
  allowed to take a score from.
- **The submission mapping.** `mapping.csv` (`submission,login`) joins each PDF to the students named
  on its cover page. One hand-in may carry several students, and every one of them receives its score.
- **An append-only ledger** (`grades/scores.jsonl`) and **`grade record`**, which checks one score
  against the rubric, the mapping and the evidence rule before it appends a line.
- **A Canvas gradebook writer.** `report csv` fills exactly one column of the downloaded export,
  writes a copy by default (`--in-place` keeps a `.bak`), and refuses while a submission is unfinished
  or a PDF is unmapped.
- **Grading reports.** `report docs` writes one `grade_report.md` and one `grade_report.json` per
  student, from the same ledger records the CSV was built from — so a score and its justification
  cannot disagree.
- **`canvas send`**, which attaches each student's report to their own Canvas submission as a comment.
  Dry run by default; `--execute` posts, and a state file skips students already sent. It needs
  `[canvas].base_url` to be set, and stops with exit `3` while it is empty.
- **`AGENTS.md`**, the grading protocol written for any agent rather than for one harness. `eyeliner
  init` writes it to `.eyeliner/AGENTS.md` and leaves a pointer at the folder root, so a folder
  created by `init` explains itself without the Claude Code plugin.
- **The Claude Code plugin** under `plugin/`: two skills and three slash commands that load the same
  protocol.
- **`eyeliner init`**, which scaffolds `.eyeliner/eyeliner.toml`, `.eyeliner/rubric.toml`, an empty
  `mapping.csv` and the root `AGENTS.md` pointer. The rubric scaffold is refused by `rubric check`
  until a total is set.
### Notes

- Exit codes: `0` clean; `1` the check ran and found a problem; `2` the command could not start
  because the input is wrong; `3` is only `canvas send`, for "could not run".
- The engine never reads a PDF. Page images, OCR and cover pages are the agent's job; the engine's job
  is to refuse a score that is not evidence-backed and a mapping that is ambiguous.
- MIT-licensed. `/eyeliner:*` are Claude Code slash commands; the CLI itself is `eyeliner`.
