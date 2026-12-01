#!/usr/bin/env python3
"""Scaffold a minimal skill repository (reference/repo-layout.md section 2.1).

Emits only the entries a requirement needs, each with real content from the intake: README,
LICENSE, .gitignore, the .githooks shims, .dataclass.json, plugin.json, SKILL.md and CHANGELOG,
plus CITATION.cff and the provenance block for DaizeDong repositories. `--with-config` adds the
configuration contract, its scripts and reference; `--chinese` adds a README_CN card. Nothing is
emitted without a consumer: no placeholders, no empty folders, no roadmap.

Usage:
  python scaffold_skill.py my-skill --description "Use when ... (at most 180 chars)." \
    [--tagline "One line for the README."] [--topics a,b] [--owner DaizeDong] \
    [--out-dir ~/CodesClaude] [--with-config] [--chinese] [--force]

Requires PyYAML to validate the generated frontmatter.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_provenance  # noqa: E402  (the one definition of the skill-smith mark)

DESCRIPTION_CAP = 180
ASSETS_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "config")

LICENSE_TMPL = """MIT License

Copyright (c) __YEAR__ __OWNER__

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

README_TMPL = """# __NAME__

__TAGLINE__

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## What It Is

__DESC__ The full procedure is in [SKILL.md](skills/__NAME__/SKILL.md).

## Install

```text
/plugin install github:__OWNER__/__NAME__
```

Or clone it and enable the privacy hooks:

```bash
git clone https://github.com/__OWNER__/__NAME__.git
cd __NAME__ && git config core.hooksPath .githooks
```

## License

MIT, see [LICENSE](LICENSE).
"""

README_CN_TMPL = """# __NAME__

__TAGLINE__

本仓库的权威说明是英文版 [README.md](README.md)，安装方法和使用限制以它为准。

安装：`/plugin install github:__OWNER__/__NAME__`
"""

SKILL_TMPL = """---
name: __YAML_NAME__
description: __YAML_DESCRIPTION__
---

# __NAME__

__DESC__
"""

CHANGELOG_TMPL = """# Changelog

## [__VER__] - __DATE__

- Initial release: __DESC__
"""

GITIGNORE = "__pycache__/\n*.pyc\n.pytest_cache/\n*.log\n.env\n*.key\n*.pem\nsecrets/\n"

# The standard .githooks shims. The checks live in the local fleet-guards and fleet-style
# checkouts named by git config fleet.guards and fleet.style; an unset key blocks.
HOOK_SHIMS = {
    "pre-commit": '#!/bin/sh\n# Privacy checks run from the local fleet-guards checkout named by git config fleet.guards.\nG=$(git config --get fleet.guards)\nif [ -z "$G" ] || [ ! -s "$G/hooks/pre-commit" ]; then\n  echo "BLOCKED: git config fleet.guards is unset or has no hooks/pre-commit; nothing was checked." >&2\n  exit 1\nfi\nS=$(git config --get fleet.style)\nif [ -z "$S" ] || [ ! -s "$S/tools/dash_guard.py" ]; then\n  echo "BLOCKED: git config fleet.style is unset or has no tools/dash_guard.py; nothing was checked." >&2\n  exit 1\nfi\npython "$S/tools/dash_guard.py" --staged --added-only </dev/null || exit 1\nexec sh "$G/hooks/pre-commit" "$@"\n',
    "pre-push": '#!/bin/sh\n# Privacy checks run from the local fleet-guards checkout named by git config fleet.guards.\nG=$(git config --get fleet.guards)\nif [ -z "$G" ] || [ ! -s "$G/hooks/pre-push" ]; then\n  echo "BLOCKED: git config fleet.guards is unset or has no hooks/pre-push; nothing was checked." >&2\n  exit 1\nfi\nexec sh "$G/hooks/pre-push" "$@"\n',
}


def kebab(s):
    return re.sub(r"[^a-z0-9]+", "-", s.strip().lower()).strip("-")


def _read_asset(rel):
    with open(os.path.join(ASSETS_CONFIG, rel), "r", encoding="utf-8") as f:
        return f.read()


def write(path, content, force):
    if os.path.exists(path) and not force:
        print("  SKIP (exists): %s" % path)
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("  wrote: %s" % path)


def checked_git(root, *args):
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
    if result.returncode:
        raise SystemExit("git %s failed: %s" % (args[0], result.stderr.strip()))
    return result.stdout.strip()


