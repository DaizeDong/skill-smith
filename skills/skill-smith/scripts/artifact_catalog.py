"""The artifact catalog and a repo's selection record (reference/repo-layout.md sections 2 and 3).

`assets/catalog/catalog.json` is the home of each artifact's kind, scaffold question, pending
condition and default watched paths, and of the README badge rules. A repo's optional reader-facing
documents are recorded in `.skill-profile.json` at its root (shape:
`assets/catalog/skill-profile.schema.json`): `selected` (present, with `why` and repo-specific
`watch`), `pending` (absent, with `until`) and `declined` (with `reopen`), plus `configuration`
when the repo has no config schema and `badges` for extra README badges.

Run as a script, it is the acceptance doc pass: it prints the required, derived and selected
documents whose watched paths the staged diff touches while the document itself is not staged. It
never blocks.

Usage: python artifact_catalog.py <repo>

Stdlib only.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "catalog")
CATALOG = os.path.join(ASSETS, "catalog.json")
PROFILE = ".skill-profile.json"
LEGACY_PROFILE = "profile.json"
STATES = ("selected", "pending", "declined")


def _catalog():
    with open(CATALOG, encoding="utf-8") as f:
        return json.load(f)


def load_catalog():
    return _catalog()["artifacts"]


def load_badges():
    """{"main": [rule], "companion": [rule]}: the ordered README badge rules."""
    return _catalog()["badges"]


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


def legacy_profile(root):
    """True when the root holds a selection record under the old name `profile.json`: its top-level
    keys are a subset of selected, pending and declined, each an object. Skill data that happens to
    be named profile.json never matches."""
    path = os.path.join(root, LEGACY_PROFILE)
    if not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return False
    return (isinstance(data, dict) and bool(data) and set(data) <= set(STATES)
            and all(isinstance(v, dict) for v in data.values()))


def rename_legacy_profile(root):
    """Rename a legacy `profile.json` record to `.skill-profile.json` with git mv. Returns a message,
    or None when there is nothing to rename. A collision is reported and neither file is touched."""
    if not legacy_profile(root):
        return None
    if os.path.exists(os.path.join(root, PROFILE)):
        return "both %s and %s exist; merge them by hand, nothing was renamed" % (LEGACY_PROFILE, PROFILE)
    with open(os.path.join(root, LEGACY_PROFILE), encoding="utf-8") as f:
        data = json.load(f)
    p = subprocess.run(["git", "mv", LEGACY_PROFILE, PROFILE], cwd=root, capture_output=True, text=True)
    if p.returncode:
        os.replace(os.path.join(root, LEGACY_PROFILE), os.path.join(root, PROFILE))
    with open(os.path.join(root, PROFILE), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_profile(data))
    if p.returncode == 0:
        subprocess.run(["git", "add", "--", PROFILE], cwd=root, capture_output=True)
    return "renamed %s to %s" % (LEGACY_PROFILE, PROFILE)


def load_profile(root):
    """The selection record with every key it holds, or an empty one when the repo has none.
    Raises ValueError if malformed."""
    path = os.path.join(root, PROFILE)
    if not os.path.isfile(path):
        if legacy_profile(root):
            path = os.path.join(root, LEGACY_PROFILE)
        else:
            return {"schema_version": 1, **{state: {} for state in STATES}}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not all(isinstance(data.get(s, {}), dict) for s in STATES):
        raise ValueError("%s must map selected, pending and declined to objects" % PROFILE)
    out = {"schema_version": 1}
    out.update(data)
    for state in STATES:
        out.setdefault(state, {})
    return out


def dump_profile(profile):
    """Serialize every key: schema_version and the three states first, then the rest in order."""
    out = {"schema_version": profile.get("schema_version", 1)}
    out.update({s: profile.get(s, {}) for s in STATES})
    out.update({k: v for k, v in profile.items() if k not in out})
    return json.dumps(out, indent=2, ensure_ascii=False) + "\n"


def watched_docs(root, catalog=None):
    """[(document, [watch patterns])] for every required and derived document and every selected one."""
    catalog = catalog or load_catalog()
    out = [(e["path"], e["watch"]) for e in catalog
           if e["kind"] in ("required", "derived") and "watch" in e and "path" in e
           and (e["kind"] == "required" or os.path.exists(os.path.join(root, e["path"])))]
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
