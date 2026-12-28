# Decisions

Single source of truth for what was decided, what looks wrong but is intentional, and what was
rejected. **Before "fixing" anything odd, search this file.** This is a short list, not a log. A
decision with a reason goes into the matching section below; the mechanism goes into the document it
points at. Add a date only when a decision replaces an earlier one. Do not record decisions in
`CLAUDE.md`.

## 1. Looks like a bug or dead code, but is intentional

| Item | Why | Detail |
|---|---|---|
| The ledger is keyed by submission, not by student | A group hand-in is graded once, so two members can never hold two different versions of one score. Per-student adjustment inside a group is a feature nobody has asked for yet, not an oversight. | `docs/GRADEBOOK.md` |
| `grade record` refuses a second record for the same submission and item | The ledger is append-only; a correction is a deliberate, visible edit, never a silent overwrite. A retry that would otherwise double a score stops instead. | `docs/GRADING-PROTOCOL.md` |
| `needs_human` blocks the export and the send, and counts as open | A page that could not be read is not a zero. Blocking is the only way to guarantee nobody posts a grade that was never decided. | `docs/GRADING-PROTOCOL.md` |
| A student on no submission keeps an empty cell, still after every check passes | Whether a non-submission is a zero is a grading decision. An engine that writes 0 on its own is deciding grading policy. | `docs/GRADEBOOK.md` |
| `report csv` writes `grades/grades.csv`, never the roster | The export is evidence of what came in. There is no flag that writes over it, so the one unrecoverable mistake cannot be made. | `docs/GRADEBOOK.md` |
| The engine never creates a gradebook column | Canvas matches an imported CSV on the assignment id inside the header. A column created here would carry a made-up id and import nothing, silently. | `docs/GRADEBOOK.md` |
| A rubric scaffold is refused until `--total` is given | A scaffold that validates invites being graded with. The refusal names the one thing to set. | `docs/RUBRIC-FORMAT.md` |
| Deduction bands are written as positive numbers (`points = 12` for a `-12.0 Points` row) | The file stores the deduction, not the residual; the minus sign is the screen's presentation. Storing `-12` would make the score arithmetic depend on the sign of a config value. | `docs/RUBRIC-FORMAT.md` |
| Evidence is mandatory even when a score looks obvious | "Obvious" is the judgement a later reviewer cannot check. A page or a quote is what makes a score defensible a year later. | `docs/RUBRIC-FORMAT.md` |
| An incomplete mapping stops the export instead of writing what it has | A blank column looks exactly like a column of zeros. Half a gradebook is worse than no gradebook because it gets imported. | `docs/GRADEBOOK.md` |
| `submissions check` lists students who did not submit but does not fail | That is a fact about the class, not a defect in the folder. Failing on it would train people to ignore the check. | `docs/GRADING-PROTOCOL.md` |
| `roster/mapping.csv` sits at the folder root, not inside `.eyeliner/` | It is the one file a TA may need to fix by hand when a PDF was mapped to the wrong person. Hidden in a config folder, it is the last place anyone looks. It is not called `submissions.csv` because that reads like part of `submissions/`. | `docs/POLICY.md` |
| A `checkpoints` or `combine` record carries the parts it used, not just the sum | A score alone cannot say which checkpoint or band produced it, so a person cannot toggle a part without the base set and a report cannot show it. The ids are checked against the rubric and the score. | `docs/RUBRIC-FORMAT.md` |
| A person replaces a parts set; the engine never infers the change from a number | The judgment is the set, not a delta. Replacing it keeps every value one the item allows and leaves the old record in `supersedes`. | `docs/GRADING-PROTOCOL.md` |
| `canvas send` requires `--regenerate` or `--no-regenerate` | A stale report attached to a student is silent and unfixable after the fact, but a post-processed page is a deliberate artifact. Regeneration stays available and is not hidden behind a default; the send says which choice it made. | `docs/REPORTS.md` |
| `canvas send` never posts a grade | Grades travel through the CSV, where a TA can read the whole column before importing. Two write paths to one number eventually disagree. | `docs/REPORTS.md` |
| One report per student, not one per group | Each student opens their own submission and expects their own file. The group members' copies are identical by construction, because they are rendered from the same submission records. | `docs/REPORTS.md` |
| `grade check` also fails on mapping problems | A clean ledger over an unmapped PDF is not a clean run: someone's grade is missing and the check would otherwise say OK. | `docs/GRADING-PROTOCOL.md` |
| The protocol lives in `.eyeliner/AGENTS.md` and the root `AGENTS.md` is only a pointer | Agents look at the root first, but two full copies drift. One canonical file next to the policy, one stable pointer. | `AGENTS.md` |
| Rubric item ids are slugs and must never be renamed | Every ledger record keys on the id. A rename orphans scores rather than moving them, and the validator will report the orphan instead of guessing. | `docs/RUBRIC-FORMAT.md` |
| An unknown key anywhere in a policy is fatal | A misspelled `feedback_dir` that is silently ignored is a setting the author believes is in force. Refusing is the only honest answer. | `docs/POLICY.md` |
| The scaffold is two half items in one group, not one whole item | A single item worth the whole total teaches a shape no exam uses; two items show what to copy without asking how many questions the exam has. | `docs/RUBRIC-FORMAT.md` |
| The scaffold stops at `missing` and `correct` | The five-band vocabulary is one course's wording. Shipping it would bake a rubric language into the engine, so the user adds the bands their rubric actually has. | `docs/RUBRIC-FORMAT.md` |
| Evidence cites the PDF's page index, not the number printed on the paper | A scan carries two numbers and only one is stable; the reviewer opens the file, so the file's index is what they can act on, and the printed number is mentioned beside it when it differs. | `docs/RUBRIC-FORMAT.md` |
| The capability check is a sentence in the protocol, not a command | The engine cannot test what an agent's tools can do; the smallest honest check is the agent answering two questions about one file, and stopping if it cannot. | `AGENTS.md` |
| Grading stays single-writer | Nothing locks the ledger or the mapping, and a lock would add a failure mode a killed process leaves behind. `grade status` tells a resumed run where to start, and a fan-out runner hands out submissions while recording in one process. | `docs/GRADING-PROTOCOL.md` |
| Two stamps per record, `shape` and `text` | "The score set changed" and "the words changed" cost different amounts: the first can invalidate a score, the second only asks for a second look. One hash would force a re-grade for a typo. | `docs/GRADING-PROTOCOL.md` |
| A changed `shape` blocks `report csv`; a changed `text` only warns | Fail closed where the score may no longer be legal, and stay out of the way where it still is. | `docs/GRADING-PROTOCOL.md` |
| An item that moved without a `version` bump is an error | Two readings of one ledger are otherwise indistinguishable; the message names the bump that should have happened. | `docs/RUBRIC-FORMAT.md` |
| `--confirm` is a record of its own, not a bare `--resolve` | A reader has to tell "re-scored" from "looked, and kept"; the two mean different things to a student who asks. | `docs/GRADING-PROTOCOL.md` |
| A resolution is a new record, not a rewrite | Append-only is the property that makes a score defensible a year later. The new line names what it replaces, so "who closed this and on what evidence" is a query, not a diff. | `docs/GRADING-PROTOCOL.md` |
| `id` is computed for a ledger written before the field existed | A 0.3.0 ledger still has to be resoluble. The handle is a function of fields that never change after the line is written, so nothing has to be rewritten. | `src/eyeliner/scoring.py` |
| `uncovered` is a status of its own, not an `excluded` note | "The rubric does not cover this" and "this does not apply" are different facts, and a reviewer deciding whether to fix the rubric needs to tell them apart. | `docs/GRADING-PROTOCOL.md` |
| The input is `roster/roster.csv` and the output is `grades/grades.csv` | The export is evidence of what came in. Separate directories make "what came in" and "what went out" impossible to confuse, and the output can no longer sit on top of the evidence. | `docs/GRADEBOOK.md` |
| `mapping.csv` lives in `roster/`, not at the root | It joins a PDF to a student in the roster; one directory then holds everything that says who is in this assignment. | `docs/POLICY.md` |
| `init` creates `submissions/`, `roster/` and `grades/` | A TA's first command should either work or say what is missing; an empty scaffold is a better failure than a missing folder discovered one `exit 2` at a time. | `docs/QUICKSTART.md` |
| No fallback for a 0.2.0 folder's root `grades.csv` | Reading two layouts would mean two answers to "where is the export". One breaking release, with the move written down, is cheaper than a permanent ambiguity. | `CHANGELOG.md` |
| A score already in the roster and absent from the ledger is left alone, not graded | A person's score and the engine's score are two judgments; the roster one came first, and the export is a copy, so leaving it costs nothing while grading it would replace it silently. | `docs/GRADEBOOK.md` |
| `keep` leaves a whole submission when any member conflicts | One PDF carries one total. Filling the blank members of a conflicting group would give one hand-in two different scores; naming the divergence is the honest result. | `docs/GRADEBOOK.md` |
| Report templates are block-level `string.Template`, not a template language | The table and the item sections are the part that must not be omitted; everything around them is wording. A full template language would put loops and conditionals between the ledger and a student's page, and add a dependency the engine does not need. | `docs/REPORTS.md` |
| A configured report template that is broken stops the run | A student's page is not a place to fall back silently from a typo. Exit `2` before any file is written is cheaper than a missing evidence section found after the send. | `docs/REPORTS.md` |
| A kept conflict gets no report and no Canvas comment | The report explains the ledger's total, and that total is not the grade that stands in the gradebook. Sending it would contradict the CSV. | `docs/GRADEBOOK.md`, `docs/REPORTS.md` |
| `grade status` lists a preexisting submission apart from open work | It is not work: the ledger was never asked about it. Putting it in `submissions` would make an agent spend a run re-grading a scored hand-in. | `docs/GRADING-PROTOCOL.md` |
| `rubric add-item` writes nothing when the file no longer adds up | A rubric whose items and total disagree makes every grade wrong in the same way; `--total` is the deliberate way to accept a new total, and a refusal is the cheap one. | `docs/RUBRIC-FORMAT.md`, `tests/test_cli.py` |

