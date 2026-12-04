# Configuration Standard

Read this when a skill first reads a setting, when changing `config.schema.json` or
`migrations.json`, or when converting a repository that still has `config.contract.json`.

## 0. Decision

The main repository defines in advance the configuration its skill accepts, as one JSON Schema
derived from the skill's capabilities, never from the owner's files. Each value is a choice the user
must make, a default the product can safely choose, or something the skill produces. What the skill
produces is state: DATA, never config. **Config is written only by its owner; a skill never writes
its own config.** Real configs reach this shape through versioned migrations shipped in the main
repository.

| Home | Owns |
|---|---|
| `config.schema.json` | Type, default, requiredness, description and override of every value; how documents, assets and secrets are named |
| `layout.json` | Where every companion file lives, with its description, writer and recovery, config files included ([companion-layout.md](companion-layout.md)) |
| `skills/<name>/config/migrations.json` | Every version transition |

The schema and the layout are joined only by node address (`storage.contract.json` artifact ids in a
repository that has not migrated).

## 1. The Schema

`config.schema.json` at the root is JSON Schema 2020-12 with `$id` `urn:skill-config:<skill>`. The
root validates the **effective view**: the view after overrides and defaults. Skill facts sit under
one root keyword, `x-config`, whose shape is [descriptor.schema.json](../assets/config/descriptor.schema.json):
`schema_version`, `skill`, `discovery` (`<SKILL>_CONFIG`, `<skill>-config`), `documents`, `assets`,
`secrets`, `env`, `checks` and `commands`. `commands.cli` names `skills/<dir>/scripts/config_cli.py`; `<dir>` is the
skill directory that holds the loader and `config/migrations.json`, which in a multi-skill plugin is
the entry skill's directory rather than the plugin name. A root-skill repository (SKILL.md at the
repository root) keeps the loader, CLI and `config/migrations.json` under `skills/<skill>/`. A worked example is skill-smith's own
[config.schema.json](../../../config.schema.json).

The schema never repeats a path: each document and asset names its config node
(`{"node": "settings"}`), and each stored secret source is `node:<address>#KEY`. A config node with
an `entry` and exactly one parameter is a **collection**: the parameter is the map key, and the root
property is an `additionalProperties` map. Unmigrated repositories name storage rows instead
(`"artifact"`, `artifact:`); the loader reads both.

### 1.1 Authoring Subset

- **Allowed keywords:** `$schema`, `$id`, `$defs`, local `$ref`, `title`, `description`, `type` (a
  type array such as `["string", "null"]` is the only way to allow null), `properties`,
  `additionalProperties`, `required`, `items`, `minItems`, `maxItems`, `uniqueItems`, `enum`,
  `const`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `minLength`, `maxLength`,
  `pattern`, `format` (annotation only), `default`, `examples` and `x-*`. No combinators,
  `dependent*` or `patternProperties`: a rule that needs one is a cross-field check.
- **Documents** are owner-written JSON files. **Assets** are owner-edited opaque files (`text`,
  `lines` or `jsonl`) with `required` and `description`, reached by `cfg.asset(id)`. **Checks** list
  existing validators as `path:function`, each a pure `(view) -> [message]`; nothing new is added
  there.
- **Leaves:** `x-scope` is `shared`, `per-user`, `per-machine` or `secret`. A leaf has a `default`
  or is in its parent's `required`, never both; `description` is required, `x-doc` adds a paragraph.
  `x-env` and `x-cli` name the single override of a field, never under a collection or an array, and
  the CLI dest is unique. `x-path` is `companion`, `home` (`~` expanded) or `external` (tooling never
  moves or writes it). `scaffold_skill.py --questions` prints this template.
- **Groups:** an object without `x-optional` is always active, listed in its parent's `required`,
  with no default. `x-optional: true` marks a capability that is off while absent.
- **Values:** absence means the default. `null` only where the type allows it and the description
  says what it means. Destinations and identities (channels, recipients, accounts, user agents) never
  get defaults. Examples are synthetic only (`user1@example.com`, `AcmeCorp`, ZIP `10001`); `init`
  never writes one and the loader never uses one. Config documents carry no comments.
- **Versioning:** `schema_version` increases on any change to the accepted shape or to a behavioral
  default.

### 1.2 Stored and Effective Schema

The effective schema is the file as written. The stored schema, which validates a user's sparse
overrides, is the same schema with every `required` removed; without combinators that changes only
requiredness. `set`, `unset`, `init` and `migrate` validate against the stored schema; the loader
and `doctor` against both.

## 2. User Config Layout

### 2.1 Discovery

