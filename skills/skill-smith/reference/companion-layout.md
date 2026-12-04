# Companion Layout

Read this when a skill first keeps anything, when changing what it stores, when creating or
reviewing a companion, or when retiring companion files. DATA rules themselves are in the
fleet-guards checkout's `docs/DATA_BOUNDARY.md`; the compiler and the resolver are its
`tools/layout.py`, whose grammar summary is `docs/STORAGE_CONTRACT.md`, "Version 2". Repositories
that have not migrated keep `storage.contract.json` (version 1 in the same document).

## 1. The Companion

A companion is the PRIVATE repository `<skill>-config` that holds what its skill keeps: the owner's
configuration, credentials and everything a real run must not lose. The skill's `layout.json`, at
the tool repository root, is the only definition of what may live there, and `config.schema.json`
the only definition of configuration values. A companion never defines its own layout.

- GitHub description: `Private companion data for <skill>.` Visibility PRIVATE before the first
  real file is pushed.
- DATA lives only there, found through `fleet_guards.runtime`, with no in-repo fallback.
- A skill that keeps nothing has no `layout.json` and no companion.

Every companion has the same top level; a skill fills only what its operations need.

| Place | Location | What Goes There |
|---|---|---|
| `config` | `config/` | Owner-written settings, validated by `config.schema.json`; the skill never writes them |
| `secrets` | `secrets/` | Credentials, never printed; each declares `track` and `recovery` |
| `data` | `data/` | Everything else the skill keeps, as nodes named by what they are |
| `branches.<name>` | worktree `<companion>/.git/<name>` | State that never rolls back (section 5) |
| `local` | `%LOCALAPPDATA%/skill-local/<skill>-<id8>/` | Losable caches, logs and scratch |

- **Local means losable.** A sole copy of an observation, user content or evidence is a `data` node.
  `<id8>` is the first 8 hex characters of the sha256 of the resolved companion root, so a rehearsal
  clone never shares local files with production.
- **Rebuildable is an attribute.** A node with `rebuild` can be recreated by that command; a node
  without it must be preserved.
- **Skeleton files:** `README.md` and `.gitignore` (both generated), `.companion` (one line, the
  skill name) and `.skill-config.json` (the stamp: skill, `schema_version`, release, and the private
  `recovery.<address>` locators). Optional, selected in `companion.optional`:
  `automation/tasks.local.json` (the skill ships scheduled tasks) and `notes/` (the owner's
  free-form notes, never read by the skill).
- **Reserved at the root:** `config`, `secrets`, `data`, `notes`, `automation`, `README.md`,
  `.git*`, `.companion`, `.skill-config.json`. A top-level data node with `"pinned": true` sits at
  the companion root instead of `data/`; use it only where a reader outside the skill's code fixes
  the path, such as a send gate.

## 2. layout.json

```json
{"layout_version": 2, "skill": "price-watch",
 "companion": {
  "config": {"nodes": {"settings": {"path": "settings.json", "format": "json",
    "description": "Watchlist, thresholds and alert channel."}}},
  "data": {"nodes": {
   "observations": {"path": "observations", "entry": "{machine}/{month}.jsonl", "format": "jsonl",
     "params": {"month": "\\d{4}-\\d{2}"}, "description": "Every price seen: product, price, stock, time."},
   "reports": {"path": "reports", "entry": "{week}.md", "params": {"week": "\\d{4}-W\\d{2}"},
     "rebuild": "pw.py report --week {week}", "description": "Weekly summary for the owner."},
   "cursor": {"path": "cursor.json", "format": "json", "description": "Where the last scan stopped."}}},
  "optional": ["automation"]},
 "branches": {"alert-state": {"description": "Alert marks that never roll back.", "nodes": {
   "alert-marks": {"path": "hwm.d", "entry": "{machine}.json", "description": "Highest alert sent per machine."}}}},
 "local": {"nodes": {
   "pages": {"path": "pages", "type": "tree", "description": "Fetched pages; refetchable, never evidence."}}}}
```

