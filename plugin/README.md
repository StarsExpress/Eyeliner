# The Eyeliner plugin

> [!NOTE]
> This plugin is optional and specific to Claude Code. Every other agent — ChatGPT, DeepSeek, Gemini,
> a desktop app — should start from [`../AGENTS.md`](../AGENTS.md), which carries the same protocol
> without needing a plugin system.

The engine (`eyeliner`) enforces the rules; this plugin teaches Claude Code to work inside them
without having to be told twice. It is a standard Claude Code plugin: a manifest, two skills and
three commands.

```
plugin/
├── .claude-plugin/plugin.json
├── commands/
│   ├── rubric-check.md      /eyeliner:rubric-check
│   ├── grade-check.md       /eyeliner:grade-check
│   └── report.md            /eyeliner:report
└── skills/
    ├── eyeliner-grading/SKILL.md
    └── eyeliner-rubric/SKILL.md
```

## What each piece is for

| piece | loaded when | does |
| --- | --- | --- |
| `eyeliner-grading` skill | the agent is asked to grade scanned work | the full protocol: context checks, name → login mapping, one PDF at a time, evidence first, `grade record`, `needs_human` vs zero |
| `eyeliner-rubric` skill | the agent is asked to write or change a rubric | modes (levels, checkpoints, deductions, binary, range), the validator's rules, porting a Gradescope manual rubric, what to do after an edit |
| `/eyeliner:rubric-check` | a human runs it before grading | validates policy, rubric, gradebook column and submission mapping |
| `/eyeliner:grade-check` | a human runs it on a partial ledger | lists problems grouped by submission, reports totals and members |
| `/eyeliner:report` | a human runs it at the end | fills one column, writes the per-student grading reports, and dry-runs the Canvas attachment |

The skills carry the judgement; the commands are repeatable checkpoints. Neither writes a score the
engine would refuse — `eyeliner grade record` is the only writer, and it validates before it
appends.

## Install

If you are grading rather than maintaining, start with `docs/QUICKSTART.md` instead of this page.

The repository is its own marketplace:

```text
/plugin marketplace add StarsExpress/Eyeliner
/plugin install eyeliner@eyeliner
```

Or load it for one session from the repo root, without installing:

```text
claude --plugin-dir ./plugin
```

The plugin assumes `eyeliner` is on `PATH` (see the repo README, "Install") and that the current
folder is a grading folder: `roster/roster.csv`, `submissions/`, `roster/mapping.csv` and `.eyeliner/`.

## Using it

```
/eyeliner:rubric-check
/eyeliner:grade-check
/eyeliner:report "Essay 1 Written"
```

Then ask, in plain language, for the work:

> Map every PDF in `submissions/` to its students, then grade them against `.eyeliner/rubric.toml`.

The agent should: check the rubric and mapping, read each PDF's cover page, resolve every name with
`gradebook find`, record the mapping, grade one hand-in at a time with `eyeliner grade record`,
and report the ones it had to leave `needs_human`. If it starts writing scores without a page or a
quote, or maps an ambiguous name without asking, stop it — those are the two things this design exists
to prevent.

## Why the plugin is separate from the engine

The engine must be installable and testable without an agent, and an agent must be able to grade
without trusting its own memory of the rules. Keeping the protocol in a skill means a new grader — a
TA on a laptop, a different model, a script — reads the same instructions as the first one, and the
checks in `eyeliner` hold regardless of what the agent believes.
