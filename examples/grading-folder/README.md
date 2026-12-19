# An example grading folder

This is the shape `eyeliner init` expects to find, with invented data: every student, name, login and
Canvas id below belongs to nobody, and the roster's one assignment column is the same fake
`Essay 1 Written (1234568)` the rest of this repository uses.

```
examples/grading-folder/
├── README.md               this page
├── .eyeliner/
│   └── rubric.toml         what each point is for — 40 points, all five item modes
├── roster/
│   ├── roster.csv          the Canvas export: three header rows, one assignment column
│   └── mapping.csv         submission,login — which students are on which PDF
├── submissions/            one PDF per hand-in (empty here: PDFs are not committed)
└── grades/                 the output
```

`init` creates `.eyeliner/eyeliner.toml`, `.eyeliner/AGENTS.md`, the root `AGENTS.md`, `submissions/`
and `grades/`; this folder only carries the three files a person has to bring.

## Using it

1. Copy `roster/`, `.eyeliner/rubric.toml` and `README.md` into a new assignment folder.
2. Put the real Canvas export at `roster/roster.csv`, overwriting the fake one.
3. Put one PDF per hand-in into `submissions/`, named by its submission id (`1001.pdf`).
4. Run `eyeliner init --total <the assignment's total>` to fill in the rest.
5. Replace `roster/mapping.csv` with the students you read off each cover page, or let an agent write it
   with `eyeliner submissions map`.
6. Edit the rubric until `eyeliner rubric check` passes for the real assignment.

The roster keeps more than one assignment column when the export has more than one; `--column` picks the
one this folder fills.
