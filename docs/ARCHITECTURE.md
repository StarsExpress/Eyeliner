# Architecture

> **Load when:** you need to know how the pieces connect — which command reads what, what one grade
> becomes on disk, and where a run stops — before changing one of them. The rules live in
> [GRADING-PROTOCOL.md](GRADING-PROTOCOL.md), the reasons in [DECISIONS.md](DECISIONS.md), the file
> formats in [RUBRIC-FORMAT.md](RUBRIC-FORMAT.md) and [POLICY.md](POLICY.md).

## 1. The folder at rest

Five inputs, three outputs, and nothing else. The agent is not in this picture yet.

```mermaid
flowchart TB
    subgraph inputs["what a grader hands over"]
        G["roster/roster.csv<br/>every student, every column"]
        S["submissions/<br/>one PDF per hand-in"]
        M["roster/mapping.csv<br/>submission,login"]
        R[".eyeliner/rubric.toml<br/>what each point is for"]
        P[".eyeliner/eyeliner.toml<br/>where everything lives"]
    end

    subgraph engine["eyeliner"]
        E["policy / rubric / gradebook<br/>submissions / scoring"]
    end

    subgraph outputs["what comes out"]
        L["grades/scores.jsonl<br/>one line per submission and item"]
        F["grades/grades.csv<br/>one column of the export"]
        D["grades/reports/LOGIN/<br/>grade_report.md + .json"]
    end

    P --> E
    R --> E
    G --> E
    S --> E
    M --> E
    E --> L
    L --> F
    L --> D
```

`roster/mapping.csv` and the rubric are the only files the engine trusts without checking a shape it did not
write: the mapping is written by `submissions map`, the rubric by a human, and each is validated on
load.

## 2. One grading run, end to end

The agent does the reading; the CLI does the deciding about whether a score is allowed. The
grader presses start and, later, `--execute`.

```mermaid
sequenceDiagram
    autonumber
    participant Grader
    participant Agent
    participant CLI as eyeliner
    participant FS as the folder

    Grader->>Agent: "Grade submissions/ against .eyeliner/rubric.toml"
    Agent->>CLI: rubric check
    CLI->>FS: read .eyeliner/rubric.toml
    Agent->>CLI: rubric show
    CLI-->>Agent: every item and the scores it allows

    Agent->>CLI: submissions check
    CLI->>FS: read submissions/, roster/mapping.csv, roster/roster.csv

    loop every unmapped PDF
        Agent->>Agent: read page 1, note the names
        Agent->>CLI: gradebook find "Name"
        CLI-->>Agent: one login, or several (then ask)
        Agent->>CLI: submissions map ID --student login ...
        CLI->>FS: rewrite roster/mapping.csv
    end

    loop every PDF, one at a time
        Agent->>Agent: read the pages, find the evidence
        Agent->>CLI: grade record --submission ID --item ID --points N ...
        CLI->>CLI: validate against rubric and mapping
        CLI->>FS: append grades/scores.jsonl
    end

    Agent->>CLI: grade check
    Agent->>CLI: report csv / report docs
    CLI->>FS: grades/grades.csv, grades/reports/

    Grader->>CLI: canvas send --regenerate --execute
    CLI->>FS: attach each report, update the state file
```

## 3. Where a run stops

Every arrow downwards is a command; every ✗ is a refusal with a one-line reason. Nothing here is a
warning — a half-finished run is not a run.

```mermaid
flowchart TD
    A["rubric check"] -->|"items do not add up"| X1["stop: fix the rubric"]
    A --> B["submissions check"]
    B -->|"a PDF has no students<br/>a login is unknown<br/>a student is on two PDFs"| X2["stop: fix roster/mapping.csv"]
    B --> C["grade record<br/>one item, one PDF"]
    C -->|"score not in the item's set"| X3["stop: pick an allowed score"]
    C -->|"scored without evidence"| X4["stop: cite the page"]
    C -->|"ok"| D["append to scores.jsonl"]
    D --> C
    C --> E["grade check"]
    E -->|"missing item, needs_human, duplicate"| X5["stop: finish or resolve"]
    E -->|"clean"| F["report csv"]
    F -->|"mapping still incomplete"| X6["stop: nothing is written"]
    F -->|"ok"| G["grades/grades.csv"]
    E --> H["report docs"]
    H --> I["grades/reports/"]
    I --> J["canvas send --regenerate --execute"]
    J -->|"unfinished, no assignment id, no token"| X7["stop: nothing is posted"]
    J -->|"ok"| K["one comment per student"]
```

## 4. What one submission becomes

A hand-in is graded once and fans out. Two students, two gradebook cells, two reports — all from the
same set of ledger records.

```mermaid
flowchart LR
    PDF["submissions/1001.pdf"] --> MAP["roster/mapping.csv<br/>1001 → alice, bob"]
    MAP --> REC["scores.jsonl<br/>records keyed by 1001"]
    REC --> TOT["total, 28 / 40"]
    TOT --> A["roster/roster.csv row: alice"]
    TOT --> B["roster/roster.csv row: bob"]
    TOT --> RA["reports/alice/"]
    TOT --> RB["reports/bob/"]
    RA --> CA["Canvas: alice's submission"]
    RB --> CB["Canvas: bob's submission"]
```

The two reports are byte-identical except for the name at the top, because they are rendered from the
same records. That is the point of keying the ledger on the hand-in.

## 5. Module map

`rubric` and `policy` are leaves; `cli` is the only module that knows about all of them. There are no
cycles, and no module reads a file another module owns.

```mermaid
flowchart BT
    cli["cli"]
    canvas["canvas"]
    report["report<br/>(fills the column)"]
    reports["reports<br/>(one page per student)"]
    scoring["scoring"]
    submissions["submissions"]
    gradebook["gradebook"]
    rubric["rubric"]
    policy["policy"]

    cli --> canvas
    cli --> report
    cli --> reports
    cli --> scoring
    cli --> submissions
    cli --> gradebook
    cli --> rubric
    cli --> policy

    canvas --> reports
    canvas --> scoring
    canvas --> gradebook

    reports --> scoring
    reports --> gradebook
    report --> scoring
    report --> gradebook

    scoring --> rubric
    scoring --> submissions
    submissions --> gradebook
    gradebook --> rubric
```

`templates/` holds the three files `init` writes (`eyeliner.toml`, `rubric.toml`, `AGENTS.md`); the
first two are text with one placeholder (`__TOTAL__`), the third is the same file as the repository's
root `AGENTS.md`, and a test keeps the two identical.

## 6. Things that are easy to break from one side only

- **A rubric item id.** The ledger keys on it. Renaming `thesis` orphans every record for that item and
  `grade check` reports them; it does not migrate them.
- **The mapping after grading.** Changing which students are on a PDF changes who receives the score
  and the report the next time `report csv` or `canvas send` runs. Nothing is retroactive.
- **The gradebook column.** The name is used only at export and send, so switching columns is safe —
  but the header's Canvas assignment id is what `canvas send` comments on, and a column id that does
  not match the real one comments on the wrong assignment.
- **Reports.** They are always derived; deleting `grades/reports/` loses nothing. The ledger is the
  only state.
- **The policy.** An unknown key stops every command, including `rubric show`, so a stale key that
  used to be valid (`feedback_dir`) turns into a refusal rather than being ignored.
- **AGENTS.md.** The repository copy and the packaged copy are compared by a test; editing one without
  the other fails the suite.
