# Companion Repositories

Read this when creating a companion, changing what a main repository stores in one, or reviewing a
companion's files. DATA rules themselves are in the fleet-guards checkout's `docs/DATA_BOUNDARY.md`;
the storage contract format is in [storage-contract.md](storage-contract.md).

## What a Companion Is

A companion is a PRIVATE repository that holds the DATA its main repository declares: real run
output, real configuration and the records a writer appends. The main repository's
`storage.contract.json` (or the `data` list of its `.dataclass.json`) is the only definition of what
may live there. The companion never defines its own layout.

## Name and Description

- Repository name: `<main>-config`, or the companion's real name when it predates the convention.
- GitHub description: `Private companion data for <main>.`
- Visibility: PRIVATE, set before the first real file is pushed.

## README

English only, generated, under about 40 lines:

1. `# <companion name>`
2. One line: `Private companion data for <main>.`
3. `## Layout`: a table of Path, What It Holds and Written By, one row per declared artifact,
   taken from `path_pattern`, `purpose` and `producer`.
4. `## Sync and Backup`: one or two lines on committing, pushing and restoring.
5. `## Privacy`: keep the repository PRIVATE and never copy its files into the main repository.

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
  `.gitignore`, `.gitattributes` and `.companion`.
- An undeclared entry is either declared (change the contract in the main repository, then
  regenerate the README) or removed. The generator lists undeclared entries and never deletes.
- Transient files never live in a companion: caches, scratch and staging directories, temporary
  files, lock and stamp files, and logs that are not declared as DATA.
- New companions start with the baseline `.gitignore` from `assets/companion/gitignore.tmpl`; the
  generator writes it when the companion has none and leaves an existing one unchanged.
