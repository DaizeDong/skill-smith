#!/usr/bin/env python3
"""Cut a release of a skill repository: version sites, CHANGELOG section, commit and tag.

The version's home is `.claude-plugin/plugin.json`. A release writes it, `pyproject.toml` and
`CITATION.cff` when present (their version, and CITATION's date-released), and a new
`## [X.Y.Z] - <date>` CHANGELOG section from the notes file, then commits exactly those files and
tags the commit `vX.Y.Z`. It never pushes. See reference/repo-layout.md section 4.

It also performs the release steps the artifact catalog assigns: `--done R3,R5` removes those
ROADMAP items (and ROADMAP.md with its .skill-profile.json entry and README link when none remain),
and it re-renders the Version and Config Schema badges in README.md and README_CN.md. It prints for
the release author the open ROADMAP items, the SECURITY.md reporting route to confirm, commits under
skills/ since the last tag, documents whose watched paths changed since the last tag without them,
commits since the last tag that edited one language's prose of a language pair but not the other,
and, when config.schema.json changed since the last tag, the schema version change, the new
transitions and the changed defaults for the notes. Printouts never block.

Usage:
  python bump_version.py <repo> patch|minor|major --notes NOTES.md [--done R1,R2]
                         [--baseline SHA] [--trailer "Co-Authored-By: ..."] [--dry-run]

--baseline SHA  first release of a repository with no v tag: the section opens with
                "Changes since `SHA`; earlier history is in git." and replaces a leftover
                `## [Unreleased]` ledger.

Stdlib only. Exit 0 on success, 1 on refusal, 2 on bad usage.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_conformance import _PLACEHOLDER  # noqa: E402  placeholder detection has one home
import artifact_catalog  # noqa: E402
import render_docs  # noqa: E402

SEMVER = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
PLUGIN = ".claude-plugin/plugin.json"
CHANGELOG = "CHANGELOG.md"
RE_RELEASED = re.compile(r"^##\s*\[(" + SEMVER + r")\]", re.M)
RE_UNRELEASED = re.compile(r"^##\s*\[?Unreleased\]?[^\n]*\n", re.M | re.I)


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except FileNotFoundError:
        return None


def git(root, *args, check=True):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise SystemExit("git %s failed: %s" % (" ".join(args), (p.stderr or p.stdout).strip()))
    return p.stdout.strip()


def next_version(cur, part):
    major, minor, patch = (int(x) for x in cur.split("."))
    return {"major": "%d.0.0" % (major + 1), "minor": "%d.%d.0" % (major, minor + 1),
            "patch": "%d.%d.%d" % (major, minor, patch + 1)}[part]


def substantive(notes):
    if any(_PLACEHOLDER.search(line) for line in notes.splitlines()):
        return False
    lines = [l for l in notes.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return any(len(re.sub(r"\W", "", l)) >= 12 for l in lines)


def plan(root, part, notes, baseline, date, decision=None):
    """Return (current, new, [(relpath, old, new)]) or raise ValueError. Writes nothing."""
    plugin_raw = read(os.path.join(root, PLUGIN))
    if plugin_raw is None:
        raise ValueError("%s is missing; it is the version's home" % PLUGIN)
    cur = json.loads(plugin_raw).get("version", "")
    if not re.fullmatch(SEMVER, cur):
        raise ValueError("%s version %r is not X.Y.Z" % (PLUGIN, cur))
    new = next_version(cur, part)
    edits = []

    def sub(rel, pattern, repl, required):
        raw = read(os.path.join(root, rel))
        if raw is None:
            if required:
                raise ValueError("%s is missing" % rel)
            return
        out, n = re.subn(pattern, repl, raw, count=1, flags=re.M)
        if n != 1:
            raise ValueError("%s: version %s not found; bring it to %s by hand first" % (rel, cur, cur))
        edits.append((rel, raw, out))

    sub(PLUGIN, r'("version"\s*:\s*")' + re.escape(cur) + '"', r"\g<1>" + new + '"', True)
    if read(os.path.join(root, "pyproject.toml")) is not None and re.search(
            r"^\[project\]", read(os.path.join(root, "pyproject.toml")), re.M):
        sub("pyproject.toml", r'^(version\s*=\s*")' + re.escape(cur) + '"', r"\g<1>" + new + '"', True)
    cff = read(os.path.join(root, "CITATION.cff"))
    if cff is not None:
        out, n = re.subn(r'^version:[ \t]*"?' + re.escape(cur) + r'"?[ \t]*$', 'version: "%s"' % new,
                         cff, count=1, flags=re.M)
        if n != 1:
            raise ValueError("CITATION.cff: version %s not found; bring it to %s by hand first" % (cur, cur))
        if re.search(r"^date-released:", out, re.M):
            out = re.sub(r"^date-released:.*$", 'date-released: "%s"' % date, out, count=1, flags=re.M)
        else:
            out = re.sub(r'^(version: "[^"]*")$', r'\g<1>\ndate-released: "%s"' % date, out, count=1, flags=re.M)
        edits.append(("CITATION.cff", cff, out))

    log = read(os.path.join(root, CHANGELOG)) or "# Changelog\n"
    top = RE_RELEASED.search(log)
    if top and tuple(map(int, top.group(1).split("."))) >= tuple(map(int, new.split("."))):
        raise ValueError("CHANGELOG already has %s, not below %s" % (top.group(1), new))
    unreleased = RE_UNRELEASED.search(log)
    if unreleased and not baseline:
        raise ValueError("CHANGELOG has an Unreleased section; write its content into the notes "
                         "and pass --baseline <sha>, or remove it")
    if not substantive(notes):
        raise ValueError("notes have no substance or contain placeholders")
    body = notes.strip()
    if baseline:
        body = "Changes since `%s`; earlier history is in git.\n\n%s" % (baseline, body)
    section = "## [%s] - %s\n\n%s\n\n" % (new, date, body)
    if unreleased:
        nxt = re.search(r"^##\s", log[unreleased.end():], re.M)
        end = unreleased.end() + nxt.start() if nxt else len(log)
        out = log[:unreleased.start()] + section + log[end:]
    elif top:
        out = log[:top.start()] + section + log[top.start():]
    else:
        out = log.rstrip("\n") + "\n\n" + section
    edits.append((CHANGELOG, log, out.replace("\r\n", "\n").replace("\n", "\r\n") if "\r\n" in log else out))
    edits += [(rel, old, text) for rel, old, text in render_docs.planned(root, "badges", version=new,
                                                                           decision=decision)]
    return cur, new, edits


def roadmap_edits(root, done):
    """Edits that remove the --done ROADMAP items; with none left, ROADMAP.md goes (new text None)
    together with its .skill-profile.json entry and README link. Raises ValueError on an unknown id."""
    raw = read(os.path.join(root, "ROADMAP.md"))
    if raw is None:
        raise ValueError("--done given but ROADMAP.md is missing")
    lines = raw.splitlines(keepends=True)
    ids = {m.group(1) for m in map(artifact_catalog.ROADMAP_ITEM.match, lines) if m}
    unknown = sorted(set(done) - ids)
    if unknown:
        raise ValueError("ROADMAP.md has no item %s" % ", ".join(unknown))
    kept = [l for l in lines if not ((m := artifact_catalog.ROADMAP_ITEM.match(l)) and m.group(1) in done)]
    if ids - set(done):
        return [("ROADMAP.md", raw, "".join(kept))]
    edits = [("ROADMAP.md", raw, None)]
    prof = read(os.path.join(root, artifact_catalog.PROFILE))
    if prof is not None:
        data = artifact_catalog.load_profile(root)
        data["selected"].pop("ROADMAP.md", None)
        edits.append((artifact_catalog.PROFILE, prof, artifact_catalog.dump_profile(data)))
    pending = {}
    for rel in ("README.md", "README_CN.md"):
        readme = read(os.path.join(root, rel))
        if readme is None:
            continue
        out = re.sub(r"^- \[ROADMAP(_CN)?\.md\]\(ROADMAP(_CN)?\.md\).*\r?\n", "", readme, flags=re.M)
        if out != readme:
            edits.append((rel, readme, out))
        pending[rel] = out
    for doc in left_roadmap_links(root, pending):
        print("Remove or reword the ROADMAP.md link in %s; ROADMAP.md is retired." % doc)
    return edits


def left_roadmap_links(root, pending=None):
    """'path:line' for every Markdown line outside ROADMAP.md that still links ROADMAP.md, reading
    `pending` texts (path -> text after this release's edits) in place of the files on disk."""
    pending = pending or {}
    paths = [p for p in ("README.md", "README_CN.md", "CONTRIBUTING.md")
             if os.path.isfile(os.path.join(root, p))]
    for d, _, files in os.walk(os.path.join(root, "docs")):
        paths += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
                  for f in files if f.endswith(".md")]
    found = []
    for p in paths:
        text = pending.get(p, read(os.path.join(root, *p.split("/"))) or "")
        found += ["%s:%d" % (p, n) for n, line in enumerate(text.splitlines(), 1)
                  if re.search(r"\]\((\.\./)*ROADMAP\.md[#)]", line)]
    return found