def emit_guards(root, force, name, date):
    """The privacy contract: hook shims, core.hooksPath and the path classification."""
    if not os.path.exists(os.path.join(root, ".git")):
        checked_git(root, "init", "-q")
    for hook, body in HOOK_SHIMS.items():
        target = os.path.join(root, ".githooks", hook)
        if os.path.exists(target) and not force:
            with open(target, encoding="utf-8") as f:
                if f.read() != body:
                    raise SystemExit("Existing %s differs; review it before using --force." % target)
        write(target, body, force)
        os.chmod(target, 0o755)
    checked_git(root, "add", "--chmod=+x", "--", ".githooks/pre-commit", ".githooks/pre-push")
    checked_git(root, "config", "core.hooksPath", ".githooks")
    dataclass = {
        "_comment": "TOOL is code and docs; FIXTURE is synthetic output of tools/make_fixtures.py; "
                    "DATA is anything a real run writes, kept only in the PRIVATE %s-config "
                    "companion with no in-repo fallback. Declare a DATA path before its writer exists."
                    % name,
        "_audited": "%s: scaffolded with no writer; re-audit when the skill gains one." % date,
        "data": [], "data_sealed": [], "fixture": [], "tool": [],
    }
    write(os.path.join(root, ".dataclass.json"), json.dumps(dataclass, indent=2) + "\n", force)


