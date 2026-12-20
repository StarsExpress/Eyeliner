---
description: Fill one gradebook column, write the per-student grading reports, and dry-run the Canvas send.
allowed-tools: Bash(eyeliner grade:*), Bash(eyeliner report:*)
argument-hint: [column name]
---

Only run this after `eyeliner grade check` is clean. If it is not, stop and report the problems
instead; a gradebook filled from an incomplete ledger is a wrong gradebook.

1. `eyeliner grade check` — must exit 0.
2. `eyeliner report docs` — then read two reports (one complete submission, one with an item at
   0) and confirm every score has its evidence and its reason.
3. `eyeliner report csv --column "<the column>"` — use `$ARGUMENTS` when given, otherwise the
   column named in the policy. Report the exact file written.
4. Re-read the written file: the same number of rows, the header rows unchanged, scores only in the
   named column, and blank cells only for students who did not submit.
5. `eyeliner report docs` — confirm one `grade_report.md` and one `grade_report.json` per student
   under `grades/reports/`, and read one: it must name the student, show the total, and give the
   evidence and the reason for every item.
6. `eyeliner canvas send --regenerate` — this is a dry run. Report who would receive a report and how
   many are already sent. The command requires `--regenerate` or `--no-regenerate`; use the latter only
   when the human says the reports were post-processed. Do not add `--execute` unless the human asked
   for it.

Report: the file path, the column name, how many students were scored, how many were left blank, and
anything that looks anomalous (a total of 0, a blank row for a student you believe submitted).