`layout_version` versions the grammar only; the companion's version is the stamp's
`schema_version`. The JSON Schema is
[assets/companion/layout.schema.json](../assets/companion/layout.schema.json); the empty skeleton is
[assets/companion/layout.skeleton.json](../assets/companion/layout.skeleton.json).

A node's key is its **address** (`[a-z0-9-]`, unique in the layout). Code uses addresses; the tree
decides where they live.

| Shape | Keys | Owns |
|---|---|---|
| file | `path` | One file |
| collection | `path`, `entry`, `params` | Its directory; one file per entry (`entry` may contain `/`) |
| each-group | `path`, `each`, `params`, `nodes` | Its directory; one folder per unit, holding the named child nodes |
| tree | `path`, `"type": "tree"` | Its directory; contents opaque |
| group | `nodes`, optional `path` | Other nodes |

A collection suits homogeneous entries (monthly observation files); an each-group suits a unit made
of distinct parts (one run with its plan, journal and report). Children inherit the each-group's
parameters: `lay.path("run-journal", run="r1")` is `data/runs/r1/journal.jsonl`.

Other keys, and no more: `description` (required on every leaf, each-group, tree and branch),
`format` (`json`, `jsonl`, `md`, `text`, `lines`, `xlsx`, `sqlite`, `binary`), `schema` (domain
schema of a non-config file), `writer` (`skill` by default, `owner` or `importer`; config is always
`owner`), `rebuild`, `protect` (retirement never selects it), `pinned`, and on secrets `type: tree`
(a directory store), `track` (`versioned` in the private history, or `local`, ignored and
machine-specific) and `recovery`
(`credential-store`, `re-login`, `provision` or `never-regenerate`; the concrete locator lives in the
stamp, never in a public file).

**Descriptions are public.** `layout.json` ships in the public tool repository: synthetic examples
only, no real names, services, accounts, private tooling or values.

**Parameters.** `params` maps a name to a canonical regex: one-case classes only (no `.`, `\w`, `\S`,
negated classes or ignore-case), never matching `/`, `\` or a dot segment; adjacent parameters need
a literal separator the first cannot match. `{machine}` is built in: its value is
`CLAUDE_MACHINE_ID`, `legacy` covers history whose writer is unknown, and a path with `{machine}` is
a lane (one writer per file, readers merge the lanes). Any other skill-written file has one writer
at a time.

**Ownership.** Every file has exactly one owner. A collection, each-group or tree owns its
directory; no other node may sit inside it. Paths compare after NFC normalization and case folding;
skeleton paths and `.git` are never claimed. Branch and local nodes stay inside their root after
`realpath`. `fleet_guards`' compiler refuses a layout that breaks a rule and names the address.

**Joining config.** `config.schema.json` maps each document, asset and stored secret to a node, one
way: `"documents": {"settings": {"node": "settings"}}`, secret sources `node:<address>#KEY`. A
document or asset names a config node, or a node under a pinned data node when an outside reader
fixes its path. A config collection has exactly one parameter, its map key. Generated docs show which schema reads which node.

## 3. Designing the Tree

Design from the skill, never by tracing an existing companion.

1. **Account.** From SKILL.md alone, list each promised operation. For each: what must survive a
   restart, who writes and reads it, what it can be rebuilt from, what happens when two machines run
   it, and the inputs it reads but never writes.
2. **Smallest tree.** Derive nodes named by domain; each answers a line of the account. Units of
   distinct parts become each-groups.
3. **Missed obligations.** Read code and files only now. A historical file changes the tree only
   after its requirement is restated as an operation; every reader that dereferences a stored path
   counts.
4. **Map every existing file** to a node or a disposition (move, rewrite, merge, delete, retire),
   recorded with the account in skill-smith's companion under `data/design/<skill>/`.

`scaffold_skill.py --questions` prints these questions; its `storage` answer becomes the tree.

## 4. Reaching Files by Address

