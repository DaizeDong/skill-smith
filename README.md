# skill-smith

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

Create Claude Code skills that stay maintained: research first, a scaffold that selects what each
skill needs, one real use as acceptance.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.1.0](https://img.shields.io/badge/Version-v3.1.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v1](https://img.shields.io/badge/Config%20Schema-v1-informational)](CONFIG.md)
<!-- /generated:badges -->

## What It Is

skill-smith is a meta-skill for creating new skills, alone or in batches, and the home of the layout
every skill repository built with it follows. It routes repairs of existing skills to
[self-evolve](https://github.com/DaizeDong/self-evolve) and the search for ready-made skills to
[market-intel](https://github.com/DaizeDong/market-intel).

The layout offers a broad catalog of artifacts and selects by need. Every repository has a
PHILOSOPHY.md, a README and a CHANGELOG; contracts, task declarations and fixtures arrive with the
change that makes their fact true; optional documents (setup and data guides, a roadmap, a
contributing guide and more) are created when a real reader needs them and recorded in
`.skill-profile.json`. English is the base language; when the creator writes another language, the
README (and any pairable document the repository lists) also has a full copy in that language, such
as README_CN.md, with a switcher at the top of both. Configuration is defined up front in each skill's `config.schema.json`,
CONFIG.md and the README badges are generated from their homes, and real configs move to the schema
through versioned migrations. Whatever is selected has a consumer, an owner process and one home for its fact,
so it stays maintained. The full spec is
[repo-layout.md](skills/skill-smith/reference/repo-layout.md); the workflow is
[SKILL.md](skills/skill-smith/SKILL.md).

It is not an evaluation harness, a skill marketplace or a repair loop.

## Install

<!-- generated:install -->
```text
/plugin install github:DaizeDong/skill-smith
```
<!-- /generated:install -->

For a source checkout, with the local fleet-guards and fleet-style checkouts named by
`git config fleet.guards` and `fleet.style`:

```bash
git clone https://github.com/DaizeDong/skill-smith.git
cd skill-smith && git config core.hooksPath .githooks
python -m pip install PyYAML "jsonschema>=4.17" -e "$(git config --get fleet.guards)"
```

Settings (the fleet check and the attribution list) live in a private companion; see
[CONFIG.md](CONFIG.md).

The `skill_smith` Python package (source catalog and runtime adapters) builds from `pyproject.toml`;
see [python-api.md](skills/skill-smith/reference/python-api.md).

## Limits

- Acceptance is one real use plus a clean `check_conformance.py`; neither proves usefulness beyond
  that use.
- The library budget check reflects the current host listing only.
- Real runs write only to a PRIVATE `skill-smith-config` companion, laid out by
  [storage.contract.json](storage.contract.json); without it, writers fail and the fleet check
  exits 75.

## Documentation

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
- [ROADMAP.md](ROADMAP.md)
<!-- /generated:docs -->

## Acknowledgements and Citation

To cite skill-smith, use [CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

## License

MIT, see [LICENSE](LICENSE).
