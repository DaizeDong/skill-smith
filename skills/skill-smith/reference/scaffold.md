# Step 3: Scaffold From a Profile

Run `python scripts/dedup_check.py` first (Step 1). High overlap routes to `self-evolve`.

## Profile

`python scripts/scaffold_skill.py --questions` prints the profile questions from
`assets/catalog/catalog.json` and the configuration field template. Answer what the research notes settle and ask the author the rest, in one
round. Write the answers to a transient file:

```json
{
  "philosophy": {
    "optimizes_for": "What the skill is for, in one or two sentences.",
    "refuses": "What it will not trade away.",
    "boundaries": "What it does not do, and where those requests go.",
    "principles": [{"rule": "The imperative", "why": "The reason it holds", "rejects": "The alternative it rules out and why"}]
  },
  "answers": {"configuration": {"documents": {"settings": {"required": ["push"], "properties": {"push": {
                  "type": "object", "additionalProperties": false, "required": ["channel"], "description": "Where cards go.",
                  "properties": {"channel": {"type": "string", "x-scope": "per-user", "examples": ["general"],
                                             "description": "Channel that receives cards."}}}}}}},
              "creator_language": "zh-CN",
              "creator_text": {"tagline": "一句话说清它做什么。", "summary": "用中文自然写成的简介。"},
              "external_accounts": "setup needs a provider API key",
              "roadmap": [{"intent": "Planned behavior.", "done": "the real check that closes it"}]}
}
```

`creator_language` is the language the creator writes in (`en` or a key of `languages` in the
catalog); any other language needs `creator_text`, the tagline and summary written natively in it
(Chinese through the haohao-shuohua skill), and the scaffold stops without it. `philosophy` needs at
least one real tradeoff; without one the scaffold stops, and you ask the
author rather than inventing principles. An answer may be `true` or a short neutral reason, which
becomes the `why` in `.skill-profile.json`; it names no account or tool. `configuration` is an
object with the settings code reads now (`documents`, plus `assets`, `secrets`, `env`, `defs` and
`checks` as needed; see the scaffold docstring), a short reason when settings are planned (recorded
as `pending`), or false (recorded as `none`). An answer that calls for a
document the scaffold can neither write nor record as pending (such as a `roadmap` that is not a
list of items with `intent` and `done`) stops the scaffold with the reason.

## Run

From `skills/skill-smith` in the source checkout:

```bash
python scripts/scaffold_skill.py <name> --profile answers.json \
  --description "Use when ... (trigger conditions, at most 180 characters)." \
  --tagline "One line for the README." --topics "domain-a,domain-b" [--owner <github-owner>]
```

It writes:

- **Required:** PHILOSOPHY.md, README.md (with links to the written documents), CHANGELOG.md,
  LICENSE, `.gitignore`, the `.githooks` shims with `core.hooksPath` set, `.dataclass.json`
  (audited empty until a writer exists), `.claude-plugin/plugin.json` at 0.1.0, and
  `skills/<name>/SKILL.md` with the principles as invariants linking PHILOSOPHY.md.
- **Creator-language README:** when `creator_language` is not English, README_CN.md (or that
  language's suffix) as a full document from `creator_text`, with the switcher in both READMEs
  ([repo-layout.md](repo-layout.md) section 5.4).
- **Optional documents whose content exists now:** ROADMAP.md with the committed items,
  CONTRIBUTING.md. Each is recorded under `selected` in `.skill-profile.json`.
- **Pending:** optional documents whose input is missing (setup guide, DATA.md, SECURITY.md and
  others), recorded under `pending` with their `until` condition. The change that produces that
  event writes the document and moves the entry.
- **Configuration:** a `configuration` object adds `config.schema.json` (checked before anything
  else is written), `skills/<name>/config/migrations.json` (identity 0 to 1), the config nodes of
  `layout.json`, the vendored `skill_config.py` and `config_cli.py`, `tools/make_fixtures.py` with its synthetic
  `<file>.example` fixtures, `requirements.txt`, CONFIG.md and the README configuration section
  ([config-spec.md](config-spec.md); report with `python scripts/check_config_conformance.py <repo>`).
- **Generated blocks:** both READMEs get the badge, install and docs blocks and the switcher
  (`scripts/render_docs.py`).
- **Provenance:** only when skill-smith's settings `/attribution/repos` names `<owner>/<name>`
  (owner DaizeDong): CITATION.cff and the provenance block. Otherwise the scaffold prints how to add
  it. Any other owner gets no CITATION.cff, badge or mention of skill-smith or DaizeDong.

- **Storage:** a `storage` object (data, branch and local nodes and the optional skeleton parts,
  designed from the account `--questions` prints; [companion-layout.md](companion-layout.md) section
  3) completes `layout.json` and adds the address-usage line to SKILL.md. A skill that keeps nothing
  gets no `layout.json` and no companion. A storage-only skill (no `configuration` object) still gets
  `skills/<name>/config/migrations.json` (identity 0 to 1); since it has no `config_cli.py`,
  `companion_readme.py <repo> <companion>` writes its `.companion` marker and the
  `.skill-config.json` stamp at schema 1 beside the generated `.gitignore`.

Other fact-driven artifacts (task declarations, integrations, `reference/sources.md`, fixtures) are
listed and written later, in the change that makes their fact true.

The hooks need `git config fleet.guards` and `fleet.style`; every other clone runs
`git config core.hooksPath .githooks`. Commit under the identity the identity table maps to the
repository owner. After the real use (Step 5) passes, commit, tag `v0.1.0` and push with
`--follow-tags`. Later releases follow [repo-layout.md](repo-layout.md) section 4.2.
