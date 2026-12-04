#!/usr/bin/env python3
"""Scaffold a skill repository from a short profile (reference/repo-layout.md section 3).

Writes the required files (PHILOSOPHY.md from the author's real tradeoffs, README with its badge,
install and documentation blocks, CHANGELOG and the fixed files, plus CITATION.cff and the
provenance block when skill-smith's attribution list names the repository). When the creator's
language is not English it also writes the creator-language README (README_CN.md for zh-CN) from
`creator_text`, and both READMEs get the language switcher. It then selects from assets/catalog/catalog.json by the
profile's answers: an optional document whose content exists now is written and recorded under
`selected` in .skill-profile.json; one whose input is still missing is recorded under `pending` with
its `until` condition. A `configuration` object (the settings code reads now) writes
config.schema.json, migrations.json, the config nodes of layout.json, the vendored loader and CLI,
CONFIG.md and synthetic example fixtures; a short reason records the decision as pending, and false
records none. A `storage` object (the nodes the account of operations needs, designed top-down:
reference/companion-layout.md section 3) adds data, branch and local nodes and optional skeleton
parts to layout.json. A skill that keeps nothing gets no layout.json and no companion.
Other fact-driven artifacts are listed, not written: they come with the change that makes their
fact true. Stops when the profile states no real tradeoff or the configuration is malformed.

Usage:
  python scaffold_skill.py --questions            print the profile questions from the catalog
  python scaffold_skill.py my-skill --description "Use when ... (at most 180 chars)." \\
    --profile answers.json [--tagline "One line."] [--topics a,b] [--owner DaizeDong] \\
    [--out-dir ~/CodesClaude] [--force]

answers.json is transient; only the selection is stored:
  {"philosophy": {"optimizes_for": "...", "refuses": "...", "boundaries": "...",
                  "principles": [{"rule": "...", "why": "...", "rejects": "..."}]},
   "answers": {"creator_language": "zh-CN",
               "creator_text": {"tagline": "<one line in that language>", "summary": "<what it is, natural prose>"},
               "<question id>": true, "roadmap": [{"intent": "...", "done": "..."}],
               "configuration": {"documents": {"settings": {"properties": {...}, "required": [...]},
                                               "products": {"collection": true, "item": {...}}},
                                 "assets": {"<id>": {"file": "config/<name>", "format": "text",
                                                     "required": false, "description": "..."}},
                                 "secrets": {"<name>": {"description": "...", "env": "<SKILL>_<NAME>",
                                                        "key": "<KEY>"}},
                                 "env": {"<NAME>": {"type": "string", "description": "..."}},
                                 "defs": {}, "checks": []},
               "storage": {"data": {"<address>": {"path": "...", "description": "..."}},
                           "branches": {}, "local": {}, "optional": ["automation"]}}}

Requires PyYAML to validate the generated frontmatter and jsonschema>=4.17 for a configuration.
"""
import argparse
import datetime
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_provenance  # noqa: E402  (the one definition of the skill-smith mark)
import artifact_catalog  # noqa: E402  (the catalog and the selection record)
import render_docs  # noqa: E402  (badges and CONFIG.md)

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

<!-- generated:badges -->
<!-- /generated:badges -->

## What It Is

__DESC__ The full procedure is in [SKILL.md](skills/__NAME__/SKILL.md).

## Install

<!-- generated:install -->
<!-- /generated:install -->

Or clone it and enable the privacy hooks:

```bash
git clone https://github.com/__OWNER__/__NAME__.git
cd __NAME__ && git config core.hooksPath .githooks
```

## Documentation

<!-- generated:docs -->
<!-- /generated:docs -->

## License

MIT, see [LICENSE](LICENSE).
"""

# Creator-language READMEs, keyed like `languages` in catalog.json. Each is a full document written
# as a native speaker would, never a literal rendering of README_TMPL.
README_LANG_TMPL = {"zh-CN": """# __NAME__

__CREATOR_TAGLINE__

<!-- generated:badges -->
<!-- /generated:badges -->

## 简介

__CREATOR_SUMMARY__完整流程见 [SKILL.md](skills/__NAME__/SKILL.md)。

