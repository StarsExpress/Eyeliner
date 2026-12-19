---
description: Validate the rubric, the gradebook and the submission mapping before grading.
allowed-tools: Bash(eyeliner rubric:*), Bash(eyeliner submissions:*), Bash(eyeliner gradebook:*), Bash(eyeliner policy:*)
argument-hint: [grading folder]
---

Check that this assignment is ready to grade. Run in order and stop at the first failure:

1. `eyeliner policy show` — confirm `assignment.id`, `gradebook.path`/`column`, and the
   `submissions` paths are the ones you expect.
2. `eyeliner rubric check` — must pass. If it fails, report the exact error and stop.
3. `eyeliner gradebook columns` — confirm the assignment's column exists and note its points
   possible. If it is missing, say so and stop: the engine will not create it.
4. `eyeliner submissions check` — must pass. Report every unmapped PDF, every login that is not in
   the gradebook, every student on two PDFs, and every student who did not submit.
5. `eyeliner rubric show` — render it back and confirm the item list, groups and total match the
   assignment handout.

If a grading folder was given as `$ARGUMENTS`, pass it with `--root`.

Summarise in four lines: rubric total and item count, number of PDFs, students covered, and whether
the run is ready to grade. Do not grade or map anything in this command.
