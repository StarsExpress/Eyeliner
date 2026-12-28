# This repository's formats

Worked examples for Eyeliner: `main` is the trunk, a change arrives as a pull request from a
short-lived branch, and every change lands as one squashed commit. The shapes below are the ones
`contour check` accepts here; `.contour/policy.toml` is still the authority.

## Commit

```
feat: pinned the trunk, the branch names and the squash landing.

Co-authored-by: DeepSeek <noreply@deepseek.com>
```

A subject is conventional: one of `branch.types` (`feat`, `fix`, `refactor`, `chore`, `docs`, `test`,
`perf`, `build`, `ci`), a colon, and a summary of at most 72 characters. A scope is allowed but never
required, so `chore(ci): ...` and `fix(canvas): ...` both pass.

**A subject ends with a period**, and so does every paragraph and every bullet in a pull request
(`add_period` is `"require"` throughout). That is the one rule easiest to forget when writing by hand.

A body is optional (`commits.body_required = []`). When a commit needs one, keep it to a single
`What` paragraph in the past tense: what changed, not why it was worth changing. The reasoning, the
tests and the risk belong to the pull request, and under a squash that body is the one that lands.

An agent signs what it wrote with a `Co-authored-by:` line
(`commits.agent_coauthor = "require"`). `commits.agents` lists the accepted emails —
`noreply@deepseek.com` and `noreply@z.ai` — so a DeepSeek or a GLM session may sign. A trailer is not
prose, so it takes no period.

A commit goes to a side branch, never straight to `main` (`allow_direct_to_default = false`); it
reaches the trunk by being squashed into one commit there.

## Squash commit

```
feat: pinned the trunk, the branch names and the squash landing.

### Why
The repository had no gate of its own, so a commit could land in any style and
nothing but a reader would notice.

### Changes
- Added `.contour/policy.toml`, which decides the trunk, the branch names and the landing.
- Added `.contour/FORMATS.md`, so an agent reads this repository's shapes instead of the shipped ones.

### Tests
- `contour check` -> no violations.
- `blusher check .` -> clean, 21 file(s) checked.
- `pytest -q` -> 131 passed.

### Risk
Both tools install from their own repositories at a pinned tag, so a network-less
CI run cannot install them.

Co-authored-by: DeepSeek <noreply@deepseek.com>
```

`merges.method = "squash"` and `merges.message_subject = "{title}"`: the commit that lands on `main`
carries the pull request's title as its subject and the pull request's body as its body. One change,
one commit — no merge commit, and no branch history on the trunk. The body is shaped by
`prs.body_sections`, so the four sections above are the squash body as well as the pull request's.

**An agent may merge on request** (`agent_may_merge = "on_request"`): it merges the pull request a
human names and asks for, and never one it chose itself.

## Pull request

Title:

```
feat: pinned the trunk, the branch names and the squash landing.
```

Body:

```
### Why
The repository had no gate of its own, so a commit could land in any style and
nothing but a reader would notice.

### Changes
- Added `.contour/policy.toml`, which decides the trunk, the branch names and the landing.
- Added `.contour/FORMATS.md`, so an agent reads this repository's shapes instead of the shipped ones.

### Tests
- `contour check` -> no violations.
- `blusher check .` -> clean, 21 file(s) checked.
- `pytest -q` -> 131 passed.

### Risk
Both tools install from their own repositories at a pinned tag, so a network-less
CI run cannot install them.

Co-authored-by: DeepSeek <noreply@deepseek.com>
```

The title is the commit subject (`prs.title = "commit_subject"`), period included; the body starts at
its first section heading. Copy the two blocks separately, so the title is never written twice.
`contour check --message <file> --as pr` still reads one file: the title on line 1, a blank line, then
the body. The body's sections are `prs.body_sections`: Why, Changes, Tests, Risk. `###` is this
repository's own choice; the shipped template writes `##`. The base is `main`.

The split of work is deliberate: the pull request explains **why**, the squashed commit records
**what**, and `Tests` names the command and its outcome rather than claiming the change is fine.

## Branches

```
chore/devops-gates
feat/gradebook-column-report
fix/canvas-base-url
docs/plugin-paths
```

`main` is the trunk, and there is no long-lived side branch (`branch.long_lived = []`). Every other
branch is short-lived and follows `branch.naming` — `{type}/{slug}`, with the same types a commit
subject uses. A short-lived branch is deleted once its pull request has landed, so nothing is pushed
to it again after the squash.

## Drafts before review

`work.mode = "in-repo"` and `work.dir = ".contour/work"`: an agent that wants a human to read a change
before it becomes a commit writes the files there. `.contour/work/` is git-ignored, so a draft can
never be mistaken for the change itself.