## 安装

<!-- generated:install -->
<!-- /generated:install -->

想直接用源码的话，克隆仓库后打开隐私钩子：

```bash
git clone https://github.com/__OWNER__/__NAME__.git
cd __NAME__ && git config core.hooksPath .githooks
```

## 文档

<!-- generated:docs -->
<!-- /generated:docs -->

## 许可

MIT 许可，见 [LICENSE](LICENSE)。
"""}
CONFIG_SECTION = {
    "en": ("## License", "## Configuration\n\nSettings live in a private companion repository; [CONFIG.md](CONFIG.md) "
           "lists every field and the setup commands. It needs `jsonschema>=4.17` (`requirements.txt`) and the "
           "`fleet_guards` package.\n\n"),
    "zh-CN": ("## 许可", "## 配置\n\n设置放在一个私有伴生仓里，[CONFIG.md](CONFIG.md) 列出了每个字段和初始化命令。"
              "运行需要 `jsonschema>=4.17`（见 `requirements.txt`）和 `fleet_guards` 包。\n\n"),
}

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

CONTRIBUTING_TMPL = """# Contributing to __NAME__

## Changes

Edit hand-written text and code, then open a pull request. Blocks between `<!-- generated:... -->`
markers, version fields and CHANGELOG.md are regenerated by the maintainer before merging; leave
them as they are.

## Data

Examples and test inputs are synthetic only (`user1@example.com`, `AcmeCorp`, ZIP `10001`). Never
add a real record, address, account or log. Real runtime output lives outside this repository, in
private storage described in `layout.json` when the skill has one.

## Releases

The maintainer cuts releases and writes the CHANGELOG section from the diff since the last tag.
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


COLLECTION_KEY = "[a-z0-9][a-z0-9_-]*"


def config_schema(name, spec):
    """(config.schema.json, config nodes, secret nodes) from the `configuration` answer, or raise ValueError."""
    stem = name.upper().replace("-", "_")
    cli = "skills/%s/scripts/config_cli.py" % name
    docs = spec.get("documents") or {}
    if not isinstance(docs, dict) or not docs:
        raise ValueError("configuration.documents must name at least one document the code reads now")
    defs, props, required, documents, nodes, secret_nodes = dict(spec.get("defs") or {}), {}, [], {}, {}, {}
    for doc, body in docs.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", doc):
            raise ValueError("document %r: use lower_snake_case" % doc)
        address = doc.replace("_", "-")
        documents[doc] = {"node": address}
        if body.get("collection"):
            item = dict(body.get("item") or {})
            defs[doc] = dict({"type": "object", "additionalProperties": False}, **item)
            props[doc] = {"type": "object", "additionalProperties": {"$ref": "#/$defs/%s" % doc}}
            nodes[address] = {"path": address, "entry": "{key}.json", "params": {"key": COLLECTION_KEY},
                              "format": "json",
                              "description": "One %s item per file, keyed by the file name; owner-written overrides." % doc}
        else:
            defs[doc] = dict({"type": "object", "additionalProperties": False}, **body)
            props[doc] = {"$ref": "#/$defs/%s" % doc}
            required.append(doc)
            nodes[address] = {"path": "%s.json" % address, "format": "json",
                              "description": "Owner-written %s overrides; absent keys take their schema defaults." % doc}
    x = {"schema_version": 1, "skill": name, "discovery": {"env": stem + "_CONFIG", "sibling": name + "-config"},
         "documents": documents}
    assets = {}
    for aid, a in (spec.get("assets") or {}).items():
        address = aid.replace("_", "-")
        if address in nodes:
            raise ValueError("asset %r collides with a document address" % aid)
        assets[aid] = {"node": address, "format": a["format"], "required": bool(a["required"]),
                       "description": a["description"]}
        path = a["file"][len("config/"):] if a["file"].startswith("config/") else a["file"]
        nodes[address] = {"path": path, "format": a["format"], "description": a["description"]}
    if assets:
        x["assets"] = assets
    secrets = {}
    for sname, sec in (spec.get("secrets") or {}).items():
        sources = ["env:%s" % (sec.get("env") or "%s_%s" % (stem, sname.upper()))]
        if sec.get("key"):
            sources.append("node:secrets-env#%s" % sec["key"])
        secrets[sname] = {"sources": sources, "description": sec["description"]}
    if secrets:
        x["secrets"] = secrets
        if any(sec.get("key") for sec in (spec.get("secrets") or {}).values()):
            secret_nodes["secrets-env"] = {"path": "secrets.env", "format": "lines", "writer": "owner",
                                           "track": "local", "recovery": "provision",
                                           "description": "Secret values as KEY=value lines; ignored unless the owner chooses to version them."}
    if spec.get("env"):
        x["env"] = spec["env"]
    if spec.get("checks"):
        x["checks"] = list(spec["checks"])
    x["commands"] = {"cli": cli}
    schema = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:skill-config:%s" % name,
              "title": "%s Configuration" % title_case(name.replace("-", " ")), "type": "object",
              "additionalProperties": False, "required": required, "properties": props, "x-config": x,
              "$defs": defs}
    return schema, nodes, secret_nodes


