#!/usr/bin/env python3
"""Render the Derived blocks of a skill repository from their homes (reference/config-spec.md section 4).

- `badges` in README.md and README_CN.md, from the badge rules in assets/catalog/catalog.json:
  plugin.json version and license, the config schema version, `.skill-profile.json` badges and the
  skill-smith attribution decision.
- For each language pair (`creator_language` and `paired` in `.skill-profile.json`), in both files:
  `languages`, the switcher line under the title (inserted when absent); `install`, the plugin
  install command; `docs`, the documentation list in that language, linking the creator-language
  copy of a document when one exists. `install` and the English `docs` are rendered in README.md
  wherever their markers are, paired or not, and a README without a `docs` block gets the CONFIG.md
  link instead. An attributed repository's
  provenance section is rewritten in both languages.
- CONFIG.md, which exists exactly when config.schema.json does: the blocks config-setup,
  config-documents, config-fields, config-assets, config-secrets, config-env and config-versions,
  from the schema, the layout (or storage rows) and migrations.json. Prose outside the markers is kept.
- `layout` in DATA.md (and DATA_CN.md) when layout.json exists: the tree with its descriptions.
- The README Documentation list links CONFIG.md exactly when it exists.
- `catalog` in skill-smith's own reference/repo-layout.md section 2: one index row per entry of
  assets/catalog/catalog.json.

A legacy `profile.json` selection record is renamed to `.skill-profile.json` first.

Usage:
  python render_docs.py <repo> [--check] [--only badges|config|catalog]

--check writes nothing and exits 1 when a block differs. Stdlib, plus this skill's own config
loader for the attribution list.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artifact_catalog  # noqa: E402

OWNER = "DaizeDong"
SCHEMA = "config.schema.json"
BLOCK = re.compile(r"<!-- generated:(?P<name>[a-z0-9-]+) -->\n.*?<!-- /generated:(?P=name) -->", re.S)


# --- small readers --------------------------------------------------------------------------------
def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return None


def load_json(path):
    text = read(path)
    return json.loads(text) if text is not None else None


def origin(root):
    p = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True)
    m = re.search(r"[:/]([A-Za-z0-9-]+)/([^/:]+?)(?:\.git)?/?\s*$", p.stdout.strip()) if p.returncode == 0 else None
    return (m.group(1), m.group(2)) if m else (None, None)


def cell(text):
    return " ".join(str(text if text is not None else "").split()).replace("|", "\\|")


def block(name, body):
    return "<!-- generated:%s -->\n%s\n<!-- /generated:%s -->" % (name, body.rstrip("\n"), name)


def put_block(text, name, body, anchor=None):
    """Replace block `name` in text, or insert it after `anchor` (a regex) or at the end."""
    new = block(name, body)
    pattern = re.compile(r"<!-- generated:%s -->\n.*?<!-- /generated:%s -->" % (name, name), re.S)
    if pattern.search(text):
        return pattern.sub(lambda _m: new, text, count=1)
    if anchor:
        m = re.search(anchor, text, re.M)
        if m:
            return text[:m.end()] + "\n" + new + "\n" + text[m.end():]
    return text.rstrip("\n") + "\n\n" + new + "\n"


# --- attribution ----------------------------------------------------------------------------------
def attribution(root, slug=None):
    """("yes" | "no" | "unresolved", note) for the Built with skill-smith mark on `root`.

    Positive only when the repository's origin owner is the skill-smith owner and its owner/name is
    in skill-smith's own `settings /attribution/repos`. An unreadable list is "unresolved"."""
    owner, name = slug.split("/", 1) if slug else origin(root)
    if not owner or owner.lower() != OWNER.lower():
        return "no", "origin owner is not %s" % OWNER
    if (name or "").lower() == "skill-smith":
        return "no", "skill-smith carries only its own CITATION.cff"
    try:
        import skill_config
        cfg = skill_config.load_config(__file__)
        repos = cfg.get("settings", "/attribution/repos") or ()
    except Exception as exc:  # noqa: BLE001  any unreadable list is unresolved, never a yes
        return "unresolved", "attribution unresolved (%s)" % type(exc).__name__
    slug = "%s/%s" % (owner, name)
    return ("yes" if slug.lower() in {r.lower() for r in repos} else "no"), slug