def release_printout(root, last_tag):
    """Reminders for the release author; never blocks (reference/repo-layout.md section 4)."""
    since = [last_tag + "..HEAD"] if last_tag else []
    commits = git(root, "log", "--oneline", *since, "--", "skills/", check=False)
    if commits:
        print("Commits under skills/ since %s (describe them in the notes):\n  %s"
              % (last_tag or "the start", commits.replace("\n", "\n  ")))
    if last_tag:
        changed = git(root, "diff", "--name-only", last_tag, "HEAD", check=False).splitlines()
        for doc in artifact_catalog.stale_docs(root, changed):
            print("Look at %s: its watched paths changed since %s without it." % (doc, last_tag))
    for line in artifact_catalog.one_language_commits(root, last_tag):
        print("Note: one language only in %s; bring the other language level." % line)
    schema_notes(root, last_tag)
    items = [l.strip() for l in (read(os.path.join(root, "ROADMAP.md")) or "").splitlines()
             if artifact_catalog.ROADMAP_ITEM.match(l)]
    if items:
        print("Open ROADMAP items (pass --done for any this release ships):\n  " + "\n  ".join(items))
    if os.path.isfile(os.path.join(root, "SECURITY.md")):
        print("Confirm the reporting route in SECURITY.md still works.")


def schema_notes(root, last_tag):
    """Print the config schema changes since the last tag for the CHANGELOG notes."""
    now = render_docs.load_json(os.path.join(root, "config.schema.json"))
    if now is None:
        return
    before_text = git(root, "show", "%s:config.schema.json" % last_tag, check=False) if last_tag else ""
    if before_text.strip() == json.dumps(now) or (before_text and json.loads(before_text) == now):
        return
    old = json.loads(before_text)["x-config"]["schema_version"] if before_text else 0
    new = now["x-config"]["schema_version"]
    print("Config schema changed since %s: version %d -> %d (state it in the notes)." % (last_tag or "the start", old, new))
    cli = now["x-config"].get("commands", {}).get("cli") or "skills/%s/scripts/config_cli.py" % now["x-config"]["skill"]
    path = os.path.join(root, os.path.dirname(os.path.dirname(cli)), "config", "migrations.json")
    for t in (render_docs.load_json(path) or {}).get("transitions", []):
        if t["to"] > old:
            print("  %d->%d %s: %s" % (t["from"], t["to"], t["kind"], t["summary"]))
            for dc in t.get("default_changes", []):
                print("    default %s: %s -> %s, existing companions %s" % (
                    dc["pointer"], json.dumps(dc["old"]), json.dumps(dc["new"]), dc["existing"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo")
    ap.add_argument("part", choices=("patch", "minor", "major"))
    ap.add_argument("--notes", required=True, help="file with the release notes, written from the diff")
    ap.add_argument("--done", default="", help="comma-separated ROADMAP ids this release ships")
    ap.add_argument("--baseline", help="commit the first release counts from (no earlier v tag)")
    ap.add_argument("--trailer", action="append", default=[], help="commit message trailer line")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    root = os.path.abspath(os.path.expanduser(a.repo))
    notes = read(a.notes)
    if notes is None:
        print("ERROR: notes file not found: %s" % a.notes)
        return 2
    tags = git(root, "tag", "--list", "v*")
    if a.baseline and tags:
        print("REFUSING: --baseline is only for a repository with no v tag; found %s" % tags.split()[0])
        return 1
    if not a.baseline and not tags:
        print("REFUSING: no v tag yet; cut a baseline release with --baseline <sha>")
        return 1
    if a.baseline:
        a.baseline = git(root, "rev-parse", "--short", a.baseline)
    last_tag = git(root, "describe", "--tags", "--abbrev=0", "--match", "v*", check=False) or None
    release_printout(root, last_tag)
    done = [d.strip() for d in a.done.split(",") if d.strip()]
    decision, note = render_docs.attribution(root)
    if decision == "unresolved":
        print("%s; the Built with skill-smith badge is left out of this release" % note)
    try:
        cur, new, edits = plan(root, a.part, notes, a.baseline, datetime.date.today().isoformat(), decision)
        if done:
            edits += roadmap_edits(root, done)
        merged = {}
        for rel, old, text in edits:
            if rel in merged and text is not None:
                text = render_docs.with_badges(text, render_docs.main_badges(root, new, decision))
            merged[rel] = (merged[rel][0] if rel in merged else old, text)
        edits = [(rel, old, text) for rel, (old, text) in merged.items()]
    except ValueError as exc:
        print("REFUSING: %s" % exc)
        return 1
    paths = [rel for rel, _old, _new in edits]
    dirty = git(root, "status", "--porcelain", "--", *paths)
    if dirty:
        print("REFUSING: version sites have uncommitted changes; the release commit holds only the "
              "release:\n%s" % dirty)
        return 1
    if git(root, "tag", "--list", "v" + new):
        print("REFUSING: tag v%s already exists" % new)
        return 1

    print("%s: %s -> %s%s" % (root, cur, new, " (dry run)" if a.dry_run else ""))
    for rel in paths:
        print("  %s %s" % ("would change" if a.dry_run else "change", rel))
    if a.dry_run:
        return 0
    for rel, _old, text in edits:
        if text is None:
            os.remove(os.path.join(root, rel))
            continue
        with open(os.path.join(root, rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)
    message = "Release v%s" % new
    if a.trailer:
        message += "\n\n" + "\n".join(a.trailer)
    git(root, "add", "-A", "--", *paths)
    p = subprocess.run(["git", "commit", "-m", message, "--", *paths], cwd=root)
    if p.returncode:
        print("ERROR: release commit failed (exit %d); the version sites are written but not committed"
              % p.returncode)
        return 1
    git(root, "tag", "-a", "v" + new, "-m", "v" + new)
    print("committed and tagged v%s; push with: git push --follow-tags" % new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