def emit_config_bearing(root, name, force):
    """Settings live in the PRIVATE companion; the contract is the home of their fields."""
    env = name.upper().replace("-", "_") + "_CONFIG"
    skill = "skills/%s" % name
    doc = "%s/reference/config.md" % skill
    applicability = {
        "schema_version": 1, "repository_kind": "skill", "configuration": "settings",
        "rationale": "The skill reads per-user settings and credential references from its PRIVATE companion.",
        "documentation": [doc],
        "settings": {
            "schema_document": doc, "discovery_document": doc,
            "environment": env, "aliases": [name.upper().replace("-", "_") + "_DATA_DIR"],
            "precedence": ["explicit config directory", env, "shared companion resolver"],
            "required_fields": ["capability.required_resource"],
            "initializer": {"path": "%s/scripts/init_config.py" % skill, "args": ["--out", "{output}"]},
            "doctor": {"path": "%s/scripts/verify_config.py" % skill, "args": []}}}
    write(os.path.join(root, "config.contract.json"), json.dumps(applicability, indent=2) + "\n", force)
    fill = (lambda t: t.replace("__NAME__", name).replace("__ENVVAR__", env)
            .replace("__DATAENV__", name.upper().replace("-", "_") + "_DATA_DIR"))
    for script in ("init_config.py", "verify_config.py", "config_runtime.py"):
        write(os.path.join(root, *skill.split("/"), "scripts", script), _read_asset(script), force)
    write(os.path.join(root, *doc.split("/")), fill(_read_asset("config.md.tmpl")), True)
    skill_md = os.path.join(root, *skill.split("/"), "SKILL.md")
    with open(skill_md, "a", encoding="utf-8", newline="\n") as f:
        f.write("\nTo set up, check or switch configuration, read `reference/config.md`.\n")
    write(os.path.join(root, ".gitignore"), _read_asset("skill-gitignore.tmpl"), True)
    contract = {
        "schema_version": 1,
        "tool": name,
        "max_bytes": 64 * 1024 * 1024,
        "artifacts": [
            {
                "artifact_id": "registry",
                "path_pattern": "registry.json",
                "purpose": "Current installed-tool settings and credential references.",
                "schema": "%s: registry.json schema_version 1" % doc,
                "producer": "%s/scripts/init_config.py and explicit configuration updates" % skill,
                "consumer_or_final_deliverable": "%s/scripts/verify_config.py and configured tools" % skill,
                "rebuild_or_restore": "Restore the current registry from the PRIVATE companion backup.",
                "retention_rule": {"class": "core", "rule": "Keep while any configured tool depends on these settings; retire only after migration is verified."},
            },
            {
                "artifact_id": "selected_credentials",
                "path_pattern": "secrets/**",
                "purpose": "Selected credentials and current backup and recovery instructions.",
                "schema": "%s: UTF-8 credential env files; Markdown recovery instructions" % doc,
                "producer": "%s/scripts/init_config.py and explicit credential setup or rotation" % skill,
                "consumer_or_final_deliverable": "Configured tools and the operator performing recovery",
                "rebuild_or_restore": "Use the selected PRIVATE backup described in secrets/README.md; reissue revoked credentials.",
                "retention_rule": {"class": "core", "rule": "Keep required credentials and recovery instructions while their configured tools remain active; review retirement after removal or rotation."},
            },
            {
                "artifact_id": "recovery_readme",
                "path_pattern": "README.md",
                "purpose": "Current companion setup, backup and restoration instructions.",
                "schema": "Markdown companion recovery instructions",
                "producer": "Operator completing companion setup",
                "consumer_or_final_deliverable": "Operator restoring the current configuration",
                "rebuild_or_restore": "Restore from the PRIVATE companion backup and verify the documented recovery procedure.",
                "retention_rule": {"class": "core", "rule": "Keep the current recovery procedure while the companion is in use; replace obsolete instructions after verifying the replacement."},
            },
            {
                "artifact_id": "credential_ignore_rules",
                "path_pattern": ".gitignore",
                "purpose": "Default exclusions for credentials not selected for versioned backup.",
                "schema": "Git ignore patterns described in %s" % doc,
                "producer": "%s/scripts/init_config.py and reviewed backup-policy updates" % skill,
                "consumer_or_final_deliverable": "Git staging and %s/scripts/verify_config.py" % skill,
                "rebuild_or_restore": "Restore the reviewed rules from the PRIVATE companion backup; initialization provides the default rules.",
                "retention_rule": {"class": "core", "rule": "Keep effective exclusion rules while the companion stores configuration or credentials."},
            },
            {
                "artifact_id": "companion_ownership",
                "path_pattern": ".companion",
                "purpose": "Optional ownership marker for companion discovery.",
                "schema": "UTF-8 text containing the tool name from this contract",
                "producer": "Operator selecting marker-based companion ownership",
                "consumer_or_final_deliverable": "fleet_guards.runtime.companion_resolver companion discovery",
                "rebuild_or_restore": "Restore the marker from the PRIVATE companion backup or regenerate it using this contract's tool identity.",
                "retention_rule": {"class": "core", "rule": "Keep while discovery relies on the marker; retire only after an alternative ownership proof is verified."},
            },
            {
                "artifact_id": "tools_directory_marker",
                "path_pattern": "tools/.gitkeep",
                "purpose": "Preserve the initially empty tool-configuration directory.",
                "schema": "Empty file",
                "producer": "%s/scripts/init_config.py" % skill,
                "consumer_or_final_deliverable": "Git checkout of the empty tools directory",
                "rebuild_or_restore": "Recreate an empty tools/.gitkeep when the directory has no configured tools.",
                "retention_rule": {"class": "rebuildable", "rule": "Keep while tools is empty; it may be retired after a tracked tool configuration preserves the directory."},
            },
            {
                "artifact_id": "tool_launcher_templates",
                "path_pattern": "tools/*/claude.json.template",
                "purpose": "Required launcher settings for each configured tool.",
                "schema": "%s: per-tool JSON template with UPPER_SNAKE placeholders" % doc,
                "producer": "Operator configuring a selected tool",
                "consumer_or_final_deliverable": "The selected tool's launcher configuration",
                "rebuild_or_restore": "Restore the current template from the PRIVATE companion backup and substitute selected credentials privately.",
                "retention_rule": {"class": "core", "rule": "Keep while the corresponding registry tool is configured; review retirement after uninstalling it and verifying no consumer remains."},
            },
            {
                "artifact_id": "tool_environment_templates",
                "path_pattern": "tools/*/env.template",
                "purpose": "Required environment variable names for each configured tool.",
                "schema": "%s: UTF-8 KEY=UPPER_SNAKE-placeholder template" % doc,
                "producer": "Operator configuring a selected tool",
                "consumer_or_final_deliverable": "The selected tool's credential setup and environment loader",
                "rebuild_or_restore": "Restore the current template from the PRIVATE companion backup and obtain values from the selected credential backup.",
                "retention_rule": {"class": "core", "rule": "Keep while the corresponding registry tool is configured; review retirement after uninstalling it and verifying no consumer remains."},
            },
        ],
    }
    write(os.path.join(root, "storage.contract.json"),
             json.dumps(contract, indent=2, ensure_ascii=False) + "\n", force)