## 2. Rejected approaches (do not reopen without a new reason)

- Per-student scores inside a group. The hand-in is the unit of judgement; splitting it invites
  arguments about contribution the rubric does not measure. Reopen only if a class starts grading
  individual contributions inside a group.
- Editing `roster/roster.csv` in place by default. A failed run would cost the download, and the download is
  the only copy of the gradebook before Canvas sees it.
- Letting an agent write `grades/scores.jsonl` directly. Every rule in the engine assumes the writer
  went through `grade record`; a hand-written line would be found later by `grade check`, but only
  after it had been trusted.
- Deriving the mapping from PDF file names. The names are submission ids, not logins. Anything derived
  there would be a guess dressed as a mapping.
- Reading submitters off the cover page automatically (OCR). Deferred, not rejected forever: it needs
  a confidence story, and today an ambiguous name must reach a human.
- Posting grades through the Canvas API. The CSV import is an audit step a TA can inspect; an API that
  posts directly removes the last place a human looks.
- Keeping a second, per-submission report page beside the per-student reports. Two renderings of one
  ledger drift, and the second one is never read by anyone who does not already have the first.
- Anonymizing logins (`S001`, `S002`) as the first draft did. The PDFs carry names, the report must
  name the student, and the mapping becomes a second identity system to maintain.
