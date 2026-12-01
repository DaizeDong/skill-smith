#!/usr/bin/env python3
"""Add the skill-smith provenance mark to a skill repository built with skill-smith.

The mark has four parts (reference/repo-layout.md, Provenance):
  1. a "Built with skill-smith" README badge linking the skill-smith repository;
  2. an "Acknowledgements and Citation" README section (and 致谢与引用 in README_CN.md);
  3. CITATION.cff for the repository with a references entry for skill-smith;
  4. the repository keeps its own LICENSE; the section notes the scaffold and checks are MIT.

The command adds whichever parts are missing and changes nothing else. It refuses a repository
whose origin owner is not DaizeDong, because the mark names a DaizeDong repository and must never
link it to a repository on another account.

Usage:
  python apply_provenance.py <repo> [--dry-run]

Stdlib only.
"""
import argparse
import json
import os
import re
import subprocess
import sys

OWNER = "DaizeDong"
SMITH_URL = "https://github.com/DaizeDong/skill-smith"
BADGE = ("[![Built with skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet"
         "?style=flat)](" + SMITH_URL + ")")
SECTION_EN = "## Acknowledgements and Citation"
SECTION_CN = "## 致谢与引用"
SMITH_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


def smith_version():
    with open(os.path.join(SMITH_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["version"]


def section_en(name, version):
    return (SECTION_EN + "\n\n"
            "Built with [skill-smith](" + SMITH_URL + ") v" + version + ". The scaffold and "
            "conformance checks come from skill-smith (MIT); " + name + " keeps its own "
            "[LICENSE](LICENSE). To cite " + name + ", use [CITATION.cff](CITATION.cff) "
            "(\"Cite this repository\" on GitHub).\n")


def section_cn(name, version):
    return (SECTION_CN + "\n\n"
            "本仓库用 [skill-smith](" + SMITH_URL + ") v" + version + " 构建。脚手架和规范检查来自 "
            "skill-smith（MIT）；" + name + " 使用自己的 [LICENSE](LICENSE)。引用 " + name +
            " 请用 [CITATION.cff](CITATION.cff)（GitHub 上的 \"Cite this repository\"）。\n")


def smith_reference(version, indent="  "):
    lines = ["- type: software",
             "  title: skill-smith",
             "  authors:",
             "    - alias: " + OWNER,
             '  version: "%s"' % version,
             "  license: MIT",
             '  repository-code: "%s"' % SMITH_URL,
             '  url: "%s"' % SMITH_URL]
    return "".join(indent + line + "\n" for line in lines)


def citation_cff(name, owner, version, abstract, smith_ver):
    url = "https://github.com/%s/%s" % (owner, name)
    text = ("cff-version: 1.2.0\n"
            'message: "If you use %s, please cite it as below."\n' % name
            + "title: %s\n" % name
            + "type: software\n"
            + "authors:\n"
            + "  - alias: %s\n" % owner)
    if abstract:
        text += "abstract: %s\n" % json.dumps(abstract, ensure_ascii=False)
    if version:
        text += 'version: "%s"\n' % version
    text += ("license: MIT\n"
             'repository-code: "%s"\n' % url
             + 'url: "%s"\n' % url
             + "references:\n"
             + smith_reference(smith_ver))
    return text


def origin_owner(root):
    """Owner from the origin URL (https, ssh or an ssh host alias), or None."""
    p = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True)
    if p.returncode:
        return None
    m = re.search(r"[:/]([A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)/[^/:]+?(?:\.git)?/?\s*$", p.stdout.strip())
    return m.group(1) if m else None


def repo_metadata(root):
    name, version, abstract = os.path.basename(os.path.abspath(root)), None, None
    pj = os.path.join(root, ".claude-plugin", "plugin.json")
    if os.path.isfile(pj):
        with open(pj, encoding="utf-8") as f:
            data = json.load(f)
        name = data.get("name") or name
        version = data.get("version")
        abstract = data.get("description")
    return name, version, abstract


def insert_badge(text):
    if "Built with skill-smith" in text:
        return text
    lines = text.split("\n")
    head = lines[:40]
    badge_rows = [i for i, line in enumerate(head) if line.startswith("[![")]
    if badge_rows:
        at = badge_rows[-1] + 1
    else:
        switch = [i for i, line in enumerate(head) if line.startswith("[English](README.md)")]
        if switch:
            at = switch[0]
        else:
            title = next((i for i, line in enumerate(head) if line.startswith("# ")), -1)
            at = title + 1
            lines.insert(at, "")
            at += 1
    lines.insert(at, BADGE)
    return "\n".join(lines)


def insert_section(text, heading, body, anchors):
    if heading in text:
        return text
    for anchor in anchors:
        m = re.search(r"^" + re.escape(anchor) + r".*$", text, re.M)
        if m:
            return text[:m.start()] + body + "\n" + text[m.start():]
    return text.rstrip("\n") + "\n\n" + body


def add_reference(cff, smith_ver):
    if re.search(r"^\s*-?\s*title:\s*[\"']?skill-smith[\"']?\s*$", cff, re.M):
        return cff
    nl = "\r\n" if "\r\n" in cff else "\n"
    m = re.search(r"^references:[ \t]*\r?\n", cff, re.M)
    if not m:
        return cff.rstrip("\r\n") + nl + "references:" + nl + smith_reference(smith_ver).replace("\n", nl)
    nxt = re.match(r"([ \t]*)-\s", cff[m.end():])
    indent = nxt.group(1) if nxt else "  "
    return cff[:m.end()] + smith_reference(smith_ver, indent).replace("\n", nl) + cff[m.end():]


def apply(root, dry_run=False):
    root = os.path.abspath(root)
    owner = origin_owner(root)
    if owner is None:
        print("REFUSED: %s has no GitHub origin, so its owner is unknown. The mark links a %s "
              "repository and goes only into repositories owned by %s." % (root, OWNER, OWNER))
        return 2
    if owner.lower() != OWNER.lower():
        print("REFUSED: origin owner is %s, not %s. The skill-smith mark goes only into "
              "repositories owned by %s; nothing was changed." % (owner, OWNER, OWNER))
        return 2
    name, version, abstract = repo_metadata(root)
    if name == "skill-smith":
        print("skill-smith is the source of the mark; it carries CITATION.cff and How to Cite instead.")
        return 0
    smith_ver = smith_version()
    changed = []

    def update(rel, fn):
        path = os.path.join(root, rel)
        if not os.path.isfile(path):
            return
        with open(path, encoding="utf-8", newline="") as f:
            old = f.read()
        new = fn(old)
        if new != old:
            changed.append(rel)
            if not dry_run:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)

    update("README.md", lambda t: insert_section(
        insert_badge(t), SECTION_EN, section_en(name, smith_ver),
        ("## Languages", "## Roadmap", "## License")))
    update("README_CN.md", lambda t: insert_section(
        insert_badge(t), SECTION_CN, section_cn(name, smith_ver),
        ("## 语言", "## Roadmap", "## 许可")))
    cff = os.path.join(root, "CITATION.cff")
    if os.path.isfile(cff):
        update("CITATION.cff", lambda t: add_reference(t, smith_ver))
    else:
        changed.append("CITATION.cff")
        if not dry_run:
            with open(cff, "w", encoding="utf-8", newline="\n") as f:
                f.write(citation_cff(name, owner, version, abstract, smith_ver))
    verb = "would change" if dry_run else "changed"
    print("%s: %s" % (verb, ", ".join(changed)) if changed else "provenance complete; nothing changed")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Add the missing parts of the skill-smith provenance mark.")
    ap.add_argument("repo")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    return apply(a.repo, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
