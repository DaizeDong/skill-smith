# Repository Layout and Upkeep

Read this before creating, restructuring or releasing a skill repository, and before adding any file
to one. It is the single spec for what a skill repository contains and how each part stays true.
Privacy rules are in the fleet-guards checkout's `docs/DATA_BOUNDARY.md`; companions are in
[companion-repo.md](companion-repo.md).

## 1. Principles

A skill repository is defined by its upkeep, not by its form. Two principles decide what exists and
who keeps it true.

### Principle A: Admission

Admission applies to every independently maintained artifact: a tracked file, a folder, a tool or a
runtime output. A section inside a document inherits that document's admission and lifecycle unless
its upkeep differs materially from the rest.

Each admitted artifact has:

- **A consumer**: a loader or tool that reads it, Claude under a stated load condition, or a person
  at a stated moment (installing, upgrading, citing).
- **A change trigger and an owner of the fix**: the event that makes it wrong, such as a behavior
  change, a dependency change, a release or an external fact changing. The fix happens in the change
  that causes the event, or a named generator performs it. For a record the trigger is "none": it is
  dated and claims no currency.
- **One home**: the single place where the fact it carries is authoritative. Anywhere else links to
  that home or is generated from it.

An artifact that lacks one of these is not created. An artifact that loses one is deleted in the same
change: its feature was retired, its last reader was removed, or a generator replaced it. These are
questions to ask while editing; the answers are not written down in a register.

### Principle B: Three Lifecycles

A file has one primary lifecycle, and that lifecycle decides how it stays correct. Fields a tool
writes, such as a version or a date, are Derived inside any file.

| Lifecycle | Definition | Upkeep Obligation |
|---|---|---|
| **Operating** | States how things work now | Edited in the same change that makes it wrong |
| **Derived** | Produced by an existing tool from its home | Regenerated in the same change that alters its input |
| **Record** | States what was decided, shipped or observed at a date | Dated and never extended; only factual or privacy corrections |

A container can hold records without being one. CHANGELOG is Operating in that a release adds a
section, but each released section is a Record. A worklist is Operating while open and a Record once
closed. Anything that fits none of the three is a placeholder, and Principle A rejects it.

### Consequences

1. **Required paths come from real requirements.** A path is required only by a loader, packaging,
   the privacy contract, the license or the attribution obligation. Everything else earns its place
   through use. The scaffold emits nothing without a consumer: no `.gitkeep`, no empty folder and
   no heading waiting to be filled.
2. **Generate instead of copying.** If a fact must appear in two places, a tool writes the second
   copy or the second place links to the first.
3. **Documentation that rots is worse than none.** A doc with no change trigger owned by a change or
   a generator is deleted, even if it is accurate today.
4. **Plans are not repository artifacts.** A plan moves with the work, not with commits to the skill.
   Plans live in the owner's private planning tools.
5. **Retirement is part of the change.** When a feature goes, everything that existed only for it
   goes in the same series: code, rules, fixtures, tasks and doc lines.
6. **Changing behavior includes changing its instructions.** A behavior change is incomplete until
   every Operating line it makes wrong is edited. A fact that depends on the outside world (prices,
   programs, APIs, laws) is verified at the time of use from its authoritative source, or the claim
   is narrowed to what is known. No hook, score or report polices freshness.

## 2. The Repository

### 2.1 Artifact Table

This is the only table of repository entries. An entry not listed here exists only when Principle A
admits it and 2.2 gives it a place. The third column names the requirement, or the condition under
which the entry is present.