```python
from fleet_guards.runtime import layout
lay = layout(source_root=REPO)                       # compiles REPO/layout.json, finds the companion
lay.path("cursor")                                   # pure computation, no disk access
lay.read_path("observations", machine="legacy", month="2026-11")  # Path, or None if absent
lay.write_path("observations", month="2026-12")      # binds {machine}; creates the parent directory
for path, params in lay.entries("observations"): ...
lay.owner(abs_path)                                  # (address, params, rest) or None
```

- `read_path` returns None when the file or the companion is absent; everything else raises
  `LayoutError` or, for a missing or foreign branch worktree, `BranchError`. A missing branch is
  never read as empty.
- `write_path` refuses `owner` and `importer` nodes and every config node, and writes lanes only to
  this machine.
- Companion root: an explicit `companion=`, then `<SKILL>_CONFIG`, then the proven sibling.
  `<SKILL>_DATA_DIR` is refused with a rename instruction.
- Appends, locks and transactions stay with the writer.
- Launchers: `python -m fleet_guards.layout_cli path <repo> <address> [name=value ...] [--write]`.

## 5. State That Must Not Roll Back

A high-water mark that detects a truncated ledger, or a counter that is never reissued, cannot live
on `main`: one revert would lower it with the data it guards.

- Declare it under `branches.<name>` and keep it on an orphan branch of the companion itself, checked
  out at `<companion>/.git/<name>`: `git -C <companion> worktree add .git/<name> <name>` after a fetch,
  or `worktree add --orphan -b <name> .git/<name>` on a fresh install. Never a separate repository.
- Writes are atomic and monotonic: a write that would lower the value is refused, naming both values.
- Sync only moves the branch forward: fetch without `+`, fast-forward or merge only other machines'
  files, refuse a remote change to this machine's own file, push as a plain fast-forward.
- Every machine that writes the branch also syncs it; name each machine's file with `{machine}`.

## 6. Generated Files

```bash
python scripts/companion_readme.py <tool-repo> <companion>          # README.md and .gitignore
python scripts/companion_readme.py <tool-repo> <companion> --check  # report drift, exit 1
```

The README carries the companion badges, `## Configuration` (documents, assets and secrets with
setup commands), `## Layout` (the indented tree with descriptions, roots, pinned nodes and the
config join, then the skeleton), sync and privacy, and `## Tasks` when tasks are declared. It links
the tool repository only when both share a GitHub owner. The `.gitignore` is the transient set plus
each `track: local` secret. Files no node owns are listed as UNOWNED; nothing is deleted. A tool
repository's `DATA.md`, when selected, carries the same tree in its `layout` block
(`render_docs.py`); READMEs link it and never copy it. `check_conformance.py` reports a stale
companion README or `.gitignore` and unowned files as WARN, and `--inventory` lists companion path
literals still in code.

## 7. Migrating a Companion

A layout change is a transition in `skills/<dir>/config/migrations.json` with `"kind": "layout"`,
`"layout": "vN.json"` (a frozen copy of the target `layout.json` under `config/layouts/`, never edited
after release), and the declared `data_moves` (`from`, `to`) and `data_deletes`. A `from` whose last
segment holds `*` within a name (`exports/*.json.gz`, with a `to` ending in `/`) moves every tracked
file in that folder whose name matches and keeps each name, so a migration never lists real file
names; the expanded moves are written only to the clone's `plan.json`. A description edit
is not a transition. A fresh companion is stamped at the current version directly.

`config_cli.py migrate` prints the plan; `--apply` writes the `.gitignore` from the target layout
first, then the stamp and `.companion`, moves with `git mv`, deletes with `git rm`, refuses when a
tracked file would match the new ignore rules, and stages without committing. A move whose
destination exists and whose source is gone is already done, so an interrupted apply resumes; a
destination beside its source stops. Regenerate the README, review `git diff --cached`, and commit
through the companion's hooks (never `--no-verify`).

