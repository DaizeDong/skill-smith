# Step 3: Scaffold the Minimal Repository

Run `python scripts/dedup_check.py` first (Step 1). High overlap routes to `self-evolve`.

Then, from `skills/skill-smith` in the source checkout:

```bash
python scripts/scaffold_skill.py <name> \
  --description "Use when ... (trigger conditions, at most 180 characters)." \
  --tagline "One line for the README." --topics "domain-a,domain-b" \
  [--owner <github-owner>] [--with-config] [--chinese]
```

It writes only the requirement-driven entries of [repo-layout.md](repo-layout.md) section 2.1, each
with real content from these arguments:

```text
<name>/
  README.md                      what it is, install, license
  LICENSE  .gitignore  CHANGELOG.md
  .githooks/pre-commit, pre-push privacy shims; core.hooksPath is set
  .dataclass.json                path classes, audited empty until a writer exists
  .claude-plugin/plugin.json     version 0.1.0, author and homepage from --owner
  skills/<name>/SKILL.md         frontmatter and the description
  CITATION.cff                   DaizeDong only, with the provenance block in README
```

- `--owner` defaults to DaizeDong. Any other owner gets no CITATION.cff, badge or mention of
  skill-smith or DaizeDong.
- `--with-config` is for a skill that owns per-user settings (API keys, endpoints, a tool registry).
  It adds `config.contract.json`, `storage.contract.json`, `skills/<name>/scripts/` with the generic
  `init_config.py`, `verify_config.py` and `config_runtime.py`, the settings reference
  `skills/<name>/reference/config.md`, and the secrets `.gitignore`. See
  [config-spec.md](config-spec.md); check with `python scripts/check_config_conformance.py <repo> --no-run`.
- `--chinese` adds a README_CN card, only for a repository the owner marked Chinese-facing.
- Everything else (`reference/`, `assets/`, `tools/`, fixtures, contracts) is added when a step or a
  writer first needs it, under Principle A.

The scaffold sets `core.hooksPath`; every other clone runs `git config core.hooksPath .githooks`.
The hooks need `git config fleet.guards` and `fleet.style`. Commit under the identity the identity
table maps to the repository owner.

After the real use (Step 5) passes, commit, tag `v0.1.0` and push with `--follow-tags`. Later
releases follow [repo-layout.md](repo-layout.md) section 3.1.
