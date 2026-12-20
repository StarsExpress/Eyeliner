/**
 * Eyeliner bundle: contributes the `eyeliner-grading` and `eyeliner-rubric` skills to every session,
 * so a grading folder only has to carry its own `.eyeliner/rubric.toml`.
 *
 * The bodies are copies of the skill files under `plugin/skills/`; `tests/test_dsh_bundle.py` keeps
 * the two pairs identical, the same way the tests keep `AGENTS.md` and its template identical.
 *
 * @module @eyeliner/dsh-plugin-eyeliner
 */

import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const PROVIDER_NAME = 'eyeliner'
/** `BUNDLED_SKILL_RANK` from `@deepseek-ai/dsh-skill`; below the project roots so a repo copy wins. */
const BUNDLED_SKILL_RANK = 600
const INVOCATION = { modelInvocable: true, userInvocable: true }

const SKILLS = [
  {
    name: 'eyeliner-grading',
    description:
      'Grade scanned or handwritten assignment PDFs against a rubric with eyeliner. Use when asked to grade written work, score scanned submissions, map submissions to students, fill a rubric, or export grades to a Canvas gradebook. Enforces evidence-backed, rubric-enumerated scores, one hand-in at a time.',
  },
  {
    name: 'eyeliner-rubric',
    description:
      'Author, validate, or change a eyeliner rubric (`.eyeliner/rubric.toml`). Use when asked to write a grading rubric, translate a Gradescope manual rubric or a prose rubric into data, adjust point values, add an item, or diagnose why `eyeliner rubric check` fails.',
  },
]

function describe(skill) {
  const folder = new URL(`../assets/skills/${skill.name}/`, import.meta.url)

  return {
    name: skill.name,
    description: skill.description,
    invocation: INVOCATION,
    provider: PROVIDER_NAME,
    source: 'bundled',
    resourceBase: { kind: 'directory', path: fileURLToPath(folder) },
    rank: BUNDLED_SKILL_RANK,
    locator: new URL('SKILL.md', folder),
  }
}

const provider = {
  name: PROVIDER_NAME,
  list: () => Promise.resolve(SKILLS.map(describe)),
  async get(candidate) {
    const skill = SKILLS.find((entry) => entry.name === candidate.name)

    if (!skill) {
      return undefined
    }

    const found = describe(skill)

    return {
      name: found.name,
      description: found.description,
      invocation: found.invocation,
      provider: found.provider,
      source: found.source,
      resourceBase: found.resourceBase,
      content: await readFile(found.locator, 'utf8'),
    }
  },
}

/** Cordis plugin name. */
export const name = 'skill-eyeliner'
/** Service required by the provider. */
export const inject = ['skills']

/** Register the bundled Eyeliner skill provider on `ctx.skills`. */
export function apply(ctx) {
  ctx.skills.registerProvider(() => provider)
}