def layout_value(name, config_nodes, secret_nodes, storage):
    """layout.json from the config nodes and the `storage` answer; None when the skill keeps nothing."""
    storage = storage if isinstance(storage, dict) else {}
    data = dict(storage.get("data") or {})
    if not (config_nodes or secret_nodes or data or storage.get("branches") or storage.get("local")):
        return None
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "companion",
                           "layout.skeleton.json"), encoding="utf-8") as f:
        value = json.load(f)
    value["skill"] = name
    value["companion"]["config"]["nodes"] = config_nodes
    value["companion"]["secrets"]["nodes"] = secret_nodes
    value["companion"]["data"]["nodes"] = data
    value["companion"]["optional"] = list(storage.get("optional") or [])
    value["branches"] = dict(storage.get("branches") or {})
    value["local"]["nodes"] = dict(storage.get("local") or {})
    for section in ("config", "secrets", "data"):
        if not value["companion"][section]["nodes"]:
            del value["companion"][section]
    if not value["companion"]["optional"]:
        del value["companion"]["optional"]
    for key in ("branches", "local"):
        if not (value[key] if key == "branches" else value[key]["nodes"]):
            del value[key]
    return value


def check_layout(value):
    """Problems compiling a layout value (fleet_guards required)."""
    try:
        from fleet_guards.runtime import layout_module
    except ImportError:
        return ['fleet_guards is not importable; run: pip install -e "$(git config --get fleet.guards)"']
    try:
        layout_module().compile_value(value)
    except ValueError as exc:
        return ["layout.json: %s" % exc]
    return []


def emit_layout(root, value, force):
    write(os.path.join(root, "layout.json"), json.dumps(value, indent=2, ensure_ascii=False) + "\n", force)
    with open(os.path.join(root, ".dataclass.json"), encoding="utf-8") as f:
        dataclass = json.load(f)
    dataclass["data"] = sorted(set(dataclass["data"]) | {"config/", "secrets/", "data/"})
    write(os.path.join(root, ".dataclass.json"), json.dumps(dataclass, indent=2) + "\n", True)


def migrations_text(summary):
    """migrations.json at schema 1: the identity transition from an empty companion."""
    return json.dumps({"transitions": [{"from": 0, "to": 1, "kind": "identity", "summary": summary}]},
                      indent=2) + "\n"


