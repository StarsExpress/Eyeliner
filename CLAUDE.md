# CLAUDE.md

This folder is two things at once, and they are read differently.

**To change this repository**, start at [`runbook/README.md`](runbook/README.md). That is the entry
point for maintenance: the invariants and what enforces each, the three gates, the release steps, and
the worked commit and pull-request shapes in [`.contour/FORMATS.md`](.contour/FORMATS.md).

**To grade a folder with this tool**, read [AGENTS.md](AGENTS.md) first and follow it exactly — it is
the grading protocol for a grading folder, and it applies there whether or not the Claude Code plugin
is loaded. `AGENTS.md` is a product: it ships into grading folders and a test keeps it byte-identical
to `src/eyeliner/templates/AGENTS.md`, which is why it is not the maintenance entry point.

The plugin under [`plugin/`](plugin/README.md) is optional: it adds `/eyeliner:*` commands and loads
the same protocol as a skill. Nothing in AGENTS.md depends on it.