`fleet_guards.runtime.companion_resolver(...).resolve_config_root(skill, explicit)` decides the
root: `--config-dir`, then `<SKILL>_CONFIG` (both taken on trust), then `<SKILL>_DATA_DIR` only when
its last segment is `data` and its parent proves itself as the companion, then the proven sibling
`<skill>-config` (origin or `.companion` marker), else uninitialized. A skill with `layout.json`
refuses `<SKILL>_DATA_DIR` in `skill_config.resolve_root` with the rename instruction, as `layout()`
does, and its CONFIG.md says so. Every answer lies outside the
source checkout. `init` writes only to a root named by `--config-dir` or `<SKILL>_CONFIG`.

### 2.2 Files

```
<skill>-config/
  .companion            resolver marker, written by init
  .skill-config.json    stamp: {"skill": "...", "schema_version": N, "release": "vX.Y.Z"}
  config/...            config nodes of layout.json: documents and assets (pinned ones at the root)
  secrets/...           secret nodes; `track: local` ones are ignored, `versioned` ones kept
  automation/tasks.local.json
  data/                 the data nodes of layout.json
```

### 2.3 Secrets

A secret is a name in `x-config.secrets` with ordered `sources`: `env:NAME` or
`node:<address>[#KEY]` (KEY in a JSON or `.env` file; `artifact:<id>` before migration). The first present source wins;
`cfg.secret(name)` is the only resolver, inside the run. The loader never runs a program; a launcher
that needs a vault resolves the value and injects env. A field that selects among credentials is
`x-scope: secret` and `$ref: "#/$defs/secret_ref"`, a pattern that admits only those two forms.
One exception: when no launcher runs between the owner's approval and the use (an interactive send that
spends the approval in the same process), the run may resolve a vault reference in-process at the moment
of use. That field is `x-scope: per-user` with a pattern for the vault form, the value never reaches a
stored document, and its `x-doc` records why no launcher can inject it.
Diagnostics name the document, pointer (dynamic segments as `*`), keyword and types, never a value.

## 3. Runtime Loader

`skills/<dir>/scripts/skill_config.py` (read-only) and `config_cli.py` (owner verbs `where`,
`init`, `set`, `unset`, `show`, `doctor`, `migrate`) are Derived copies of
[assets/config](../assets/config/) under the header `generated: skill-config loader v<N>`. Skills
call `load_config(__file__, cli=vars(args))` with `argparse.SUPPRESS` defaults, then `cfg.get`,
`cfg.collection`, `cfg.path`, `cfg.secret`, `cfg.asset` and `cfg.env`.