def emit_config(root, name, spec, force):
    """config.schema.json and everything derived from it; returns the problems found. The files are
    checked in a temporary copy first, so nothing is written unless the problems are empty."""
    import shutil
    import tempfile
    import config_contract
    schema, _nodes, _secrets = config_schema(name, spec)
    skill = "skills/%s" % name
    files = [("config.schema.json", json.dumps(schema, indent=2, ensure_ascii=False) + "\n", force),
             (skill + "/config/migrations.json", migrations_text("Adopt config.schema.json"), force)]
    files += [(skill + "/scripts/" + script, _read_asset(script), True)
              for script in ("skill_config.py", "config_cli.py")]
    files += [("tools/make_fixtures.py", _read_asset("make_fixtures.py"), force),
              ("requirements.txt", "jsonschema>=4.17\n", force)]
    staging = tempfile.mkdtemp(prefix="scaffold-config-")
    try:
        for rel, body, overwrite in files + [(".claude-plugin/plugin.json", None, False), ("layout.json", None, False),
                                             (skill + "/SKILL.md", None, False)]:
            here = os.path.join(root, *rel.split("/"))
            there = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(there), exist_ok=True)
            if os.path.isfile(here) and (body is None or not overwrite):
                shutil.copyfile(here, there)
            elif body is not None:
                with open(there, "w", encoding="utf-8", newline="\n") as f:
                    f.write(body)
        problems = config_contract.problems(staging)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    if problems:
        return problems
    for rel, body, overwrite in files:
        write(os.path.join(root, *rel.split("/")), body, overwrite)
    spec_fix = importlib.util.spec_from_file_location("_fixtures", os.path.join(root, "tools", "make_fixtures.py"))
    fixtures = importlib.util.module_from_spec(spec_fix)
    spec_fix.loader.exec_module(fixtures)
    examples = fixtures.config_examples(root, root)
    with open(os.path.join(root, ".dataclass.json"), encoding="utf-8") as f:
        dataclass = json.load(f)
    dataclass["fixture"] = sorted(set(dataclass["fixture"]) | set(examples))
    write(os.path.join(root, ".dataclass.json"), json.dumps(dataclass, indent=2) + "\n", True)
    for name_ in examples:
        print("  wrote: %s (synthetic, from the schema's examples)" % os.path.join(root, name_))
    return []


SMALL_WORDS = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "as", "of", "in", "on",
               "at", "to", "by", "up", "via", "with", "from", "into", "over", "per"}


def title_case(text):
    """Chicago-style Title Case for a heading; a word with an inner capital (PII, vLLM) keeps its own."""
    words = text.split()

    def cap(w):
        return w if any(c.isupper() for c in w[1:]) else w[:1].upper() + w[1:]

    return " ".join(w.lower() if 0 < i < len(words) - 1 and w.lower() in SMALL_WORDS
                    and not words[i - 1].endswith(":") else "-".join(map(cap, w.split("-")))
                    for i, w in enumerate(words))


def philosophy_md(name, phil):
    """PHILOSOPHY.md from the author's answers, or None when no real tradeoff is stated."""
    phil = phil or {}
    principles = [p for p in phil.get("principles") or []
                  if all(len(str(p.get(k, "")).strip()) >= 12 for k in ("rule", "why", "rejects"))]
    if not principles or not all(str(phil.get(k, "")).strip() for k in ("optimizes_for", "refuses", "boundaries")):
        return None
    out = ["# %s Design Philosophy\n" % name, phil["optimizes_for"].strip() + "\n",
           "## What It Will Not Trade Away\n", phil["refuses"].strip() + "\n",
           "## Boundaries\n", phil["boundaries"].strip() + "\n", "## Principles\n"]
    for p in principles:
        out += ["### %s\n" % title_case(p["rule"].strip().rstrip(".")),
                "%s Rejected alternative: %s\n" % (p["why"].strip(), p["rejects"].strip())]
    return "\n".join(out), principles


def roadmap_md(items):
    lines = ["# Roadmap\n", "Committed public work. Each item closes in the release that ships it.\n"]
    lines += ["- **R%d** %s Done when: %s" % (i, it["intent"].strip(), it["done"].strip())
              for i, it in enumerate(items, 1)]
    return "\n".join(lines) + "\n"


