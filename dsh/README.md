# DeepSeek Harness bundle

The two Eyeliner skills, as a bundle: `eyeliner-grading` and `eyeliner-rubric` become available in every
DeepSeek Harness session, so a grading folder only has to carry its own `.eyeliner/rubric.toml`.

| File | What it is |
|---|---|
| `package.json` | the bundle manifest; `dsh.bundle.patch` names the row below |
| `cordis.patch.yml` | the row that mounts this package as the `skill-eyeliner` plugin |
| `lib/index.js` | registers both skills on `ctx.skills` |
| `assets/skills/<name>/SKILL.md` | copies of `plugin/skills/<name>/SKILL.md`, kept identical by a test |

## Install

From a checkout of this repository:

```
dsh plugin --profile web add ./dsh
```

The bundle is not published to npm; the command points at a checkout. The engine itself is not part
of the bundle: install it from the tagged release (see the repository README), and a session needs
`eyeliner` on `PATH` for the skills to do anything.

The Claude Code plugin under `plugin/` carries the same two skills plus the three slash commands; this
folder exists so a DeepSeek Harness session finds them without a Claude Code marketplace.
