---
description: Validate the ledger and show per-submission totals.
allowed-tools: Bash(eyeliner grade:*), Bash(eyeliner submissions:*)
argument-hint: [grading folder]
---

Read the ledger and report its state. Do not change any score.

1. `eyeliner submissions check` — list any PDF that is still unmapped before looking at scores.
2. `eyeliner grade check` — if it fails, list every problem verbatim, grouped by submission, and
   say which are `needs_human` (a question for a human) versus mechanical (a missing item, an
   unsupported point value, a duplicate).
3. `eyeliner grade summary` — report the totals, each submission's members, and every submission
   that is not `complete`.

Finish with: submissions graded, submissions complete, submissions open, and the ids waiting on a
human with the question each one needs answered.

If a grading folder was given as `$ARGUMENTS`, pass it with `--root`.