# --- badges ---------------------------------------------------------------------------------------
def shield(label, message, color, link):
    esc = lambda s: quote(str(s).replace("-", "--").replace("_", "__"), safe="")
    url = ("https://img.shields.io/badge/%s-%s-%s" % (esc(label), esc(message), color) if message
           else "https://img.shields.io/badge/%s-%s" % (esc(label), color))
    alt = "%s: %s" % (label, message) if message else label
    image = "![%s](%s)" % (alt, url)
    return "[%s](%s)" % (image, link) if link else image


def main_badges(root, version=None, decision=None):
    plugin = load_json(os.path.join(root, ".claude-plugin", "plugin.json")) or {}
    schema = load_json(os.path.join(root, SCHEMA))
    profile = artifact_catalog.load_profile(root)
    decision = decision or attribution(root)[0]
    out = []
    for rule in artifact_catalog.load_badges()["main"]:
        src = rule["source"]
        if src == "always":
            out.append(shield(rule["label"], rule["message"], rule["color"], rule["link"]))
        elif src == "plugin.version" and (version or plugin.get("version")):
            out.append(shield(rule["label"], "v" + (version or plugin["version"]), rule["color"], rule["link"]))
        elif src == "plugin.license" and plugin.get("license"):
            out.append(shield(rule["label"], plugin["license"], rule["color"], rule["link"]))
        elif src == "schema.version" and schema:
            out.append(shield(rule["label"], "v%d" % schema["x-config"]["schema_version"], rule["color"], rule["link"]))
        elif src == "profile.badges":
            out += [shield(b["label"], b["message"], b["color"], b.get("link")) for b in profile.get("badges", [])]
        elif src == "attribution" and decision == "yes":
            out.append(shield(rule["label"], rule["message"], rule["color"], rule["link"]))
    return "\n".join(out)


def visibility(owner, name):
    """PUBLIC or PRIVATE as the host reports it: GitHub through gh, else the machine's visibility map
    (~/.pii-guard/visibility.json, `owner/name` -> visibility); None when neither knows."""
    try:
        p = subprocess.run(["gh", "api", "repos/%s/%s" % (owner, name), "--jq", ".visibility"],
                           capture_output=True, text=True, timeout=30)
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout.strip().upper()
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        known = load_json(os.path.expanduser(os.path.join("~", ".pii-guard", "visibility.json"))) or {}
    except ValueError:
        return None
    value = known.get(("%s/%s" % (owner, name)).lower()) if isinstance(known, dict) else None
    return value.upper() if isinstance(value, str) else None


def companion_badges(main, companion):
    plugin = load_json(os.path.join(main, ".claude-plugin", "plugin.json")) or {}
    m_owner, m_name = origin(main)
    c_owner, c_name = origin(companion)
    same = bool(m_owner and c_owner and m_owner.lower() == c_owner.lower())
    stamp = load_json(os.path.join(companion, ".skill-config.json")) or {}
    tasks = (load_json(os.path.join(main, "automation", "tasks.json")) or {}).get("tasks") or []
    out = []
    for rule in artifact_catalog.load_badges()["companion"]:
        src = rule["source"]
        if src == "plugin.name" and plugin.get("name"):
            link = "https://github.com/%s/%s" % (m_owner, m_name) if same else None
            out.append(shield(rule["label"], plugin["name"], rule["color"], link))
        elif src == "visibility":
            private = c_owner and visibility(c_owner, c_name) == "PRIVATE"
            out.append(shield("Private" if private else "Companion", None, rule["color"], None))
        elif src == "stamp.version" and isinstance(stamp.get("schema_version"), int):
            link = "https://github.com/%s/%s/blob/main/CONFIG.md" % (m_owner, m_name) if same else None
            out.append(shield(rule["label"], "v%d" % stamp["schema_version"], rule["color"], link))
        elif src == "tasks.count" and tasks:
            out.append(shield(rule["label"], str(len(tasks)), rule["color"], None))
    return "\n".join(out)


def with_badges(text, badges):
    """README text with its badge block replaced; a first conversion replaces the loose badge lines."""
    if "<!-- generated:badges -->" in text:
        return put_block(text, "badges", badges)
    lines = text.split("\n")
    head = [i for i, line in enumerate(lines[:40]) if line.startswith("[![")]
    if head:
        start, end = head[0], head[0]
        while end + 1 < len(lines) and lines[end + 1].startswith("[!["):
            end += 1
        return "\n".join(lines[:start] + [block("badges", badges)] + lines[end + 1:])
    title = next((i for i, line in enumerate(lines) if line.startswith("# ")), -1)
    at = title + 1
    while at < len(lines) and lines[at].strip() == "":
        at += 1
    while at < len(lines) and lines[at].strip() and not lines[at].startswith("#"):
        at += 1
    return "\n".join(lines[:at] + ["", block("badges", badges)] + lines[at:])