Load order: resolve and classify the root (the stamp must be current, or behind by identity steps
only), parse present documents, check them against the stored schema, merge declared env then
passed flags (parsed by the field's type; env cannot set null), materialize always-active groups and
fill defaults (objects merge by key, arrays and scalars replace), validate the effective view, run
`checks`, freeze. Failures raise `ConfigError` (with the fix), `Uninitialized` (only read-only
callers may exit 0 on it) or `ConfigVersionError`; scheduled runs exit 75 and write nothing. There is
no fallback to repository files, examples or the home directory. `set` and `unset` change the raw
document only and write it atomically.

## 4. Generated Docs

`scripts/render_docs.py <repo>` renders every Derived block; nobody writes a field table by hand.
CONFIG.md exists exactly when the schema does, with the blocks `config-setup`, `config-documents`,
`config-fields`, `config-assets`, `config-secrets`, `config-env` and `config-versions`; prose around
them covers workflows only. It also renders the README badge block and the CONFIG.md link. SKILL.md
says when to read CONFIG.md. `tools/make_fixtures.py` writes `<file>.example` per document from the
schema's `examples`.

## 5. Versioned Migrations

`classify(root)`: a stamp for another skill is wrong-skill; a stamp is current, behind or ahead; no
stamp with a `legacy_markers` match is legacy; only `.git`, README, `.gitignore`, `.gitattributes`,
`.companion`, `secrets/`, `automation/` and a `data/` with nothing declared is empty; anything else
is unrecognized. `init` works on empty only; `migrate` on legacy (from 0) and behind.

```json
{"transitions": [
  {"from": 0, "to": 1, "kind": "transform", "module": "0001_from_legacy.py", "summary": "Adopt config.schema.json",
   "legacy_markers": ["registry.json"], "sources": ["registry.json"], "retire": ["/schedule"],
   "legacy_env": ["EXAMPLE_SKILL_POLICY"], "data_moves": [{"from": "data/data/eval", "to": "data/eval"}]},
  {"from": 1, "to": 2, "kind": "identity", "summary": "Add optional digest group"},
  {"from": 2, "to": 3, "kind": "transform", "summary": "Raise default min_score",
   "default_changes": [{"pointer": "settings/scoring/min_score", "old": 0.6, "new": 0.7, "existing": "keep"}]}]}
```

- Transitions are contiguous from 0; an intentional no-op is an `identity` step.
- A `module` (in `config/migrations/`) exports a pure `migrate(tree, ctx) -> tree` over
  `{companion path: parsed content}`; a file absent from the result is consumed. `sources` and
  `legacy_markers` may use `*` for one path segment (`products/*/policy.json`), so a migration names
  per-item legacy files without naming a real key; reports print the pattern, never the key.
- `retire` lists source pointers dropped on purpose; every other unmatched source pointer is reported.
- `default_changes`: `keep` writes the old default where the user had no value, `inherit` takes the
  new one. A set `legacy_env` variable whose value no file holds is a conflict; so is an existing
  `data_moves` target. A `data_moves` source may hold `*` in its last segment (`exports/*.json.gz` to
  `data/exports/`) instead of naming each file. Migrations hold no real values or file names; there
  are no down migrations.

`migrate` prints its plan (transitions, file operations, unmatched pointers, moves, set legacy env
names, stored-schema result) and never values. `--apply` needs every path it reads, writes, moves or
removes to be tracked and clean, writes in place, stages with git, never commits, and prints the
undo command and the message `Migrate config to schema N` with `Skill-Release` and
`Previous-Release` trailers (`--previous-release` is required for a legacy companion). The owner
reviews `git diff --cached` and commits. `doctor` reports readiness separately; the first real run in
its own launcher is the readiness that counts.

## 6. Badges and the Companion README

`assets/catalog/catalog.json` `badges` holds the ordered main and companion rows. Main: Claude Code
Skill, Version, License, Config Schema, `.skill-profile.json` `badges[]`, and Built with skill-smith
only on a positive, readable attribution decision for a same-owner repository (an unreadable list
removes it and prints "attribution unresolved"). Companion: companion of the main skill (linked only
when both repositories have the same owner), Private or plain Companion, Config Schema from the
committed stamp, Tasks. `scripts/companion_readme.py` renders the badges and the Configuration,
Layout and Tasks blocks from declarations only; presence and readiness belong to `doctor`.

## 7. `.skill-profile.json`

It replaces a root `profile.json` selection record; its shape is
[skill-profile.schema.json](../assets/catalog/skill-profile.schema.json). A schema's presence is the
positive configuration decision; `configuration` is written only for `none` or `pending`, each with
`why` and `reopen`. `render_docs.py` renames a legacy record whose keys are a subset of selected,
pending and declined; skill data named `profile.json` is never touched.

## 8. Checks (Reports, No New Gates)

`scripts/config_contract.py` checks `x-config` against the descriptor, the root against the
2020-12 metaschema, the keyword subset, every leaf's scope, description and default-or-required,
always-active groups in `required`, unique overrides and none under collections, a config or
secrets node per document, asset and stored secret source with matching collection shape, existing
`checks` paths, and
contiguous migrations ending at `schema_version`. `scripts/check_config_conformance.py <repo>`
reports schema valid, loader current, CONFIG.md current, migrations contiguous and applicability
(N/A for a recorded `none` with no reader; a discrepancy for readers without a schema; `legacy` while
`config.contract.json` remains). `--inventory` lists observed and unresolved readers as a migration
aid, never proof. `check_conformance.py` includes these plus example validation and Derived-block
drift. `bump_version.py` prints schema changes, transitions and changed defaults for the notes and
re-renders the Version and Config Schema badges.

## 9. Converting a Repository

1. Design the schema from capabilities; map every legacy input to a field, asset, secret, DATA or
   retired. Run `--inventory` and close its unresolved list by reading task argv, launchers and
   callers. A setting enters the schema only in the change that makes code read it.
2. Move defaults into the schema (never destinations or identities), wire the loader, set argparse
   to `SUPPRESS`, declare every env var, and move every skill write of a config value into DATA.
3. Write `migrations.json` and its module; change `layout.json` nodes and task argv in the same release.
4. Run `render_docs.py`, then release with `bump_version.py`.
5. Rehearse on a private clone with `--config-dir`: `migrate`, `migrate --apply`, commit, `doctor`,
   one real run.
6. Cut over: record the installed release, pause and drain callers, install the tag, `migrate
   --apply --previous-release <it>`, commit, `companion_readme.py`, commit, push, one real run
   through its launcher, resume.