def select_optional(answers, sub):
    """Return ({path: content}, profile, problems) for the optional documents the answers call for.

    An answer that calls for a document the scaffold cannot write and that has no pending condition
    is a problem, never dropped silently."""
    writers = {
        "roadmap": lambda v: roadmap_md(v) if isinstance(v, list) and v and all(
            str(i.get("intent", "")).strip() and str(i.get("done", "")).strip() for i in v) else None,
        "contributing": lambda v: sub(CONTRIBUTING_TMPL) if v is True else None,
    }
    files, problems = {}, []
    profile = {"schema_version": 1, **{s: {} for s in artifact_catalog.STATES}}
    for entry in artifact_catalog.load_catalog():
        ask = entry.get("ask")
        if entry["kind"] != "optional" or not ask or not answers.get(ask["id"]):
            continue
        value = answers[ask["id"]]
        why = value.strip() if isinstance(value, str) else ask["why"]
        content = writers[entry["writer"]](True if isinstance(value, str) else value) if entry.get("writer") else None
        if content:
            files[entry["path"]] = content
            profile["selected"][entry["path"]] = {"why": why}
        elif entry.get("until"):
            profile["pending"][entry["path"]] = {"why": why, "until": entry["until"]}
        else:
            problems.append("%s: the %r answer cannot be written (%s)" % (
                entry["path"], ask["id"], ask["question"]))
    return files, profile, problems


def print_questions():
    print("Profile questions (answers.json \"answers\" keys), plus \"philosophy\" (required):")
    for entry in artifact_catalog.load_catalog():
        if entry.get("ask"):
            print("  %-20s [%s -> %s] %s" % (entry["ask"]["id"], entry["kind"], artifact_catalog.label(entry),
                                             entry["ask"]["question"]))
    with open(os.path.join(ASSETS_CONFIG, "descriptor.schema.json"), encoding="utf-8") as f:
        leaf = json.load(f)["$defs"]["leaf"]
    print("\nConfiguration field template (every leaf; reference/config-spec.md section 1.3):")
    for key, spec in leaf["properties"].items():
        print("  %-12s %s%s" % (key, "required; " if key in leaf["required"] else "",
                                spec.get("description") or "one of " + ", ".join(spec.get("enum", []))))
    print("  A group is an object with properties; add \"x-optional\": true for a capability that is off while absent.")
    print("\nStorage account (answers \"storage\"; reference/companion-layout.md section 3). From SKILL.md, list each")
    print("operation the skill promises, then for each answer:")
    for q in ("What must survive a restart, and who writes and reads it?",
              "What can it be rebuilt from (a rebuild command), or must it be preserved?",
              "What happens when two machines run it (a {machine} lane, or one writer)?",
              "Is it a sole copy of an observation, user content or evidence (data), or losable (local)?",
              "Must it never roll back (an orphan branch)?",
              "Which inputs does the skill read but never write (writer owner or importer)?"):
        print("  - " + q)
    print("Then derive the smallest tree named by domain; each node answers a line of the account. A skill that")
    print("keeps nothing gets no layout.json and no companion.")
    return 0