| Entry | Lifecycle | Required By / Present When | Consumer | Change Trigger |
|---|---|---|---|---|
| `README.md` | Operating | GitHub landing page | Installer, visitor | Scope, install or limits change |
| `LICENSE` | Operating | License | GitHub, users | The license changes |
| `.gitignore` | Operating | git | git | A new ignored shape |
| `.githooks/pre-commit`, `pre-push` | Operating | Privacy contract; every repository integrated with fleet-guards | git | The fleet-guards forwarder changes |
| `.dataclass.json` | Operating | Privacy contract | data_boundary | A path is added or reclassified |
| `.claude-plugin/plugin.json` | Operating (version Derived) | Plugin loader | Plugin loader | The manifest changes; `bump_version.py` writes the version |
| `skills/<name>/` | Operating | Skill loader | Claude Code | Behavior change |
| `CHANGELOG.md` | Operating container of Record sections | Every repository with a version | Upgrader | A release (3.1) |
| `CITATION.cff` | Operating (version, date Derived) | Attribution; DaizeDong repositories only | GitHub, citers | `bump_version.py` on release |
| `<data path>.example` | Derived | Privacy contract; one per declared DATA file path | data_boundary, users | `tools/make_fixtures.py`, when a DATA shape changes |
| `config.contract.json` | Operating | The skill has configuration or runtime storage | `check_config_conformance.py`, the config scripts | The config shape changes |
| `storage.contract.json` | Operating | The skill writes companion artifacts | fleet_guards storage_contract | A companion artifact changes |
| `.pii-allow` | Operating | It has at least one entry | pii_guard (missing means empty) | A new exemption, one reason per line |
| `README_CN.md` | Operating | The owner marked the repository Chinese-facing | Chinese reader | The same change as the facts it states |
| `pyproject.toml` or `requirements.txt` | Operating | At most one, read by a stated install step | pip, the README install line | A dependency changes |
| `automation/tasks.json` | Operating | The repository declares scheduled tasks | Scheduler console | A task changes |
| `tools/` | Operating | Repository-maintenance scripts that are actually run, such as `make_fixtures.py` | The owner, the FIXTURE rule | Its own changes |
| `docs/diagrams/` | Operating sources, Derived images | The README embeds a rendered diagram | `render_diagrams.py`, the README | The diagram source changes |
| `.github/workflows/<product>.yml` | Operating | A workflow whose output has a product consumer, such as a published package | That consumer | The build changes |

Inside `skills/<name>/`:

| Entry | Lifecycle | Present When | Consumer | Change Trigger |
|---|---|---|---|---|
| `SKILL.md` | Operating | Always | Claude: L0 every session, L1 on invocation | Behavior change |
| `reference/*.md` | Operating | The material has a load condition distinct from SKILL.md | Claude, on the condition SKILL.md states | That rule changes; deleted when nothing loads it |
| `scripts/` | Operating | The skill runs code | Claude, tasks | Code change; the only script home, none at the root |
| `assets/` | Operating | The skill fills or copies templates | The scripts or steps that fill them | Template change |
| `commands/` | Operating | The plugin exposes slash commands | Plugin loader | Command change |

`plugin.json` fields: `name` is the repository name in kebab-case; `version` is semver; `description`
is one paragraph of trigger situations, at most 180 characters for skills built here; `author.name`
is the repository owner; `homepage` is `https://github.com/<owner>/<repo>`; `license` is `MIT`;
`keywords` end with `"skill"`.

### 2.2 Folders

A folder exists only when a consumer needs that path: a loader (`.claude-plugin/`, `skills/<name>/`,
`commands/`), git (`.githooks/`), the scheduler (`automation/`), a package or glob reader (a Python
package, `docs/diagrams/`), or a role listed in 2.1 (`scripts/`, `reference/`, `assets/`, `tools/`).

Otherwise files stay together. A file without such a folder lives with its reader: a schema beside
the script that reads it, a dataset beside its renderer, a lone file in a subfolder merged into the
parent. Splitting is allowed only when it removes a demonstrated reading or execution cost.

Short procedures stay in SKILL.md. Material moves to `reference/` because it has a distinct load
condition, never for length alone. Most small skills have no `reference/`.

### 2.3 One Home per Fact

| Fact | Home | Everywhere Else |
|---|---|---|
| What the skill is and is not, install, limits | README | Link |
| Why it behaves as it does (invariants and current rationale) | SKILL.md L1, or the `reference/` file for that step | README links; no hand-copied bullets |
| How to run each step | SKILL.md, then `reference/` | README links; no command tables |
| Config fields and defaults | `config.contract.json` | Prose explains workflows that use the fields without restating them |
| Which repository paths are TOOL, FIXTURE or DATA | `.dataclass.json` | Never restated |
| The companion's artifact layout | `storage.contract.json` | README gives one line and a link |
| Version | `plugin.json` | `bump_version.py` writes CITATION, the CHANGELOG heading and the tag |
| Provenance (DaizeDong) | `CITATION.cff` | `apply_provenance.py` writes the badge and the Acknowledgements block |
| Fleet-wide rules (data classes, companion contract, this layout) | fleet-guards `docs/DATA_BOUNDARY.md` and this file | Never copied into a skill repository |
| Example input or output | `tools/make_fixtures.py` output, synthetic only | A README may show a short synthetic excerpt with placeholder values (`user1@example.com`, `AcmeCorp`); it carries no authoritative fact and is the one allowed duplication |
| External facts (prices, programs, rules) | The external authoritative source | The skill names the source and how to verify it; a snapshot is kept only when a step compares against history, and it is dated |
| Plans | Owner's private planning tools | Nowhere in a skill repository |
| Session records (briefs, evaluations, sweeps) that have a reader | The companion, under a dated path | Nowhere public; records without a reader are deleted |

