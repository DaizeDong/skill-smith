#!/usr/bin/env python3
"""Write a companion repository's README.md (and, under layout.json, its .gitignore) from its main
repository's declarations.

Generated blocks, all from declarations and none from what happens to exist on disk:
- `badges`: the companion row of the catalog badge rules (companion of, visibility, config schema
  from the committed stamp, task count).
- `companion-configuration`: every declared document, asset and secret with path, purpose,
  required or optional, and setup command (from config.schema.json and layout.json).
- `companion-layout`: the layout.json tree with descriptions, roots, pinned nodes and the config
  schema join. A repository that has not migrated renders its storage.contract.json rows (or the
  `data` list of .dataclass.json) as a table instead.
- `companion-tasks`: only when the main repository declares tasks.
Hand-written purpose lines and runbook pointers stay outside the markers; on first conversion the
old prose is moved below them. Presence and readiness belong to `config_cli.py doctor`, never here.
Under layout.json the .gitignore is generated (transient files plus each secret with track local),
and a storage-only skill (no config.schema.json) also gets `.companion` and `.skill-config.json`
at schema 1, since it has no config_cli.py to write them; otherwise the baseline is written when the companion has none. Companion files that no node owns
are listed; nothing is deleted. See reference/companion-layout.md.

Usage:
  python companion_readme.py <main-repo> <companion-repo> [--check]

--check writes nothing and exits 1 when the README differs or an undeclared entry exists.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_docs  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "companion")
BASELINE = {".git", "README.md", ".gitignore", ".gitattributes", ".companion"}
TRANSIENT = ("__pycache__", ".pytest_cache", ".scratch", ".staging", ".runtime-tmp", "scratch",
             "tmp", "temp", "*.tmp", "*.log", "*.stackdump", "*.lock", "*.stamp")
OLD_GENERATED = re.compile(r"\n## Layout\n\nGenerated from `")


def asset(name):
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


cell = render_docs.cell


def declarations(main):
    """[(pattern, purpose, producer, artifact_id or None)] from the storage contract or .dataclass.json.

    A repository with layout.json returns [] here: its layout block is the tree, not rows."""
    if os.path.isfile(os.path.join(main, "layout.json")):
        return []
    contract = render_docs.load_json(os.path.join(main, "storage.contract.json"))
    if contract and contract.get("artifacts"):
        return [(("%s:%s" % (a["branch"], a["path_pattern"])) if a.get("branch") else a["path_pattern"],
                 a.get("purpose", ""), a.get("producer", ""), a["artifact_id"])
                for a in contract["artifacts"]]
    dataclass = render_docs.load_json(os.path.join(main, ".dataclass.json"))
    if dataclass and dataclass.get("data"):
        return [(p, "DATA declared by the main repository", "main repository runtime", None)
                for p in dataclass["data"]]
    raise SystemExit("REFUSED: %s declares no DATA (no storage.contract.json artifacts and no "
                     ".dataclass.json data list); declare it there first." % main)


def config_rows(main):
    """(rows of the configuration table, artifact ids they cover)."""
    if not os.path.isfile(os.path.join(main, "config.schema.json")):
        return [], set()
    skill = render_docs._skill(main)
    x, rows, used = skill.x, [], set()
    required = {doc for doc, _p, _n in skill.required_without_default()}
    for doc, spec in x.get("documents", {}).items():
        row = skill.rows[skill.ref_of(spec)]
        used.add(skill.ref_of(spec))
        node = skill.resolve(skill.schema["properties"][doc])
        collection = skill.is_collection(doc)
        if node.get("x-optional"):
            need = "optional"
        elif collection and skill.doc_schema(doc).get("required"):
            need = "required values per item"
        else:
            need = "required values" if doc in required else "defaults apply"
        rows.append("| `%s` | %s | %s | `%s set %s ...` |" % (row["path_pattern"], cell(row["purpose"]), need,
                                                           os.path.basename(x.get("commands", {}).get("cli", "config_cli.py")),
                                                           "%s:<key>" % doc if collection else doc))
    for aid, spec in x.get("assets", {}).items():
        used.add(skill.ref_of(spec))
        rows.append("| `%s` | %s | %s | write the file |" % (skill.rows[skill.ref_of(spec)]["path_pattern"],
                                                           cell(spec["description"]), "required" if spec["required"] else "optional"))
    for name, spec in x.get("secrets", {}).items():
        for source in spec["sources"]:
            if skill.source_ref(source):
                artifact, key = skill.source_ref(source)
                used.add(artifact)
                rows.append("| `%s` | Secret `%s`: %s | first present source wins | write %s |" % (
                    skill.rows[artifact]["path_pattern"], name, cell(spec["description"]),
                    "key `%s`" % key if key else "the value"))
            else:
                rows.append("| env `%s` | Secret `%s`: %s | first present source wins | set it in the launcher |" % (
                    source[4:], name, cell(spec["description"])))
    for rid in ("config-stamp",):
        if rid in skill.rows:
            used.add(rid)
    return rows, used


def render_blocks(main, companion, rows):
    main_name = os.path.basename(os.path.abspath(main))
    m_owner, m_repo = render_docs.origin(main)
    blocks = {"badges": render_docs.companion_badges(main, companion)}
    conf, used = config_rows(main)
    if conf:
        cli = render_docs._skill(main).cli[len("python "):]
        blocks["companion-configuration"] = "\n".join(
            ["## Configuration", "", "Declared by `config.schema.json` in %s; `python %s doctor` reports what is present "
             "and ready." % (m_repo or main_name, cli), "",
             "| Path | Purpose | Needs | Setup |", "|---|---|---|---|"] + conf)
    layout = [r for r in rows if r[3] not in used]
    if os.path.isfile(os.path.join(main, "layout.json")):
        head = ["## Layout", "", "Generated from `layout.json` of %s; code asks for an address and the tree decides "
                "the path. A file no node owns is declared there or removed." % (m_repo or main_name), "",
                render_docs.layout_tree(main), "", "Skeleton: `README.md`, `.gitignore`, `.companion`, "
                "`.skill-config.json`%s." % "".join(", `%s`" % p for p in skeleton_optional(main))]
    else:
        head = (["## Layout", "", "Generated from the storage contract of %s. Any top-level entry not listed here is "
                 "declared there or removed." % (m_repo or main_name), "",
                 "| Path | What It Holds | Written By |", "|---|---|---|"]
                + ["| `%s` | %s | %s |" % (cell(p), cell(w), cell(b)) for p, w, b, _a in layout])
    blocks["companion-layout"] = "\n".join(
        head
        + ["", "## Sync and Privacy", "",
           "Writers commit DATA here and push to the private remote. This repository holds real data: keep it "
           "PRIVATE and never copy its files into %s." % (m_repo or main_name)])
    tasks = (render_docs.load_json(os.path.join(main, "automation", "tasks.json")) or {}).get("tasks") or []
    if tasks:
        blocks["companion-tasks"] = "\n".join(
            ["## Tasks", "", "Declared in `automation/tasks.json` of %s; machine choices go in "
             "`automation/tasks.local.json` here." % (m_repo or main_name), ""]
            + ["- `%s` (%s): %s" % (t["id"], cell((t.get("trigger") or {}).get("type", "")) + (
                " %s" % t["trigger"]["at"] if (t.get("trigger") or {}).get("at") else ""), cell(t.get("purpose", "")))
               for t in tasks])
    return blocks


def render(main, companion, rows, current):
    m_owner, m_repo = render_docs.origin(main)
    c_owner, c_repo = render_docs.origin(companion)
    same = bool(m_owner and c_owner and m_owner.lower() == c_owner.lower())
    main_name = m_repo or os.path.basename(os.path.abspath(main))
    comp_name = c_repo or os.path.basename(os.path.abspath(companion))
    main_ref = ("[%s](https://github.com/%s/%s)" % (main_name, m_owner, main_name)) if same else main_name
    blocks = render_blocks(main, companion, rows)
    if current is None or OLD_GENERATED.search(current):
        current = None
    if current is None or "<!-- generated:" not in current:
        prose = "" if current is None else "\n" + re.sub(r"^# [^\n]*\n+", "", current).strip() + "\n"
        text = "# %s\n\n%s\n\nPrivate companion data for %s.\n" % (comp_name, render_docs.block("badges", blocks["badges"]), main_ref)
        for name in ("companion-configuration", "companion-layout", "companion-tasks"):
            if name in blocks:
                text += "\n" + render_docs.block(name, blocks[name]) + "\n"
        return text + prose
    text = current
    for name, body in blocks.items():
        text = render_docs.put_block(text, name, body)
    for name in ("companion-configuration", "companion-tasks"):
        if name not in blocks:
            text = re.sub(r"\n?<!-- generated:%s -->\n.*?<!-- /generated:%s -->\n?" % (name, name), "\n", text, flags=re.S)
    return text


def top_level(pattern):
    first = pattern.replace("\\", "/").lstrip("/").split("/", 1)[0]
    return first or None


def skeleton_optional(main):
    lay = render_docs.compile_layout(main)
    return (["automation/tasks.local.json"] if "automation" in lay.optional else []) + (
        ["notes/"] if "notes" in lay.optional else [])


SKELETON = {"README.md", ".gitignore", ".gitattributes", ".companion", ".skill-config.json"}


def unowned(main, companion):
    """Tracked or present companion files that no layout node owns (skeleton and ignored files aside)."""
    from fleet_guards.runtime import layout
    lay = layout(source_root=os.path.abspath(main), companion=companion)
    p = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=companion,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode:
        raise SystemExit("git ls-files failed in %s: %s" % (companion, p.stderr.strip()))
    allowed = set(SKELETON) | {o.rstrip("/") for o in skeleton_optional(main)}
    found = {}
    for rel in (f for f in p.stdout.split("\0") if f):
        if rel in allowed or rel.split("/")[0] == "notes" and "notes" in allowed:
            continue
        if lay.owner(os.path.join(companion, *rel.split("/"))) is None:
            top = "/".join(rel.split("/")[:2])
            found[top] = found.get(top, 0) + 1
    return sorted(found.items())


def skeleton(main, companion, check):
    """A storage-only skill (layout.json, no config.schema.json) has no config_cli.py to stamp its companion:
    write `.companion` and `.skill-config.json` at schema 1 here. With a schema, `config_cli.py init` owns both."""
    if os.path.isfile(os.path.join(main, "config.schema.json")):
        return 0
    name = render_docs.load_json(os.path.join(main, "layout.json"))["skill"]
    version = (render_docs.load_json(os.path.join(main, ".claude-plugin", "plugin.json")) or {}).get("version")
    want = {".companion": name + "\n"}
    if not os.path.isfile(os.path.join(companion, ".skill-config.json")):
        want[".skill-config.json"] = json.dumps({"skill": name, "schema_version": 1,
                                                 "release": "v" + version if version else None}, indent=2) + "\n"
    status = 0
    for rel, body in want.items():
        path = os.path.join(companion, rel)
        if render_docs.read(path) == body:
            continue
        if check:
            print("%s is missing or names another skill" % rel)
            status = 1
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
            print("wrote: %s" % path)
    return status


def undeclared(companion, rows):
    tops = [t for t in (top_level(r[0]) for r in rows if ":" not in r[0]) if t]
    found = []
    for entry in sorted(os.listdir(companion)):
        if entry in BASELINE or any(fnmatch.fnmatch(entry, t) for t in tops):
            continue
        transient = any(fnmatch.fnmatch(entry, t) for t in TRANSIENT)
        found.append((entry, transient))
    return found


def main():
    ap = argparse.ArgumentParser(description="Write a companion README from its main repository's declarations.")
    ap.add_argument("main")
    ap.add_argument("companion")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    main_root, comp = os.path.abspath(a.main), os.path.abspath(a.companion)
    rows = declarations(main_root)
    layout_v2 = os.path.isfile(os.path.join(main_root, "layout.json"))
    readme = os.path.join(comp, "README.md")
    status = skeleton(main_root, comp, a.check) if layout_v2 else 0  # first: the README badge reads the stamp
    current = render_docs.read(readme)
    text = render(main_root, comp, rows, current)
    if a.check:
        if current != text:
            print("README.md differs from the generated blocks")
            status = 1
    elif current != text:
        with open(readme, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("wrote: %s (%d lines)" % (readme, text.count("\n")))
    gitignore = os.path.join(comp, ".gitignore")
    if layout_v2:
        want = render_docs.companion_gitignore(main_root)
        if render_docs.read(gitignore) != want:
            if a.check:
                print(".gitignore differs from the one generated from layout.json")
                status = 1
            else:
                with open(gitignore, "w", encoding="utf-8", newline="\n") as f:
                    f.write(want)
                print("wrote: %s" % gitignore)
        for top, count in unowned(main_root, comp):
            status = 1 if a.check else status
            print("UNOWNED: %s (%d file%s); declare a node in layout.json or remove them"
                  % (top, count, "" if count == 1 else "s"))
        return status
    if not os.path.isfile(gitignore):
        if a.check:
            print("missing .gitignore baseline")
            status = 1
        else:
            with open(gitignore, "w", encoding="utf-8", newline="\n") as f:
                f.write(asset("gitignore.tmpl"))
            print("wrote: %s" % gitignore)
    for entry, transient in undeclared(comp, rows):
        status = 1 if a.check else status
        print("UNDECLARED: %s%s; declare it in the main contract or remove it"
              % (entry, " (transient, never lives in a companion)" if transient else ""))
    return status


if __name__ == "__main__":
    sys.exit(main())
