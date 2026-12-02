"""The artifact catalog and a repo's selection record (reference/repo-layout.md sections 2 and 3).

`assets/catalog.json` is the home of each artifact's kind, scaffold question, pending condition and
default watched paths. A repo's optional reader-facing documents are recorded in `profile.json` at
its root: `selected` (present, with `why` and repo-specific `watch`), `pending` (absent, with
`until`) and `declined` (with `reopen`).

Run as a script, it is the acceptance doc pass: it prints the required and selected documents whose
watched paths the staged diff touches while the document itself is not staged. It never blocks.

Usage: python artifact_catalog.py <repo>

Stdlib only.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

CATALOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "catalog.json")
PROFILE = "profile.json"
STATES = ("selected", "pending", "declined")


def load_catalog():
    with open(CATALOG, encoding="utf-8") as f:
        return json.load(f)["artifacts"]


def paths_of(entry):
    """The paths an entry covers: its `paths` list, or its single `path`."""
    return list(entry.get("paths") or [entry["path"]])


def label(entry):
    return ", ".join(paths_of(entry))


def entry_for(path, catalog=None):
    """The catalog entry whose path matches a repo-relative path, or None (a custom document)."""
    for entry in catalog or load_catalog():
        for pattern in paths_of(entry):
            if path == pattern or fnmatch.fnmatch(path, pattern) or (
                    pattern.endswith("/") and path.startswith(pattern)):
                return entry
    return None


def load_profile(root):
    """The selection record, or an empty one when the repo has none. Raises ValueError if malformed."""
    path = os.path.join(root, PROFILE)
    if not os.path.isfile(path):
        return {state: {} for state in STATES}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not all(isinstance(data.get(s, {}), dict) for s in STATES):
        raise ValueError("%s must map selected, pending and declined to objects" % PROFILE)
    return {state: data.get(state, {}) for state in STATES}


def dump_profile(profile):
    return json.dumps({s: profile.get(s, {}) for s in STATES}, indent=2, ensure_ascii=False) + "\n"


def watched_docs(root, catalog=None):
    """[(document, [watch patterns])] for every required document and every selected one."""
    catalog = catalog or load_catalog()
    out = [(e["path"], e["watch"]) for e in catalog if e["kind"] == "required" and "watch" in e]
    for doc, meta in load_profile(root)["selected"].items():
        entry = entry_for(doc, catalog) or {}
        out.append((doc, entry.get("watch", []) + list(meta.get("watch", []))))
    return out


def touches(changed, patterns):
    return any(fnmatch.fnmatch(f, p) or (p.endswith("/") and f.startswith(p)) or f == p
               for f in changed for p in patterns)


def stale_docs(root, changed):
    """Documents whose watched paths `changed` touches while the document itself is unchanged."""
    return [doc for doc, patterns in watched_docs(root)
            if patterns and touches(changed, patterns)
            and not any(f == doc or f.startswith(doc) for f in changed)]


ROADMAP_ITEM = re.compile(r"^- \*\*(R\d+)\*\*")


def main(argv):
    if len(argv) != 1:
        print(__doc__.split("Usage: ")[1].splitlines()[0])
        return 2
    root = os.path.abspath(os.path.expanduser(argv[0]))
    p = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=root, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("git diff --cached failed: %s" % (p.stderr or p.stdout).strip())
    changed = p.stdout.splitlines()
    if not changed:
        print("Nothing staged: stage the change, then run the doc pass.")
        return 0
    stale = stale_docs(root, changed)
    for doc in stale:
        print("Look at %s: the staged change touches its watched paths without it." % doc)
    if not stale:
        print("Doc pass: no watched document is touched without being staged.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