# --- language pairs -------------------------------------------------------------------------------
def switcher(doc, lang, en, cn):
    """The switcher line for `doc` of a pair (en, cn): the current language in bold, the other linked."""
    names = (artifact_catalog.load_languages()["en"]["name"], artifact_catalog.load_languages()[lang]["name"])
    links = (os.path.basename(en), os.path.basename(cn))
    return " | ".join("**%s**" % n if d == doc else "[%s](%s)" % (n, link)
                      for n, d, link in zip(names, (en, cn), links))


def with_switcher(text, body):
    if "<!-- generated:languages -->" in text:
        return put_block(text, "languages", body)
    m = re.search(r"^# .*$", text, re.M)
    at = m.end() if m else 0
    return text[:at] + ("\n\n" if m else "") + block("languages", body) + ("" if m else "\n\n") + text[at:]


def install_body(root):
    plugin = load_json(os.path.join(root, ".claude-plugin", "plugin.json")) or {}
    m = re.search(r"github\.com/([^/]+)/([^/]+?)/?$", plugin.get("homepage") or "")
    owner, name = (m.group(1), m.group(2)) if m else origin(root)
    return "```text\n/plugin install github:%s/%s\n```" % (owner, name)


def doc_list(root):
    """The reader documents the README lists: PHILOSOPHY.md, CONFIG.md when present, selected files."""
    profile = artifact_catalog.load_profile(root)
    docs = {"PHILOSOPHY.md"} | {d for d in profile["selected"] if not d.endswith("/")}
    if os.path.isfile(os.path.join(root, "CONFIG.md")):
        docs.add("CONFIG.md")
    lang = artifact_catalog.creator_language(profile)
    if lang != "en" and lang in artifact_catalog.load_languages():
        docs.discard(artifact_catalog.pair_path("README.md", lang))
    return sorted(d for d in docs if os.path.exists(os.path.join(root, *d.split("/"))))


def docs_body(root, lang=None):
    """The `docs` list in English, or in `lang` linking each creator-language copy that exists."""
    out = []
    for d in doc_list(root):
        if lang:
            cn = artifact_catalog.pair_path(d, lang)
            if os.path.isfile(os.path.join(root, *cn.split("/"))):
                out.append("- [%s](%s)" % (cn, cn))
                continue
            out.append("- [%s](%s)%s" % (d, d, artifact_catalog.load_languages()[lang].get("english_only", "")))
        else:
            out.append("- [%s](%s)" % (d, d))
    return "\n".join(out)


def pair_edits(root, decision, current):
    """{relpath: new text} for both files of every language pair, starting from `current` texts."""
    import apply_provenance
    profile = artifact_catalog.load_profile(root)
    lang = artifact_catalog.creator_language(profile)
    out = {}
    plugin = load_json(os.path.join(root, ".claude-plugin", "plugin.json")) or {}
    name = plugin.get("name") or os.path.basename(root)
    for en, cn in artifact_catalog.pairs(root, profile):
        for doc, doc_lang in ((en, None), (cn, lang)):
            text = current.get(doc, read(os.path.join(root, *doc.split("/"))))
            if text is None:
                continue
            text = with_switcher(text, switcher(doc, lang, en, cn))
            if doc in ("README.md", artifact_catalog.pair_path("README.md", lang)):
                if doc_lang and "<!-- generated:docs -->" in text:
                    text = put_block(text, "docs", docs_body(root, doc_lang))
                heading, section, anchor = ((apply_provenance.SECTION_CN, apply_provenance.section_cn, "## 许可")
                                            if doc_lang else (apply_provenance.SECTION_EN, apply_provenance.section_en,
                                                              "## License"))
                if decision == "yes" and re.search(r"^" + re.escape(heading), text, re.M):
                    text = apply_provenance.insert_section(text, heading, section(name), (anchor,))
            out[doc] = text
    return out