def main():
    ap = argparse.ArgumentParser(description="Scaffold a minimal skill repository.")
    ap.add_argument("name", help="skill / repository name (kebab-case)")
    ap.add_argument("--description", required=True,
                    help="trigger conditions, at most %d characters" % DESCRIPTION_CAP)
    ap.add_argument("--tagline", help="one README line; defaults to the description")
    ap.add_argument("--topics", default="", help="comma-separated domain keywords")
    ap.add_argument("--owner", default=apply_provenance.OWNER, help="GitHub owner of the repository")
    ap.add_argument("--out-dir", default=os.path.expanduser("~/CodesClaude"))
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--with-config", action="store_true", help="the skill owns per-user settings")
    ap.add_argument("--chinese", action="store_true", help="the owner marked the repository Chinese-facing")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    name = kebab(a.name)
    description = " ".join(a.description.split())
    if not name:
        print("ERROR: name %r has no letters or digits." % a.name)
        return 2
    if len(description) > DESCRIPTION_CAP or not description:
        print("ERROR: the description must state trigger conditions in 1 to %d characters (got %d)."
              % (DESCRIPTION_CAP, len(description)))
        return 2
    root = os.path.join(a.out_dir, name)
    if os.path.isdir(root) and not a.force:
        print("ERROR: %s already exists. Use --force to overwrite individual files." % root)
        return 2
    today = datetime.date.today()
    values = {"__NAME__": name, "__TAGLINE__": a.tagline or description, "__DESC__": description,
              "__OWNER__": a.owner, "__VER__": a.version, "__DATE__": today.isoformat(),
              "__YEAR__": str(today.year)}

    def sub(text):
        for key, value in values.items():
            text = text.replace(key, value)
        return text

    try:
        import yaml
    except ImportError as exc:
        raise SystemExit("PyYAML is required: python -m pip install PyYAML") from exc
    skill_text = sub(SKILL_TMPL.replace("__YAML_NAME__", json.dumps(name))
                     .replace("__YAML_DESCRIPTION__", json.dumps(description, ensure_ascii=False)))
    if yaml.safe_load(skill_text[4:].split("\n---\n", 1)[0]) != {"name": name, "description": description}:
        raise SystemExit("Generated skill frontmatter did not preserve its metadata")

    plugin = {"name": name, "version": a.version, "description": description,
              "author": {"name": a.owner}, "homepage": "https://github.com/%s/%s" % (a.owner, name),
              "license": "MIT", "keywords": [kebab(t) for t in a.topics.split(",") if t.strip()] + ["skill"]}
    provenance = a.owner.lower() == apply_provenance.OWNER.lower()

    print("Scaffolding %s (v%s) at %s" % (name, a.version, root))
    os.makedirs(root, exist_ok=True)
    emit_guards(root, a.force, name, today.isoformat())
    readme = sub(README_TMPL)
    readme_cn = sub(README_CN_TMPL) if a.chinese else None
    if provenance:
        readme = apply_provenance.insert_section(apply_provenance.insert_badge(readme),
                                                 apply_provenance.SECTION_EN,
                                                 apply_provenance.section_en(name), ("## License",))
        if readme_cn:
            readme_cn = apply_provenance.insert_section(
                apply_provenance.insert_badge(readme_cn), apply_provenance.SECTION_CN,
                apply_provenance.section_cn(name), ())
        write(os.path.join(root, "CITATION.cff"), apply_provenance.citation_cff(
            name, a.owner, a.version, description), a.force)
    write(os.path.join(root, "README.md"), readme, a.force)
    if readme_cn:
        write(os.path.join(root, "README_CN.md"), readme_cn, a.force)
    write(os.path.join(root, "LICENSE"), sub(LICENSE_TMPL), a.force)
    write(os.path.join(root, ".gitignore"), GITIGNORE, a.force)
    write(os.path.join(root, "CHANGELOG.md"), sub(CHANGELOG_TMPL), a.force)
    write(os.path.join(root, ".claude-plugin", "plugin.json"),
          json.dumps(plugin, indent=2, ensure_ascii=False) + "\n", a.force)
    write(os.path.join(root, "skills", name, "SKILL.md"), skill_text, a.force)
    if a.with_config:
        emit_config_bearing(root, name, a.force)

    print("\nNext: write the SKILL.md procedure (reference/triggering.md), add only what a step uses,")
    print("run one real use, then: python %s %s"
          % (os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_conformance.py"), root))
    print("First push: commit, then `git tag -a v%s -m v%s` and push with --follow-tags." % (a.version, a.version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
