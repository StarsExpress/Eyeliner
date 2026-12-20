# The policy file

`<grading folder>/.eyeliner/eyeliner.toml`. Policy files are looked for from the folder you run in,
upwards; the nearest file wins key by key and farther files act as defaults, so a semester root can
hold shared values. The schema with defaults is `SCHEMA` in `src/eyeliner/policy.py`.

`eyeliner policy show` prints the merged result, which is what every command actually reads.

## `[assignment]`

| key | default | meaning |
| --- | --- | --- |
| `id` | **required** | the assignment this policy grades |
| `engine` | `""` | minimum `eyeliner` version, as `>=0.12.0`; a policy written for a newer engine stops here |
| `total_points` | `0` | `0` means "take it from the rubric"; any other value must equal the rubric's total |

## `[rubric]`

| key | default | meaning |
| --- | --- | --- |
| `path` | `.eyeliner/rubric.toml` | the rubric, inside the grading folder |

## `[gradebook]`

| key | default | meaning |
| --- | --- | --- |
| `path` | `roster/roster.csv` | the Canvas export a grader downloaded |
| `column` | `""` | the assignment's column, by name or unique fragment; `--column` wins |
| `existing` | `number` | what counts as a score already in that column: `number` (a cell that parses as a number), `any` (any non-empty cell, markers included), `none` (ignore the column) |
| `existing_conflict` | `refuse` | what the export does when such a value disagrees with the ledger: `refuse` writes nothing and lists the cells, `report` fills the column and prints what it replaced, `keep` leaves every cell that counts as a value under `existing` and prints what it kept (a conflicting submission is left whole) |

The column is matched against the export's header, ignoring case and surrounding spaces. A missing,
ambiguous or computed column is refused with the candidates listed; see `docs/GRADEBOOK.md`.

## `[submissions]`

| key | default | meaning |
| --- | --- | --- |
| `dir` | `submissions` | one PDF per hand-in; the file name (without `.pdf`) is the submission id |
| `mapping` | `roster/mapping.csv` | `submission,login` — which students are on which PDF |

The mapping is written by `eyeliner submissions map` after a grader reads the cover page. It is
the only place a PDF meets a person, and it is checked before anything is scored.

## `[grading]`

| key | default | meaning |
| --- | --- | --- |
| `ledger` | `grades/scores.jsonl` | the append-only score file, one record per submission and item |
| `require_evidence` | `true` | refuse a `scored` record with no evidence when the item asks for it |
| `require_all_items` | `true` | refuse `grade check` while any submission is missing an item |
| `allow_partial_credit` | `true` | reserved; a `false` that contradicts a `levels` rubric is not enforced yet |

## `[report]`

| key | default | meaning |
| --- | --- | --- |
| `out` | `grades/grades.csv` | where the filled gradebook goes when `--out` is not given |
| `reports_dir` | `grades/reports` | one `<login>/grade_report.md` and `.json` per student |
| `template` | `""` | optional Markdown page for the report, inside the folder; empty uses the built-in page |

## `[canvas]`

| key | default | meaning |
| --- | --- | --- |
| `base_url` | `""` | the Canvas instance, e.g. `https://<your-school>.instructure.com`; `canvas send` refuses until this is set |
| `course_id` | `0` | the Canvas course id; `canvas send --course-id` wins |
| `state` | `grades/.eyeliner_canvas_state.json` | which login was last sent with which total |
| `message` | `""` | text prepended to the posted comment; must contain `{total}` when set |
| `delay_seconds` | `1` | pause between posts, so a large class does not hammer Canvas |

Nothing else in the engine needs a Canvas URL: the CSV path is offline, and `report docs` writes the
same reports without one. Only `canvas send` reads this section.

## What a bad policy does

| mistake | result |
| --- | --- |
| no `.eyeliner/eyeliner.toml` anywhere above | exit 2, "no policy" |
| an unknown key, or a value of the wrong type | exit 2, naming the key and the file |
| a path that is absolute or contains `..` | exit 2: everything the engine touches stays inside the folder |
| `assignment.engine` newer than the installed version | exit 2, with the version to install |
| `assignment.total_points` disagreeing with the rubric | exit 2, when the rubric is loaded |

Nothing here is a warning. A policy that half-works is a grading run that half-works.
