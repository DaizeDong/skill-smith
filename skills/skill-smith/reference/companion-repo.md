# Companion Repositories

Read this when creating a companion, changing what a main repository stores in one, or reviewing a
companion's files. DATA rules themselves are in the fleet-guards checkout's `docs/DATA_BOUNDARY.md`;
the storage contract format is in [storage-contract.md](storage-contract.md).

## What a Companion Is

A companion is a PRIVATE repository that holds the DATA its main repository declares: real run
output, the owner's configuration and the records a writer appends. The main repository's
`storage.contract.json` (or the `data` list of its `.dataclass.json`) is the only definition of what
may live there, and its `config.schema.json` the only definition of the configuration. The companion
never defines its own layout. Configuration files, the `.companion` marker and the
`.skill-config.json` stamp are written by the skill's `config_cli.py`
([config-spec.md](config-spec.md) section 2).

## Name and Description

- Repository name: `<main>-config`, or the companion's real name when it predates the convention.
- GitHub description: `Private companion data for <main>.`
- Visibility: PRIVATE, set before the first real file is pushed.

## State That Must Not Roll Back

Some state guards the companion's own history: a high-water mark that lets a writer detect a
truncated or reverted ledger, a counter that must never be reissued. If it lived on `main`, one
`git revert` or `git reset` of the companion would lower it together with the data it guards.

- Put it on an orphan branch of the companion itself, named `state/<name>` or `<name>` (for example
  `exit-state`). Never create a separate repository for it: a second clone, remote, restore entry
  and visibility check for a few bytes is exactly the overhead the branch avoids.
- Check the branch out as a linked worktree inside the companion's Git directory, at
  `<companion>/.git/<name>`, so nothing done to the main worktree (reset, revert, checkout,
  `git clean -fdx`) reaches it: `git -C <companion> worktree add .git/<name> <name>` after
  `git -C <companion> fetch origin <name>`, or `git -C <companion> worktree add --orphan -b <name>
  .git/<name>` on a fresh install. A writer that needs no files may use plumbing instead
  (`hash-object`, `mktree`, `commit-tree`, then `update-ref <ref> <new> <old>` as a compare-and-swap).
- Resolve the location from the companion root the resolver returned, never from an environment
  variable or a fallback. A missing branch or worktree, a worktree on another branch, or one that
  belongs to another repository is a refusal, as an uninitialized companion is.
- Writes are atomic (temp file, fsync, rename, or the ref compare-and-swap) and monotonic: a write
  that would lower the value is refused with an error naming both values.
- Sync only moves the branch forward: fetch with a refspec without `+`, take the remote in by
  fast-forward (or by a merge commit when the remote changed only other machines' files), refuse
  when the remote changed this machine's own file, and push as a plain fast-forward. A
  non-fast-forward is an error, never a force.
- Every machine that writes the branch also syncs it, not only the primary. A machine that writes
  marks but never pushes them keeps them only on its own disk: a restore of that machine brings
  back its ledger from `main` without its mark and the writer refuses, and it never sees the other
  machines' marks either. Name each machine's own paths (for example `hwm.d/{machine}`) where the
  nightly sync of every machine reads them.
- Declare the files in the storage contract with `"branch": "<name>"`, paths relative to the
  branch root ([storage-contract.md](storage-contract.md)); the README lists them as
  `<name>:<path>`.

## README

English only, generated from declarations, never from what happens to exist on disk:

1. `# <companion name>`, then the badge block: companion of the main skill, Private (or plain
   Companion), Config Schema from the committed stamp, Tasks.
2. One line: `Private companion data for <main>.` Hand-written purpose lines and runbook pointers
   stay outside the generated markers.
3. `## Configuration`: every declared document, asset and secret with path, purpose, need and setup
   command (when the main repository has `config.schema.json`).
4. `## Layout`: the DATA rows (Path, What It Holds, Written By; rows on a state branch read
   `<branch>:<path>`), then sync and privacy: keep the
   repository PRIVATE and never copy its files into the main repository.
5. `## Tasks`: only when the main repository declares tasks.

Generate it rather than writing it:

```bash
python scripts/companion_readme.py <main-repo> <companion-repo>          # write
python scripts/companion_readme.py <main-repo> <companion-repo> --check  # report only, exit 1 on drift
```

The README links the main repository only when both repositories have the same GitHub owner;
otherwise it names the main repository without an account or URL. Procedures that need more than
the README holds belong in the main repository's documentation, not in the companion.

## Layout Rule

- Every top-level entry is declared by the main repository's contract, or is one of `README.md`,
  `.gitignore`, `.gitattributes` and `.companion`. Render the README after a migration commit so its
  schema badge reads the new stamp.
- An undeclared entry is either declared (change the contract in the main repository, then
  regenerate the README) or removed. The generator lists undeclared entries and never deletes.
- Transient files never live in a companion: caches, scratch and staging directories, temporary
  files, lock and stamp files, and logs that are not declared as DATA.
- New companions start with the baseline `.gitignore` from `assets/companion/gitignore.tmpl`; the
  generator writes it when the companion has none and leaves an existing one unchanged.
