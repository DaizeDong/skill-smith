# skill-smith

Create Claude Code skills that stay maintained: research first, a minimal scaffold, one real use as
acceptance.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## What It Is

skill-smith is a meta-skill for creating new skills, alone or in batches, and the home of the layout
every skill repository built with it follows. It routes repairs of existing skills to
[self-evolve](https://github.com/DaizeDong/self-evolve) and the search for ready-made skills to
[market-intel](https://github.com/DaizeDong/market-intel).

The layout rests on two questions asked before any file is written. Does it have a consumer, a
change trigger and one home for its fact? Is it Operating, Derived or a dated Record? A file that
fails either is a placeholder and is not created, which is why a new repository has no roadmap, no
philosophy essay and no empty folders. The full spec is
[repo-layout.md](skills/skill-smith/reference/repo-layout.md); the workflow is
[SKILL.md](skills/skill-smith/SKILL.md).

It is not an evaluation harness, a skill marketplace or a repair loop.

## Install

```text
/plugin install github:DaizeDong/skill-smith
```

For a source checkout, with the local fleet-guards and fleet-style checkouts named by
`git config fleet.guards` and `fleet.style`:

```bash
git clone https://github.com/DaizeDong/skill-smith.git
cd skill-smith && git config core.hooksPath .githooks
python -m pip install PyYAML -e "$(git config --get fleet.guards)"
```

The `skill_smith` Python package (source catalog and runtime adapters) builds from `pyproject.toml`;
see [python-api.md](skills/skill-smith/reference/python-api.md).

## Limits

- Acceptance is one real use plus a clean `check_conformance.py`; neither proves usefulness beyond
  that use.
- The library budget check reflects the current host listing only.
- Real runs write only to a PRIVATE `skill-smith-config` companion, laid out by
  [storage.contract.json](storage.contract.json); without it, writers fail.

## Acknowledgements and Citation

To cite skill-smith, use [CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

## License

MIT, see [LICENSE](LICENSE).