`.dataclass.json` and `storage.contract.json` have distinct jobs: classifying public-repository paths
versus laying out the companion.

A multi-skill repository keeps a sub-skill only when a user, agent or loader needs its independent
entrypoint: its own trigger, tool policy or execution context. A helper that only supplies reading
material to an orchestrator becomes a `reference/` file of that orchestrator. Collapsing a sub-skill
moves every existing trigger into the orchestrator's description.

### 2.4 Layers Inside a Skill

| Layer | Where | Holds Only | Cost |
|---|---|---|---|
| L0 | frontmatter `description` | Trigger conditions, at most 180 characters | Paid every session |
| L1 | `SKILL.md` body | Invariants, the step table and the load condition of each reference | Paid every call |
| L2 | `reference/<topic>.md` | The single full statement of one step's method | Loaded on demand |

- L0 test: a model that has never read the skill can decide from the description alone whether to
  call it. No capability lists, boasts or version markers.
- L1 names references only with their load condition ("to do X, read `reference/x.md`"); every file
  it names exists, and a reference nothing loads is deleted.
- A sentence in L1 that also lives in L2 is replaced by a pointer.
- Rules are written in the present tense, as if they had always read that way. History goes only
  into released CHANGELOG sections.

### 2.5 Language and Prose

Each file has one authority language. README is English by default. A SKILL.md uses whichever
single language its triggers use.

- `README_CN.md` exists only for a repository the owner marks Chinese-facing. It is a short card:
  purpose, why, an install link and a link to the authority, with no tables or command blocks.
  Because it states so few facts, the change that touches one of them edits it in the same commit.
- The provenance block is the only derived text in both READMEs.
- A diagram is language-neutral or exists in the authority language only.
- Headings, table headers and labels use Title Case; sentences use sentence case.
- Published prose carries no en or em dash; ASCII `-` stays legal for code, flags, names, versions
  and ranges. The pre-commit shim runs fleet-style `dash_guard.py --staged --added-only`; `--fix`
  rewrites a spaced dash to `, ` and a range to `A to B`. Renderers that publish model text
  normalize with `re.sub(r"\s*[–—―]+\s*", ", ", s)`.

### 2.6 README

The README states what the skill is and is not, how to install it, its limits and links to SKILL.md
and the contracts. It may carry a short synthetic excerpt. It holds no philosophy essay, command
table, roadmap or section skeleton: those facts have homes elsewhere (2.3). Badges are allowed when
they carry a fact a visitor needs (license, provenance); none carries a version.

### 2.7 Provenance (DaizeDong Repositories Only)

A skill repository built with skill-smith and owned by DaizeDong carries one mark:

1. `CITATION.cff` (`cff-version: 1.2.0`) for the repository, with a `references` entry for
   skill-smith whose author is `alias: DaizeDong`. This is the home of the fact.
2. A `Built with skill-smith` README badge linking `https://github.com/DaizeDong/skill-smith`.
3. A short `## Acknowledgements and Citation` section (`## 致谢与引用` in a README_CN card) naming
   skill-smith and pointing to `CITATION.cff`.
4. `LICENSE` stays the repository's own.

`python scripts/apply_provenance.py <repo>` writes parts 2 and 3 from the target's CITATION.cff and
adds part 1 when missing (`--dry-run` lists changes). It refuses any repository whose origin owner is
not DaizeDong; repositories on other accounts never mention skill-smith or DaizeDong. Conformance
reports a missing mark as WARN.

## 3. Lifecycles in Practice

### 3.1 Releases and CHANGELOG

CHANGELOG holds released sections only. There is no `## Unreleased` section.