A clone omits untracked and ignored files, so each machine keeps its own workspace in
`<companion>/.git/skill-migrate/v<from>-v<to>/`, never pushed. `migrate --inventory-local` writes
`local-map.json` there: every untracked companion file and every machine-local file with its size
and sha256 (never a value), and the stamp at that moment. `--apply` records it itself, then writes
`plan.json`, copies each file it rewrites or removes into `preimages/` and logs every step in
`progress.jsonl`. A transition's `local_moves` (`from`, `to`; a `*` segment matches one segment, a
`local:` target lands under the machine-local root) say where untracked files go; `data_moves` apply
to them too. Another machine runs `migrate --inventory-local` before it pulls the migration commit,
then pulls and runs `migrate --apply --local-only`, which moves each recorded file whose bytes still
match and reports a changed file, an occupied destination and a file no node owns for the owner to
move by hand. `migrate --finish` deletes the workspace once every machine has finished.

Cut over with every writer paused (scheduled tasks, resident processes and the nightly companion
sync), install the new fleet-guards and skill-smith first on every machine that writes, rewrite
launchers and outside readers to addresses, then resume and confirm the next run wrote to the new
node. Before the first new write, a send or a branch advance, rollback is a revert of the migration
commit; after it, repair forward. Branch state is never reverted. Repositories under an active
history-rewrite freeze, and frozen repositories, are not migrated.

## 8. Retirement

`scripts/storage_contract.py` inventories a companion and retires explicitly reviewed, inactive
files. Under `layout.json` each node is an artifact; config, secrets, pinned and `protect` nodes are
never retired, and branch and local nodes are outside the inventory.

```bash
python skills/skill-smith/scripts/storage_contract.py validate --repo SOURCE
python skills/skill-smith/scripts/storage_contract.py check --repo SOURCE --companion PRIVATE_COMPANION --json
python skills/skill-smith/scripts/storage_contract.py plan --repo SOURCE --companion PRIVATE_COMPANION --path data/cache/obsolete --reason "..." --inactive-evidence "..."
python skills/skill-smith/scripts/storage_contract.py apply --repo SOURCE --companion PRIVATE_COMPANION --plan PLAN --approve-sha256 SHA256
```

- Select concrete paths with `--path`, or `--paths-file` (a JSON array, at most 10,000 paths and
  1 MiB). Wildcards, duplicates and overlapping paths are refused. On Windows a plan holds at most
  10,000 snapshot rows and a 16 MiB native request; review narrower batches when it does not fit.
- `plan` prints JSON and saves nothing. Keep the current selection and plan in skill-smith's local
  `retirement-plans` node; review the paths, reason, inactivity evidence and snapshots, then approve
  the exact file SHA256. Inactivity is an operator assertion, never inferred from age.
- Apply re-verifies the companion, the declaration and every file hash, refuses protected, unowned
  and ambiguous items, active markers, links and nested repositories, and removes single leaves only.
  A failure mid-way is reported; inspect and plan again.
- A recovery index that maps deduplicated targets to retained anchors is a preserved deliverable of
  the maintenance that made it. Recovery-index v1 is gzip-compressed UTF-8 JSON with
  `schema_version: 1`, `anchors` (`[group, retain_path, bytes, sha256]`) and `targets`
  (`[group, target_path, anchor_index]`), each target verified byte-identical before removal.

Exit 0 means the operation passed, 1 a failed or unobserved requirement, 2 a usage error.

## 9. Skill-Smith's Own Companion

Skill-smith's tree is its [layout.json](../../../layout.json). The fleet check writes the
`fleet-status` node; `fleet_check.py --print-status-path` prints it, and `scripts/fleet-verdict.ps1`
reads it for another task's digest. The four owner-maintained `runtime` nodes are read by an outside
profile sync through `--runtime-policy`, `--capability-snapshot`, `--overlay-resource-roots` and
`--role-equivalence`; keep explicit empty maps while that sync references them, and never guess a
missing selector, resource root or equivalence.
