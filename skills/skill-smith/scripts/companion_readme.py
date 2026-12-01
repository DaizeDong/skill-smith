#!/usr/bin/env python3
"""Write a companion repository's README.md from its main repository's DATA declarations.

The layout table comes from the main repository's storage.contract.json (path_pattern, purpose,
producer), or from the `data` list of its .dataclass.json when no contract exists. The command also
lists top-level companion entries the main repository does not declare, flags transient ones, and
writes the baseline .gitignore when the companion has none. It never deletes anything.
See reference/companion-repo.md.

Usage:
  python companion_readme.py <main-repo> <companion-repo> [--check]

--check writes nothing and exits 1 when the README differs or an undeclared entry exists.
Stdlib only.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "companion")
BASELINE = {".git", "README.md", ".gitignore", ".gitattributes", ".companion"}
TRANSIENT = ("__pycache__", ".pytest_cache", ".scratch", ".staging", ".runtime-tmp", "scratch",
             "tmp", "temp", "*.tmp", "*.log", "*.stackdump", "*.lock", "*.stamp")


def asset(name):
    with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
        return f.read()


def origin(root):
    p = subprocess.run(["git", "remote", "get-url", "origin"], cwd=root, capture_output=True, text=True)
    m = re.search(r"[:/]([A-Za-z0-9-]+)/([^/:]+?)(?:\.git)?/?\s*$", p.stdout.strip()) if p.returncode == 0 else None
    return (m.group(1), m.group(2)) if m else (None, None)


def load_json(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cell(text):
    return " ".join(str(text or "").split()).replace("|", "\\|")


def declarations(main):
    """Return (source file name, [(pattern, purpose, producer)])."""
    contract = load_json(os.path.join(main, "storage.contract.json"))
    if contract and contract.get("artifacts"):
        rows = [(a["path_pattern"], a.get("purpose", ""), a.get("producer", ""))
                for a in contract["artifacts"]]
        return "storage.contract.json", rows
    dataclass = load_json(os.path.join(main, ".dataclass.json"))
    if dataclass and dataclass.get("data"):
        return ".dataclass.json", [(p, "DATA declared by the main repository", "main repository runtime")
                                   for p in dataclass["data"]]
    raise SystemExit("REFUSED: %s declares no DATA (no storage.contract.json artifacts and no "
                     ".dataclass.json data list); declare it there first." % main)


def top_level(pattern):
    first = pattern.replace("\\", "/").lstrip("/").split("/", 1)[0]
    return first or None


def undeclared(companion, rows):
    tops = [t for t in (top_level(r[0]) for r in rows) if t]
    found = []
    for entry in sorted(os.listdir(companion)):
        if entry in BASELINE or any(fnmatch.fnmatch(entry, t) for t in tops):
            continue
        transient = any(fnmatch.fnmatch(entry, t) for t in TRANSIENT)
        found.append((entry, transient))
    return found


def render(main, companion, rows, source):
    main_name = os.path.basename(os.path.abspath(main))
    m_owner, m_repo = origin(main)
    c_owner, c_repo = origin(companion)
    main_name = m_repo or main_name
    comp_name = c_repo or os.path.basename(os.path.abspath(companion))
    same = m_owner and c_owner and m_owner.lower() == c_owner.lower()
    main_ref = ("[%s](https://github.com/%s/%s)" % (main_name, m_owner, main_name)) if same else main_name
    config = load_json(os.path.join(main, "config.contract.json")) or {}
    env = (config.get("settings") or {}).get("environment") or main_name.upper().replace("-", "_") + "_CONFIG"
    sync = ("Writers commit DATA here and push to the private remote after each change. Restore by "
            "cloning this repository and setting `%s` to the clone." % env)
    table = "\n".join("| `%s` | %s | %s |" % (cell(p), cell(w), cell(b)) for p, w, b in rows)
    return (asset("README.md.tmpl")
            .replace("__COMPANION__", comp_name)
            .replace("__PURPOSE__", "Private companion data for %s." % main_ref)
            .replace("__SOURCE__", "`%s`" % source)
            .replace("__MAIN__", main_name)
            .replace("__ROWS__", table)
            .replace("__SYNC__", sync))


def main():
    ap = argparse.ArgumentParser(description="Write a companion README from its main repository's contract.")
    ap.add_argument("main")
    ap.add_argument("companion")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    main_root, comp = os.path.abspath(a.main), os.path.abspath(a.companion)
    source, rows = declarations(main_root)
    text = render(main_root, comp, rows, source)
    readme = os.path.join(comp, "README.md")
    current = open(readme, encoding="utf-8").read() if os.path.isfile(readme) else None
    status = 0
    if a.check:
        if current != text:
            print("README.md differs from the generated layout")
            status = 1
    elif current != text:
        with open(readme, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("wrote: %s (%d lines)" % (readme, text.count("\n")))
    gitignore = os.path.join(comp, ".gitignore")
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