- **Trigger.** A release ships whenever a push changes distributable behavior: code, SKILL.md or
  `reference/` instructions, triggers, commands, or the config or storage contract. README-only
  edits, internal refactors with no behavior change and repository cleanup do not release.
- **Version semantics.** Patch: a fix to existing behavior. Minor: new or changed behavior or
  triggers that keep existing use working. Major: removed behavior or triggers, or an incompatible
  change to the config or storage contract.
- **Procedure**, run by the agent that made the change, before that push:
  1. Find the previous release boundary, its `v<x.y.z>` tag.
  2. Write the notes from that diff into a file: user-visible behavior, present tense, no incident
     narration.
  3. Run `python scripts/bump_version.py <repo> <patch|minor|major> --notes <file>`. In one commit it
     writes `plugin.json`, `pyproject.toml` and CITATION when present, and the CHANGELOG section, then
     tags that commit `v<x.y.z>`. It refuses notes with no substance and a dirty version site.
  4. Push the commits and the tag together, within the push authorization the repository already has.
- **Baseline.** Existing tags and released sections are kept. A repository with no `v` tag gets its
  first tag through a baseline release whose section names the baseline commit: "Changes since
  `<sha>`; earlier history is in git." Older release history is not reconstructed.
- **Released sections are Records.** They may be corrected for a false claim or a privacy problem.
  They never gain entries.

### 3.2 Records

Records are dated and claim no currency. The only records a public repository holds are its released
CHANGELOG sections. Everything else of that kind (briefs, evaluations, sweeps, metric snapshots)
either goes to the companion under a dated path because someone will read it, or is deleted. Current
rationale is not a record; it is Operating and lives in SKILL.md L1 or `reference/`.

### 3.3 Derived Content

Derived content stays correct only if it is regenerated, so the obligation sits on the change that
alters its input. Where a generator has a check mode, that change runs it by hand. Derived content
stays small: one rendered copy at most, and none where a link works.

## 4. Maintenance

### 4.1 The Loop

1. **Behavior change.** Change the code or rule and every Operating line it makes wrong (SKILL.md,
   reference, README, contract). Regenerate any Derived copy whose input changed.
2. **Retirement.** Remove the feature and everything that existed only for it. First search the
   declared consumers: the fleet repositories, every `automation/tasks.json`, the owner's scripts
   directory, and the skill's own SKILL.md and reference steps (a script named in a step is in use).
   If the search finds no consumer, delete. If it finds positive evidence of an outside caller that
   cannot be resolved in the session, keep the artifact and list it in the open worklist the session
   works from. An artifact is never kept only because an unknown caller might exist.
3. **Release.** When 3.1 triggers. The release commit holds only the version sites, the CHANGELOG
   section and CITATION.

### 4.2 Skill-Smith Tools

| Tool | What It Does | Consumer |
|---|---|---|
| `scripts/scaffold_skill.py` | Emits the requirement-driven rows of 2.1 plus the conditional rows the intake selects, each with real content | SKILL.md create step |
| `scripts/bump_version.py` | Writes the version sites and the CHANGELOG section from `--notes`, commits and tags | The release procedure (3.1) |
| `scripts/apply_provenance.py` | Writes the badge and Acknowledgements block from the target's CITATION.cff | Scaffold and migration, DaizeDong repositories only |
| `scripts/check_conformance.py` | Checks SKILL.md metadata and size, shard pointers, `plugin.json` fields, version agreement, contract validity and placeholder text, and runs the fleet-guards privacy checks | SKILL.md acceptance step; the daily read-only `SkillSmithFleetCheck` |
| `scripts/dedup_check.py`, `scripts/budget_check.py` | Find overlapping skills; measure the whole-library description budget | SKILL.md create step |
| `tools/make_fixtures.py` | Generates synthetic FIXTURE files | The FIXTURE rule |
| `tools/render_diagrams.py` | Renders `docs/diagrams/*.dot` for a target repository: `python <skill-smith checkout>/tools/render_diagrams.py <repo>` | Any repository whose README embeds a diagram |
| `scripts/fleet_check.py`, `scripts/set_repo_metadata.py`, `scripts/check_remote_conformance.py` | Fleet listing; GitHub repository metadata and its verification | `SkillSmithFleetCheck`; the publish step |

Placeholder detection has one home, `check_conformance.py`. The privacy hooks are protected and are
not maintenance diagnostics; nothing here adds to them.
