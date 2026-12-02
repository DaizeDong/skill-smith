# Step 3: Scaffold From a Profile

Run `python scripts/dedup_check.py` first (Step 1). High overlap routes to `self-evolve`.

## Profile

`python scripts/scaffold_skill.py --questions` prints the profile questions from
`assets/catalog.json`. Answer what the research notes settle and ask the author the rest, in one
round. Write the answers to a transient file:

```json
{
  "philosophy": {
    "optimizes_for": "What the skill is for, in one or two sentences.",
    "refuses": "What it will not trade away.",
    "boundaries": "What it does not do, and where those requests go.",
    "principles": [{"rule": "The imperative", "why": "The reason it holds", "rejects": "The alternative it rules out and why"}]
  },
  "answers": {"configuration": true, "chinese_facing": false, "external_accounts": "setup needs a provider API key",
              "roadmap": [{"intent": "Planned behavior.", "done": "the real check that closes it"}]}
}
```

`philosophy` needs at least one real tradeoff; without one the scaffold stops, and you ask the
author rather than inventing principles. An answer may be `true` or a short neutral reason, which
becomes the `why` in `profile.json`; it names no account or tool. An answer that calls for a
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
- **Optional documents whose content exists now:** a README_CN card, ROADMAP.md with the committed
  items, CONTRIBUTING.md. Each is recorded under `selected` in `profile.json`.
- **Pending:** optional documents whose input is missing (setup guide, DATA.md, SECURITY.md and
  others), recorded under `pending` with their `until` condition. The change that produces that
  event writes the document and moves the entry.
- **Configuration:** a `configuration` answer adds `config.contract.json`, `storage.contract.json`,
  the generic `init_config.py`, `verify_config.py` and `config_runtime.py`, the settings reference
  `skills/<name>/reference/config.md` and the secrets `.gitignore` ([config-spec.md](config-spec.md);
  check with `python scripts/check_config_conformance.py <repo> --no-run`).
- **Provenance:** for owner DaizeDong (the default), CITATION.cff and the provenance block. Any other
  owner gets no CITATION.cff, badge or mention of skill-smith or DaizeDong.

Other fact-driven artifacts (task declarations, integrations, `reference/sources.md`, fixtures) are
listed and written later, in the change that makes their fact true.

The hooks need `git config fleet.guards` and `fleet.style`; every other clone runs
`git config core.hooksPath .githooks`. Commit under the identity the identity table maps to the
repository owner. After the real use (Step 5) passes, commit, tag `v0.1.0` and push with
`--follow-tags`. Later releases follow [repo-layout.md](repo-layout.md) section 4.2.