- A flag that bypasses validation for one unusual score. The way to award an unusual score is to fix
  the rubric; a bypass flag is how a rubric quietly stops being the source of truth.
- Auto-triggering a grading run when a PDF appears in `submissions/`. It needs API keys, a cost cap and
  retry policy, and it removes the moment where a human decides the run should start.
- Storing the mapping inside the ledger. The mapping is needed before the first score exists, and it
  survives a rubric edit that invalidates scores.
- Sharding the ledger per submission so several agents could grade at once. The first real run graded 39
  PDFs, 315 records, in a single session in about 26 minutes: no context was lost, no writer contended,
  and a shard would have bought nothing while costing a folder layout and a migration.
- A batch `grade record --from FILE`. Twelve calls per hand-in cost seconds, and the reading is the work;
  batching would save the cheapest part of a run. The numbers that would reopen it are a run that stops
  mid-PDF often enough for the re-recording to hurt.
- Validating `p.N` against the file's real page count. It reverses "the engine reads no PDF" for a string
  check, and it needs a parser that survives encrypted and linearized files; the convention plus a
  reviewer's eye is cheaper than that.
- Embedding a PDF library so the engine reads the scans itself. Rendering and OCR are the agent's job;
  a library here would imply the engine is judging the work rather than checking the judgement.