def main():
    if "--questions" in sys.argv[1:]:
        return print_questions()
    ap = argparse.ArgumentParser(description="Scaffold a skill repository from a short profile.")
    ap.add_argument("name", help="skill / repository name (kebab-case)")
    ap.add_argument("--description", required=True,
                    help="trigger conditions, at most %d characters" % DESCRIPTION_CAP)
    ap.add_argument("--profile", required=True, help="answers.json; see --questions")
    ap.add_argument("--tagline", help="one README line; defaults to the description")
    ap.add_argument("--topics", default="", help="comma-separated domain keywords")
    ap.add_argument("--owner", default=apply_provenance.OWNER, help="GitHub owner of the repository")
    ap.add_argument("--out-dir", default=os.path.expanduser("~/CodesClaude"))
    ap.add_argument("--version", default="0.1.0")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    with open(a.profile, encoding="utf-8") as f:
        profile_in = json.load(f)
    answers = profile_in.get("answers") or {}
    lang = answers.get("creator_language") or "en"
    creator_text = answers.get("creator_text") or {}
    if lang not in artifact_catalog.load_languages() or (lang != "en" and lang not in README_LANG_TMPL):
        print("STOP: creator_language %r has no languages entry in catalog.json and README template here." % lang)
        return 2
    if lang != "en" and not all(str(creator_text.get(k, "")).strip() for k in ("tagline", "summary")):
        print("STOP: creator_language %s needs creator_text {tagline, summary}, written natively in that "
              "language (Chinese through the haohao-shuohua skill), not translated word for word." % lang)
        return 2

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
              "__YEAR__": str(today.year),
              "__CREATOR_TAGLINE__": str(creator_text.get("tagline", "")).strip(),
              "__CREATOR_SUMMARY__": str(creator_text.get("summary", "")).strip()}

    def sub(text):
        for key, value in values.items():
            text = text.replace(key, value)
        return text

    phil = philosophy_md(name, profile_in.get("philosophy"))
    if phil is None:
        print("STOP: the profile states no real tradeoff. Ask the author what the skill optimizes for,")
        print("what it will not trade away, its boundaries, and at least one principle with its reason")
        print("and the alternative it rejects. Generic principles are not written.")
        return 2
    philosophy, principles = phil
    optional_files, selection, problems = select_optional(answers, sub)
    selection["creator_language"] = lang
    if problems:
        print("STOP: these answers call for a document the scaffold cannot write:")
        for problem in problems:
            print("  " + problem)
        print('Fix the answer (for roadmap, a list of {"intent", "done"} items) or drop it.')
        return 2

    try:
        import yaml
    except ImportError as exc:
        raise SystemExit("PyYAML is required: python -m pip install PyYAML") from exc
    skill_text = sub(SKILL_TMPL.replace("__YAML_NAME__", json.dumps(name))
                     .replace("__YAML_DESCRIPTION__", json.dumps(description, ensure_ascii=False)))
    if yaml.safe_load(skill_text[4:].split("\n---\n", 1)[0]) != {"name": name, "description": description}:
        raise SystemExit("Generated skill frontmatter did not preserve its metadata")
    configuration = answers.get("configuration")
    config_nodes, secret_nodes = {}, {}
    if isinstance(configuration, dict):
        try:
            _schema, config_nodes, secret_nodes = config_schema(name, configuration)
        except (ValueError, KeyError, TypeError) as exc:
            print("STOP: the configuration answer is malformed: %s" % exc)
            return 2
    layout = layout_value(name, config_nodes, secret_nodes, answers.get("storage"))
    if layout is not None:
        problems = check_layout(layout)
        if problems:
            print("STOP: the storage answer does not compile:")
            for problem in problems:
                print("  " + problem)
            return 2
        if set(layout) & {"branches", "local"} or "data" in layout["companion"]:
            skill_text += ("\nReach companion files by address from [layout.json](../../layout.json), never by a "
                           "path literal: `fleet_guards.runtime.layout(source_root=REPO)` gives `read_path`, "
                           "`write_path` and `entries`; a launcher runs `python -m fleet_guards.layout_cli path "
                           "<repo> <address>`.\n")
    if isinstance(configuration, dict):
        skill_text += ("\nRead [CONFIG.md](../../CONFIG.md) before setting up, checking or migrating "
                       "configuration.\n")
    elif isinstance(configuration, str) and configuration.strip():
        selection["configuration"] = {"decision": "pending", "why": configuration.strip(),
                                      "reopen": "code first reads a setting"}
    else:
        selection["configuration"] = {"decision": "none", "why": "the skill reads no settings",
                                      "reopen": "code first reads a setting"}
    # SKILL.md L1 holds each principle's imperative; PHILOSOPHY.md holds its reason. One rule, two forms.
    skill_text += ("\n## Invariants\n\nReasons and rejected alternatives: "
                   "[PHILOSOPHY.md](../../PHILOSOPHY.md).\n\n")
    skill_text += "".join("%d. %s.\n" % (i, p["rule"].strip().rstrip("."))
                          for i, p in enumerate(principles, 1))

    plugin = {"name": name, "version": a.version, "description": description,
              "author": {"name": a.owner}, "homepage": "https://github.com/%s/%s" % (a.owner, name),
              "license": "MIT", "keywords": [kebab(t) for t in a.topics.split(",") if t.strip()] + ["skill"]}
    decision, _detail = render_docs.attribution(root, slug="%s/%s" % (a.owner, name))
    provenance = decision == "yes"

    print("Scaffolding %s (v%s) at %s" % (name, a.version, root))
    os.makedirs(root, exist_ok=True)
    emit_guards(root, a.force, name, today.isoformat())
    readme = sub(README_TMPL)
    readme_cn = sub(README_LANG_TMPL[lang]) if lang != "en" else None
    cn_path = artifact_catalog.pair_path("README.md", lang) if readme_cn else None
    if provenance:
        readme = apply_provenance.insert_section(readme, apply_provenance.SECTION_EN,
                                                 apply_provenance.section_en(name), ("## License",))
        if readme_cn:
            readme_cn = apply_provenance.insert_section(readme_cn, apply_provenance.SECTION_CN,
                                                        apply_provenance.section_cn(name), ("## 许可",))
        write(os.path.join(root, "CITATION.cff"), apply_provenance.citation_cff(
            name, a.owner, a.version, description), a.force)
    write(os.path.join(root, "README.md"), readme, a.force)
    if readme_cn:
        write(os.path.join(root, cn_path), readme_cn, a.force)
    write(os.path.join(root, "PHILOSOPHY.md"), philosophy, a.force)
    for path, content in optional_files.items():
        write(os.path.join(root, *path.split("/")), content, a.force)
    write(os.path.join(root, artifact_catalog.PROFILE), artifact_catalog.dump_profile(selection), a.force)
    write(os.path.join(root, "LICENSE"), sub(LICENSE_TMPL), a.force)
    write(os.path.join(root, ".gitignore"), GITIGNORE, a.force)
    write(os.path.join(root, "CHANGELOG.md"), sub(CHANGELOG_TMPL), a.force)
    write(os.path.join(root, ".claude-plugin", "plugin.json"),
          json.dumps(plugin, indent=2, ensure_ascii=False) + "\n", a.force)
    write(os.path.join(root, "skills", name, "SKILL.md"), skill_text, a.force)
    if layout is not None:
        emit_layout(root, layout, a.force)
        if not isinstance(configuration, dict):
            # Storage only: the same transitions file, so a later layout change has a schema to move from.
            write(os.path.join(root, "skills", name, "config", "migrations.json"),
                  migrations_text("Adopt layout.json"), a.force)
    if isinstance(configuration, dict):
        problems = emit_config(root, name, configuration, a.force)
        if problems:
            print("STOP: config.schema.json does not hold; fix the configuration answer and rerun with --force:")
            for problem in problems:
                print("  " + problem)
            return 2
        for rel, key in (("README.md", "en"), (cn_path, lang)):
            if not rel:
                continue
            readme_path = os.path.join(root, rel)
            with open(readme_path, encoding="utf-8") as f:
                text = f.read()
            anchor, section = CONFIG_SECTION[key]
            write(readme_path, text.replace(anchor, section + anchor, 1), True)
    for rel, _old, text in render_docs.planned(root, version=a.version, decision=decision):
        write(os.path.join(root, *rel.split("/")), text, True)

    for path, meta in selection["pending"].items():
        print("  pending: %s, until %s" % (path, meta["until"]))
    if a.owner.lower() == apply_provenance.OWNER.lower() and not provenance:
        print("  attribution: add %s/%s to skill-smith settings /attribution/repos, then run "
              "apply_provenance.py, to mark it Built with skill-smith" % (a.owner, name))
    facts = [e for e in artifact_catalog.load_catalog() if e["kind"] == "fact" and e.get("ask")
             and e["ask"]["id"] != "configuration" and answers.get(e["ask"]["id"])
             and not any(glob.glob(os.path.join(root, *p.rstrip("/").split("/")))
                         for p in artifact_catalog.paths_of(e))]
    for e in facts:
        print("  expected with the change that makes it true: %s" % " or ".join(artifact_catalog.paths_of(e)))
    print("\nNext: write the SKILL.md procedure (reference/triggering.md), add only what a step uses,")
    here = os.path.dirname(os.path.abspath(__file__))
    print("run one real use, then: python %s %s" % (os.path.join(here, "check_conformance.py"), root))
    print("With the change staged, the doc pass: python %s %s" % (os.path.join(here, "artifact_catalog.py"), root))
    print("First push: commit, then `git tag -a v%s -m v%s` and push with --follow-tags." % (a.version, a.version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
