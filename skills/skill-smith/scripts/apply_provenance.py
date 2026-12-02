#!/usr/bin/env python3
"""Add the skill-smith provenance mark to a skill repository built with skill-smith.

The mark (reference/repo-layout.md section 5.5) goes only where skill-smith's own configuration
lists the repository in settings /attribution/repos. Its home is the target's CITATION.cff, which
carries a references entry for skill-smith; the command also writes an "Acknowledgements and
Citation" section (致谢与引用 in a README_CN card) and re-renders the README badge block through
render_docs.py, whose attribution rule adds the "Built with skill-smith" badge. The repository keeps
its own LICENSE.

It refuses a repository whose origin owner is not DaizeDong, because the mark names a DaizeDong
repository and must never link it to a repository on another account, and a repository the list
does not name. When the list cannot be read it removes the badge, prints "attribution unresolved"
and changes nothing else; the next run with a readable list restores it.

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
SECTION_EN = "## Acknowledgements and Citation"
SECTION_CN = "## 致谢与引用"


def section_en(name):
    return (SECTION_EN + "\n\n"
            "Built with [skill-smith](" + SMITH_URL + ") (MIT); " + name + " keeps its own "
            "[LICENSE](LICENSE). To cite " + name + ", use [CITATION.cff](CITATION.cff) "
            "(\"Cite this repository\" on GitHub).\n")


def section_cn(name):
    return (SECTION_CN + "\n\n"
            "本仓库用 [skill-smith](" + SMITH_URL + ")（MIT）构建，" + name + " 使用自己的 "
            "[LICENSE](LICENSE)。引用 " + name + " 请用 [CITATION.cff](CITATION.cff)"
            "（GitHub 上的 \"Cite this repository\"）。\n")


def smith_reference(indent="  "):
    lines = ["- type: software",
             "  title: skill-smith",
             "  authors:",
             "    - alias: " + OWNER,
             "  license: MIT",
             '  repository-code: "%s"' % SMITH_URL,
             '  url: "%s"' % SMITH_URL]
    return "".join(indent + line + "\n" for line in lines)


def citation_cff(name, owner, version, abstract):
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
             + smith_reference())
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


def insert_section(text, heading, body, anchors):
    m = re.search(r"^" + re.escape(heading) + r"[ \t\r]*$", text, re.M)
    if m:
        nxt = re.search(r"^## ", text[m.end():], re.M)
        if not nxt:
            return text[:m.start()] + body
        return text[:m.start()] + body + "\n" + text[m.end() + nxt.start():]
    for anchor in anchors:
        m = re.search(r"^" + re.escape(anchor) + r".*$", text, re.M)
        if m:
            return text[:m.start()] + body + "\n" + text[m.start():]
    return text.rstrip("\n") + "\n\n" + body


def add_reference(cff):
    nl = "\r\n" if "\r\n" in cff else "\n"
    lines = cff.splitlines(True)
    hit = next((i for i, line in enumerate(lines)
                if re.match(r"^\s*-?\s*title:\s*[\"']?skill-smith[\"']?\s*$", line)), None)
    if hit is not None:
        # Rewrite the whole list item that holds the skill-smith title, so an old version: goes.
        start = next((i for i in range(hit, -1, -1) if re.match(r"^[ \t]*-\s", lines[i])), hit)
        indent = re.match(r"^[ \t]*", lines[start]).group(0)
        end = start + 1
        while end < len(lines) and (not lines[end].strip()
                                    or len(lines[end]) - len(lines[end].lstrip()) > len(indent)):
            end += 1
        return "".join(lines[:start]) + smith_reference(indent).replace("\n", nl) + "".join(lines[end:])
    m = re.search(r"^references:[ \t]*\r?\n", cff, re.M)
    if not m:
        return cff.rstrip("\r\n") + nl + "references:" + nl + smith_reference().replace("\n", nl)
    nxt = re.match(r"([ \t]*)-\s", cff[m.end():])
    indent = nxt.group(1) if nxt else "  "
    return cff[:m.end()] + smith_reference(indent).replace("\n", nl) + cff[m.end():]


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
        print("skill-smith is the source of the mark; it carries only its own CITATION.cff.")
        return 0
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import render_docs
    decision, detail = render_docs.attribution(root)
    changed = []
    if decision == "unresolved":
        print("%s; removing the badge until the list is readable" % detail)
    elif decision != "yes":
        print("REFUSED: %s is not in settings /attribution/repos; add it with config_cli.py set settings "
              "/attribution/repos '[...]' first. Nothing was changed." % detail)
        return 2

    def badges(text):
        return render_docs.with_badges(text, render_docs.main_badges(root, decision=decision))

    if decision == "unresolved":
        for rel in ("README.md", "README_CN.md"):
            path = os.path.join(root, rel)
            if os.path.isfile(path):
                with open(path, encoding="utf-8", newline="") as f:
                    old = f.read()
                if badges(old) != old:
                    changed.append(rel)
                    if not dry_run:
                        with open(path, "w", encoding="utf-8", newline="") as f:
                            f.write(badges(old))
        print("%s: %s" % ("would change" if dry_run else "changed", ", ".join(changed)) if changed else "nothing changed")
        return 0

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

    cff = os.path.join(root, "CITATION.cff")
    if os.path.isfile(cff):
        update("CITATION.cff", add_reference)
    else:
        changed.append("CITATION.cff")
        if not dry_run:
            with open(cff, "w", encoding="utf-8", newline="\n") as f:
                f.write(citation_cff(name, owner, version, abstract))
    update("README.md", lambda t: insert_section(
        badges(t), SECTION_EN, section_en(name), ("## License",)))
    update("README_CN.md", lambda t: insert_section(
        badges(t), SECTION_CN, section_cn(name), ("## 许可",)))
    verb = "would change" if dry_run else "changed"
    print("%s: %s" % (verb, ", ".join(changed)) if changed else "provenance complete; nothing changed")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Add or regenerate the skill-smith provenance mark.")
    ap.add_argument("repo")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    return apply(a.repo, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