- Detecting a stale roster from the file's mtime. A roster is a snapshot: a score entered in Canvas
  after the export is invisible whatever the file's date says, and a warning that fires on the wrong
  files trains people to ignore it.
- Filling every row of the target column with 0 before grading. It hides the difference between "not
  graded yet" and "graded as zero", which is the distinction the whole design protects.

## 3. Process conventions

- Work moves in one direction: a plan file lives in `runbook/discussions/` before the decision, moves
  to `runbook/next_steps/` after it, and is deleted when the owner confirms the work landed. A plan
  that survives its work is a lie about what is next.
- Exit codes: `0` clean, `1` the check ran and found something, `2` the command could not start (bad
  policy, bad gradebook, bad column), `3` only `canvas send` (could not run). `1` and `2` never mean
  clean, and no command turns one into the other.
- Every refusal names the file, the key and the line when there is one. A message that only says
  "invalid" is a bug in the message.
- Tests use invented identities (`alice`, `bob`, `carol`, `dave`); no real login, name, section or
  Canvas id is written into this repo.
- A release changes the version in `__version__`, the two manifests, and every place a page names
  the released tag (`git grep -nE 'v?[0-9]+\.[0-9]+\.[0-9]+'` finds them: the install lines and the
  `requirements-dev.txt` example in `README.md`, the install and `# prints` lines in
  `docs/QUICKSTART.md`, the sentence beginning "If pip says it cannot find" in `docs/QUICKSTART.md`,
  and the publish line). Hits that name a past version on purpose — CHANGELOG headings and migration
  notes, ordinary minimum-version lines — are left alone, except the scaffold's
  `assignment.engine` in `src/eyeliner/templates/eyeliner.toml`: it is the minimum the engine
  enforces and names the release that wrote the policy, so it is bumped with the release, and a
  folder from a release needs at least that tag. A behavior change needs a `CHANGELOG.md` entry with
  the migration a grader has to perform; a docs-only change does not. The pins in grading folders'
  `requirements-dev.txt` live outside this repository and are bumped by hand.
- Document file names under `docs/` are upper case (extension stays `.md`).
- The engine is harness-agnostic. `AGENTS.md` is the entry point for any agent; the Claude Code plugin
  is a convenience and may be deleted without changing the protocol.
- Decisions about *why* a rule exists go here; the mechanism goes in the document the row points at;
  the day-to-day order of work goes in `docs/GRADING-PROTOCOL.md`.

## 4. Direction

- Grades travel by CSV; reasons travel by Canvas comment. The two never merge into one channel.
- One score per hand-in. Group members share it; no instructor has asked for anything else.
- The rubric is the only source of what a score may be. A handout is documentation, and when it
  disagrees with the TOML, the TOML wins and the handout is the bug.
- Fail closed over partial results, in every command, including the ones that only read.
- The engine stays free of page rendering and OCR. Agents read scans; the engine checks what they
  decided and refuses what cannot be defended.
- Deferred, not rejected: PDF page splitting, automatic cover-page extraction, re-grading after a
  rubric edit, and a similarity check between submissions.
