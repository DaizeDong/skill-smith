# Configuration

Everything skill-smith reads from its private companion. The schema is [config.schema.json](config.schema.json); the blocks below are generated from it, the companion layout and the migrations, and the prose around them covers workflows.

To upgrade a companion after a release, run `python skills/skill-smith/scripts/config_cli.py migrate`, read the plan, then rerun it with `--apply` and commit in the companion.

## First Setup

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `SKILL_SMITH_CONFIG`, then `SKILL_SMITH_DATA_DIR` when it ends in `data`, then a proven sibling `skill-smith-config`.

```bash
python skills/skill-smith/scripts/config_cli.py init --config-dir <private-clone>
python skills/skill-smith/scripts/config_cli.py doctor
```

Optional groups:

- `settings /fleet` is off while absent; turn it on with `set settings /fleet/code_root <value>`.
<!-- /generated:config-setup -->

## Documents

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `settings` | `config/settings.json` | single | always active |
<!-- /generated:config-documents -->

## Fields

<!-- generated:config-fields -->
### `settings`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/fleet` | group | off while absent | | | The daily read-only fleet check; off while absent. A user who never runs scripts/fleet_check.py needs nothing here. |
| `/fleet/code_root` | string | required | per-machine | `--code-root` | Directory whose immediate Git working copies form the fleet; a skill resolving under it counts as the owner's. Path: external. |
| `/fleet/skills_dir` | string | `"~/.claude/skills"` | per-machine | `--skills-dir` | Where installed skills are linked; the junction and budget checks read it. Path: home. |
| `/fleet/max_workers` | integer | `8` | per-machine |  | Concurrent git and gh queries; changes how long the report takes, never what it asks. |
| `/fleet/ci_warn_only` | array of object | `[]` | shared |  | Workflows whose red default-branch run is reported as WARN instead of FAIL, each with the reason printed in its row. |
| `/fleet/ci_warn_only/*/repo` | string | required | shared |  | The repository as owner/name. |
| `/fleet/ci_warn_only/*/workflow` | string | required | shared |  | The workflow file name. |
| `/fleet/ci_warn_only/*/reason` | string | required | shared |  | Why its redness is not actionable here; printed in the row. |
| `/attribution` | group | always active | | | Which repositories carry the Built with skill-smith mark. |
| `/attribution/repos` | array of string | `[]` | shared |  | Repositories, as owner/name, whose README gets the badge and whose CITATION.cff references skill-smith. Empty means no repository is attributed. |

- `/fleet/code_root`: Synthetic example: `"/srv/acmecorp/skills"`.
- `/fleet/ci_warn_only/*/repo`: Synthetic example: `"AcmeCorp/example-skill"`.
- `/fleet/ci_warn_only/*/workflow`: Synthetic example: `"build.yml"`.
- `/fleet/ci_warn_only/*/reason`: Synthetic example: `"The upstream mirror is red until its maintainer rebuilds it."`.
- `/attribution/repos`: scripts/render_docs.py and scripts/apply_provenance.py read this list. When it cannot be read, the badge is left out and the run prints "attribution unresolved"; the next run with a readable list restores it. Only repositories owned by the skill-smith owner are ever marked. Synthetic example: `["AcmeCorp/example-skill"]`.
<!-- /generated:config-fields -->

## Assets

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

## Secrets

<!-- generated:config-secrets -->
No secrets are declared.
<!-- /generated:config-secrets -->

## Environment

<!-- generated:config-env -->
No runtime variables beyond the field overrides above.
<!-- /generated:config-env -->

## Versions

<!-- generated:config-versions -->
- Schema 1 (identity): Adopt config.schema.json; the fleet check reads settings /fleet instead of built-in paths, and the provenance mark follows settings /attribution/repos.
- Schema 2 (layout): Adopt layout.json: the companion follows one tree with a description on every node; superseded fleet reports move from imports/ into data/audits/, and the retirement transaction moves to the machine-local root.
<!-- /generated:config-versions -->