# --- CONFIG.md --------------------------------------------------------------------------------------
def _skill(root):
    """The target's declarations through skill-smith's own loader template (no companion read)."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "config", "skill_config.py")
    spec = importlib.util.spec_from_file_location("_skill_config_template", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Skill(os.path.join(root, SCHEMA))


LAYOUT_FILE = "layout.json"


def compile_layout(root):
    """The compiled layout.json of a repository, or None when it has none (fleet_guards required)."""
    value = load_json(os.path.join(root, LAYOUT_FILE))
    if value is None:
        return None
    try:
        from fleet_guards.runtime import layout_module
    except ImportError as exc:
        raise SystemExit('fleet_guards is not importable; run: pip install -e "$(git config --get fleet.guards)"') from exc
    return layout_module().compile_value(value)


def _config_join(root):
    """{config address: how config.schema.json reads it}."""
    schema = load_json(os.path.join(root, SCHEMA)) or {}
    x = schema.get("x-config") or {}
    joins = {}
    for doc, spec in (x.get("documents") or {}).items():
        joins[spec.get("node") or spec.get("artifact")] = "validated by `config.schema.json` document `%s`" % doc
    for aid, spec in (x.get("assets") or {}).items():
        joins[spec.get("node") or spec.get("artifact")] = "asset `%s`" % aid
    for name, spec in (x.get("secrets") or {}).items():
        for source in spec.get("sources", []):
            if source.startswith("node:"):
                joins[source[5:].split("#")[0]] = "secret `%s`" % name
    return joins


def layout_tree(root, skill_name=None):
    """The layout.json tree as an indented Markdown list: path, address, description and attributes."""
    lay = compile_layout(root)
    joins = _config_join(root)
    skill_name = skill_name or lay.skill
    heads = {"companion:config": "`config/`: owner-written settings, never written by the skill",
             "companion:secrets": "`secrets/`: credentials, never printed",
             "companion:data": "`data/`: everything else the skill keeps",
             "local": "local, `%%LOCALAPPDATA%%/skill-local/%s-<id8>/`: losable caches, logs and scratch" % skill_name}
    branches = lay.value.get("branches") or {}
    lines = []
    for depth, label, node in lay.walk():
        if node is None:
            if label.startswith("branch:"):
                name = label.split(":", 1)[1]
                head = "branch `%s`, checked out at `.git/%s/`: %s" % (name, name, branches[name]["description"].rstrip("."))
            else:
                head = heads[label]
            lines.append("- %s" % head)
            continue
        spec = node.spec
        shown = spec.get("path") or ""
        if node.shape == "collection":
            shown = "%s/%s" % (shown, spec["entry"])
        elif node.shape == "each":
            shown = "%s/%s/" % (shown, spec["each"])
        elif node.shape in ("tree", "group") and shown:
            shown += "/"
        if node.pinned:
            shown = "%s (at the companion root)" % shown
        attrs = []
        if node.writer != "skill" and node.section != "config":
            attrs.append("written by the %s" % node.writer)
        if node.track:
            attrs.append("%s, recovery %s" % ("versioned" if node.track == "versioned" else "local, ignored", node.recovery))
        if node.protect:
            attrs.append("protected")
        if node.rebuild:
            attrs.append("rebuild: `%s`" % node.rebuild)
        if node.address in joins:
            attrs.append(joins[node.address])
        text = cell(node.description or "group").rstrip(".")
        lines.append("%s- %s`%s`: %s%s." % ("  " * depth, ("`%s` " % shown) if shown else "", node.address, text,
                                              (" (%s)" % "; ".join(attrs)) if attrs else ""))
    return "\n".join(lines)


def companion_gitignore(root):
    """The companion .gitignore under layout.json; the same text config_cli.py init and migrate write."""
    import importlib.util
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "config")
    sys.path.insert(0, here)
    try:
        spec = importlib.util.spec_from_file_location("_config_cli_template", os.path.join(here, "config_cli.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(here)
    lay = compile_layout(root)
    return "# Generated from layout.json of %s; regenerate, do not edit.\n%s%s" % (
        lay.skill, module.TRANSIENT, "".join(line + "\n" for line in lay.gitignore_lines()))


def layout_body(root):
    lay = compile_layout(root)
    parts = ["`.companion`", "`.skill-config.json`", "`README.md`", "`.gitignore`"]
    parts += ["`automation/tasks.local.json`"] if "automation" in lay.optional else []
    parts += ["`notes/` (the owner's, never read by the skill)"] if "notes" in lay.optional else []
    return "\n".join(["Generated from `layout.json`. Code asks for an address; the tree decides the path.", "",
                      layout_tree(root), "", "Skeleton: %s." % ", ".join(parts)])


def type_text(node, skill=None):
    t = node.get("type")
    text = " or ".join(t) if isinstance(t, list) else (t or "any")
    if "enum" in node:
        text += ": " + ", ".join("`%s`" % json.dumps(v) for v in node["enum"])
    if t == "array" and isinstance(node.get("items"), dict):
        items = skill.resolve(node["items"]) if skill else node["items"]
        inner = items.get("type") or "object"
        text = "array of %s" % (inner if isinstance(inner, str) else " or ".join(inner))
    return text


def field_rows(skill, doc):
    """[(pointer, node, required, is_group)] in schema order, groups included."""
    rows = []

    def visit(node, parts, required):
        node = skill.resolve(node)
        if node.get("type") == "object" and "properties" in node:
            if parts:
                rows.append(("/" + "/".join(parts), node, required, True))
            for key, sub in node["properties"].items():
                visit(sub, parts + [key], key in node.get("required", []))
            if isinstance(node.get("additionalProperties"), dict):
                visit(node["additionalProperties"], parts + ["*"], False)
        else:
            rows.append(("/" + "/".join(parts), node, required, False))
            items = skill.resolve(node.get("items")) if isinstance(node.get("items"), dict) else {}
            if node.get("type") == "array" and items.get("type") == "object" and "properties" in items:
                for key, sub in items["properties"].items():
                    visit(sub, parts + ["*", key], key in items.get("required", []))

    visit(skill.doc_schema(doc), [], True)
    return rows


def config_blocks(root):
    skill = _skill(root)
    x, cli = skill.x, skill.cli
    blocks = {}
    env = x["discovery"]["env"]
    if skill.layout:
        found = "Discovery: `--config-dir`, then `%s`, then a proven sibling `%s`; `%s_DATA_DIR` is retired "                 "and refused." % (env, x["discovery"]["sibling"], env[:-len("_CONFIG")])
    else:
        found = "Discovery: `--config-dir`, then `%s`, then `%s_DATA_DIR` when it ends in `data`, then a "                 "proven sibling `%s`." % (env, env[:-len("_CONFIG")], x["discovery"]["sibling"])
    setup = [found, "", "```bash",
             "%s init --config-dir <private-clone>" % cli]
    for doc, parts, node in skill.required_without_default():
        setup.append("%s set %s /%s <value>" % (cli, doc, "/".join(parts)))
    setup += ["%s doctor" % cli, "```"]
    optional = []
    for doc in skill.documents():
        if skill.is_collection(doc):
            continue
        for pointer, node, _required, group in field_rows(skill, doc):
            if group and node.get("x-optional"):
                needs = [k for k in node.get("required", [])]
                optional.append("- `%s %s` is off while absent; turn it on with %s." % (
                    doc, pointer, " and ".join("`set %s %s/%s <value>`" % (doc, pointer, k) for k in needs)
                    if needs else "`set` on any of its fields"))
    if optional:
        setup += ["", "Optional groups:", ""] + optional
    blocks["config-setup"] = "\n".join(setup)

    rows = ["| Document | Path | Shape | Activity |", "|---|---|---|---|"]
    for doc in skill.documents():
        node = skill.resolve(skill.schema["properties"][doc])
        rows.append("| `%s` | `%s` | %s | %s |" % (
            doc, skill.doc_pattern(doc), "collection, one file per item" if skill.is_collection(doc) else "single",
            "optional" if node.get("x-optional") else "always active"))
    blocks["config-documents"] = "\n".join(rows)

    parts_out = []
    for doc in skill.documents():
        parts_out.append("### `%s`\n" % doc)
        if skill.is_collection(doc):
            parts_out.append("Each file `%s` is one item; the file name is its key.\n" % skill.doc_pattern(doc))
        table = ["| Pointer | Type | Default | Scope | Override | Description |", "|---|---|---|---|---|---|"]
        notes = []
        for pointer, node, required, group in field_rows(skill, doc):
            if group:
                default = "off while absent" if node.get("x-optional") else "always active"
                table.append("| `%s` | group | %s | | | %s |" % (pointer, default, cell(node.get("description", ""))))
                continue
            default = "required" if required else ("`%s`" % json.dumps(node["default"]) if "default" in node else "none")
            override = ", ".join("`%s`" % node[k] for k in ("x-env", "x-cli") if node.get(k))
            path_kind = " Path: %s." % node["x-path"] if node.get("x-path") else ""
            table.append("| `%s` | %s | %s | %s | %s | %s |" % (
                pointer, cell(type_text(node, skill)), cell(default), node.get("x-scope", ""), override,
                cell(node.get("description", "") + path_kind)))
            extra = []
            if node.get("x-doc"):
                extra.append(node["x-doc"].strip())
            if node.get("examples"):
                extra.append("Synthetic example: %s." % ", ".join("`%s`" % json.dumps(e, ensure_ascii=False)
                                                                  for e in node["examples"]))
            if extra:
                notes.append("- `%s`: %s" % (pointer, " ".join(extra)))
        parts_out.append("\n".join(table) + "\n")
        if notes:
            parts_out.append("\n".join(notes) + "\n")
    blocks["config-fields"] = "\n".join(parts_out)

    assets = x.get("assets", {})
    blocks["config-assets"] = "\n".join(
        ["| Asset | Path | Format | Required | Description |", "|---|---|---|---|---|"]
        + ["| `%s` | `%s` | %s | %s | %s |" % (a, skill.rows[skill.ref_of(s)]["path_pattern"], s["format"],
                                               "yes" if s["required"] else "no", cell(s["description"]))
           for a, s in assets.items()]) if assets else "No assets are declared."
    secrets = x.get("secrets", {})
    blocks["config-secrets"] = "\n".join(
        ["Resolved only inside a run, first present source first; never printed.", "",
         "| Secret | Sources in Order | Description |", "|---|---|---|"]
        + ["| `%s` | %s | %s |" % (n, ", ".join("`%s`" % src for src in s["sources"]), cell(s["description"]))
           for n, s in secrets.items()]) if secrets else "No secrets are declared."
    env = x.get("env", {})
    blocks["config-env"] = "\n".join(
        ["| Variable | Type | Description |", "|---|---|---|"]
        + ["| `%s` | %s | %s |" % (n, s["type"], cell(s["description"])) for n, s in env.items()]
    ) if env else "No runtime variables beyond the field overrides above."
    lines = []
    for t in skill.migrations:
        line = "- Schema %d (%s): %s." % (t["to"], t["kind"], t["summary"].rstrip("."))
        for dc in t.get("default_changes", []):
            line += " Default of `%s` changed from `%s` to `%s`; existing companions %s." % (
                dc["pointer"], json.dumps(dc["old"]), json.dumps(dc["new"]),
                "keep the old value" if dc["existing"] == "keep" else "take the new value")
        lines.append(line)
    blocks["config-versions"] = "\n".join(lines) or "No transitions are declared."
    return blocks


SECTIONS = [("config-setup", "First Setup"), ("config-documents", "Documents"), ("config-fields", "Fields"),
            ("config-assets", "Assets"), ("config-secrets", "Secrets"), ("config-env", "Environment"),
            ("config-versions", "Versions")]


def render_config(root, current):
    blocks = config_blocks(root)
    skill_name = (load_json(os.path.join(root, SCHEMA)) or {}).get("x-config", {}).get("skill", "")
    text = current or (
        "# Configuration\n\nEverything %s reads from its private companion. The schema is "
        "[config.schema.json](config.schema.json); the blocks below are generated from it, the companion "
        "layout and the migrations, and the prose around them covers workflows.\n\nTo upgrade a companion "
        "after a release, run `%s migrate`, read the plan, then rerun it with `--apply` and commit in the "
        "companion.\n" % (skill_name, _skill(root).cli))
    for name, heading in SECTIONS:
        if "<!-- generated:%s -->" % name in text:
            text = put_block(text, name, blocks[name])
        else:
            text = text.rstrip("\n") + "\n\n## %s\n\n%s\n" % (heading, block(name, blocks[name]))
    return text


def with_doc_link(text, present):
    link = "- [CONFIG.md](CONFIG.md)"
    has = re.search(r"^- \[CONFIG\.md\]\(CONFIG\.md\)\r?\n", text, re.M)
    if present and not has:
        m = re.search(r"^## Documentation[ \t]*\r?\n\r?\n", text, re.M)
        if m:
            return text[:m.end()] + link + "\n" + text[m.end():]
        m = re.search(r"^## License", text, re.M)
        insert = "## Documentation\n\n%s\n\n" % link
        return text[:m.start()] + insert + text[m.start():] if m else text.rstrip("\n") + "\n\n" + insert
    if not present and has:
        return text[:has.start()] + text[has.end():]
    return text


# --- the artifact catalog index -------------------------------------------------------------------
LAYOUT = "skills/skill-smith/reference/repo-layout.md"
KINDS = {"required": "Required", "fact": "Fact-driven", "derived": "Derived", "optional": "Optional",
         "paired": "Paired", "companion": "Companion"}


def catalog_table():
    """The repo-layout.md section 2 index, one row per catalog.json entry."""
    rows = ["| Artifact | Kind | Signal | Pending Until | Watched Paths |", "|---|---|---|---|---|"]
    for entry in artifact_catalog.load_catalog():
        ask = entry.get("ask") or {}
        if entry["kind"] == "derived":
            signal = "Follows `%s`" % entry["from"]
        elif ask:
            signal = cell(ask["question"])
        else:
            signal = {"required": "Always", "companion": "Lives in the companion"}.get(entry["kind"], "The fact holds in code")
        rows.append("| %s | %s | %s | %s | %s |" % (
            ", ".join("`%s`" % p for p in artifact_catalog.paths_of(entry)), KINDS[entry["kind"]], signal,
            cell(entry.get("until")), ", ".join("`%s`" % w for w in entry.get("watch") or [])))
    return "\n".join(rows)


# --- the command ------------------------------------------------------------------------------------
def planned(root, only=None, version=None, decision=None):
    """[(relpath, old text or None, new text)] for every Derived file that would change."""
    edits = []
    schema = os.path.isfile(os.path.join(root, SCHEMA))
    if only in (None, "badges"):
        badges = main_badges(root, version, decision)
        texts = {}
        for rel in ("README.md", "README_CN.md"):
            old = read(os.path.join(root, rel))
            if old is None:
                continue
            new = with_badges(old, badges)
            if only is None:
                if "<!-- generated:install -->" in new:
                    new = put_block(new, "install", install_body(root))
                if rel == "README.md":
                    if "<!-- generated:docs -->" in new:
                        new = put_block(new, "docs", docs_body(root, None))
                    else:
                        new = with_doc_link(new, schema)
            texts[rel] = new
        if only is None:
            texts.update(pair_edits(root, decision or attribution(root)[0], texts))
        for rel, new in texts.items():
            old = read(os.path.join(root, *rel.split("/")))
            if new != old:
                edits.append((rel, old, new))
    if only in (None, "config") and schema:
        old = read(os.path.join(root, "CONFIG.md"))
        new = render_config(root, old)
        if new != old:
            edits.append(("CONFIG.md", old, new))
    if only in (None, "config") and os.path.isfile(os.path.join(root, LAYOUT_FILE)):
        for rel in ("DATA.md", "DATA_CN.md"):
            old = read(os.path.join(root, rel))
            if old is None:
                continue
            body = layout_body(root)
            if "<!-- generated:layout -->" in old:
                new = put_block(old, "layout", body)
            else:
                new = old.rstrip("\n") + "\n\n## %s\n\n%s\n" % ("Layout" if rel == "DATA.md" else "目录结构", block("layout", body))
            if new != old:
                edits.append((rel, old, new))
    if only in (None, "catalog"):
        old = read(os.path.join(root, LAYOUT))
        if old is not None and "<!-- generated:catalog -->" in old:
            new = put_block(old, "catalog", catalog_table())
            if new != old:
                edits.append((LAYOUT, old, new))
    return edits


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the Derived README badges, CONFIG.md and catalog blocks.")
    ap.add_argument("repo")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", choices=("badges", "config", "catalog"))
    a = ap.parse_args(argv)
    root = os.path.abspath(os.path.expanduser(a.repo))
    if not a.check:
        note = artifact_catalog.rename_legacy_profile(root)
        if note:
            print(note)
    decision, note = attribution(root)
    if decision == "unresolved":
        print(note + "; the Built with skill-smith badge is left out until the list is readable")
    edits = planned(root, a.only)
    for rel, _old, new in edits:
        if a.check:
            print("%s differs from its generated blocks" % rel)
            continue
        with open(os.path.join(root, *rel.split("/")), "w", encoding="utf-8", newline="") as f:
            f.write(new)
        print("wrote %s" % rel)
    if not edits:
        print("Derived blocks current")
    return 1 if a.check and edits else 0


if __name__ == "__main__":
    sys.exit(main())
