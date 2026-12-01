#!/usr/bin/env python3
"""Skill Repo Spec v1 linter. Checks a skill repo dir for conformance.

Usage:  python check_conformance.py <repo_dir>
Exits 0 if no check FAILS, 1 otherwise. Requires PyYAML. (Skill Repo Spec v1.)

STATUSES, AND THE LINE BETWEEN THEM
    PASS   the property holds.
    WARN   the property does not hold, and no edit available today makes it hold cleanly, OR the
           finding is real but the detector's measured precision does not justify blocking on it.
           Printed, counted, never blocks.
    FAIL   the property does not hold and an edit fixes it.
    NOT_APPLICABLE   a named maintenance-only rule does not apply to the skill profile;
                     retained explicitly and excluded from the passing-check count.

    A gate that reassures is worse than no gate, so nothing here is allowed to be silent. But a gate
    that goes red for something no edit can fix trains the operator to skip the report, which is how
    this very linter died the first time. WARN is the seam between those two failure modes, and
    every check below states which side it sits on and why.
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_check import frontmatter_end, parse_frontmatter  # noqa: E402

PASS, FAIL, WARN, NOT_APPLICABLE = "PASS", "FAIL", "WARN", "NOT_APPLICABLE"
results = []


def check(name, ok, detail=""):
    """ok is True, False, WARN, or an explicit NOT_APPLICABLE documentation row."""
    results.append((name, ok, detail))


def read(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return None


# =====================================================================================
# SKILL.md always-loaded size (Spec v1 s11)
# =====================================================================================
# WHY A NUMBER AND NOT A WORD
#     reference/triggering.md said "keep SKILL.md thin". Thin is unmeasurable, so nothing measured
#     it, and the fleet drifted to a 41,959-char always-loaded file that is paid for on every single
#     invocation of that skill. A rule with no number is a preference.
#
# THE THRESHOLDS, AND THE HONEST PART
#     WARN above 12,000 chars, FAIL above 16,000. These were NOT picked so the fleet passes today.
#     Measured 2026-07-31 across the 15 plugin repos, 5 of 30 SKILL.md files are over the FAIL line
#     and 4 more sit in the WARN band. Pretending otherwise is the exact dishonesty this gate exists
#     to catch, so the debt is carried in the open, below.
#
# THE RATCHET
#     Each grandfathered entry records the size MEASURED on the date named. The file may shrink
#     freely; it may not grow by a single character. So the allowlist can only ever get shorter, an
#     entry that drops back under the FAIL line is reported as retirable, and a repo cannot quietly
#     keep expanding an already-oversized always-loaded file. Growth on a grandfathered file is a
#     FAIL, not a WARN: the whole point of a ratchet is that it does not turn.
#
# WHY THE ALLOWLIST ALSO CARRIES A DATED TARGET
#     The allowlist as first shipped held exactly the five files over the FAIL line, which meant the
#     gate's first run over the fleet produced zero FAIL rows: 5 of 30 always-loaded files (17% of
#     the files, 40% of the always-loaded characters) were simply exempt, and a run with no FAIL rows
#     reads as "the fleet is within budget". It is not. It is 59,007 characters over, paid on every
#     invocation.
#     The threshold is not the thing to move. The honesty is. So each entry now names a SHRINK TARGET
#     and a DATE by which it must be met; the entries WARN on every single run with the arithmetic
#     spelled out rather than passing quietly; the per-repo summary line carries "N grandfathered,
#     M chars over target" so no run can present itself as clean; and once the target date passes
#     with the file still over target, the entry FAILS. A grandfather clause with no expiry is not a
#     plan to fix anything, it is a permanent exemption with a reassuring name.
SKILL_MD_WARN = 12000
SKILL_MD_FAIL = 16000

# key: "<repo-dir-name>/<path relative to the repo root, forward slashes>"
# value: (ceiling chars, date measured, target chars, target date)
#   ceiling  the size measured on that date. The file may never exceed it: that is the ratchet.
#   target   what it must come down to, and by when. Targets are all SKILL_MD_FAIL, because the
#            allowlist exists to buy time to reach the line everyone else already meets, not to
#            install a second, softer line. The dates are staged by how far each file has to travel.
SKILL_MD_GRANDFATHERED = {
    "buy-me-a-car/skills/orchestrator/SKILL.md":                  (41959, "2026-07-31", 16000, "2026-10-31"),
    "shopping-aggregator/skills/shopping-aggregator/SKILL.md":    (29955, "2026-07-31", 16000, "2026-10-31"),
    "small-cap-deepdive/SKILL.md":                                (25288, "2026-07-31", 16000, "2026-09-30"),
    "market-intel/skills/market-intel/SKILL.md":                  (24653, "2026-07-31", 16000, "2026-09-30"),
    "buy-me-a-car/skills/close-day-checklist/SKILL.md":           (17078, "2026-07-31", 16000, "2026-08-31"),
}

# Filled in by check_skill_md_size() so the summary line can state the debt instead of a bare pass.
GRANDFATHER_DEBT = {"entries": 0, "over_target": 0, "overdue": 0, "rows": []}


def skill_md_paths(root):
    """Every SKILL.md this repo ships: skills/<name>/SKILL.md, plus the root-skill layout."""
    out = sorted(glob.glob(os.path.join(root, "skills", "*", "SKILL.md")))
    r = os.path.join(root, "SKILL.md")
    if os.path.isfile(r):
        out.append(r)
    return out


def check_skill_md_content(root):
    """Validate readable loader metadata and an instruction body before measuring a skill."""
    contents = {}
    for path in skill_md_paths(root):
        label = "SKILL.md content: %s" % os.path.relpath(path, root).replace(os.sep, "/")
        text = read(path)
        if text is None:
            check(label, False, "unreadable SKILL.md; no content was measured")
            continue
        name, description = parse_frontmatter(text)
        if (not name or not description or len(name) > 64
                or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is None):
            check(label, False, "requires valid name and description loader metadata")
            continue
        lines = text.lstrip("\ufeff").splitlines()
        end = frontmatter_end(lines)
        body = re.sub(r"<!--.*?-->", "", "\n".join(lines[end + 1:]), flags=re.S)
        if not re.search(r"\w", body):
            check(label, False, "requires a nonempty instruction body after frontmatter")
            continue
        check(label, True)
        contents[path] = text
    return contents


def grandfather_key(root, path):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    return "%s/%s" % (os.path.basename(os.path.abspath(root)), rel)


def _days_until(datestr):
    """Whole days from today to datestr (negative once the date has passed). None if unparseable."""
    try:
        d = datetime.datetime.strptime(datestr, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None
    return (d - datetime.date.today()).days


def check_skill_md_size(root, contents=None):
    if contents is None:
        contents = check_skill_md_content(root)
    for p, text in contents.items():
        n = len(text)
        key = grandfather_key(root, p)
        label = "SKILL.md size (%d chars): %s" % (n, os.path.relpath(p, root).replace(os.sep, "/"))
        gf = SKILL_MD_GRANDFATHERED.get(key)
        if gf:
            ceiling, when, target, by = gf
            over_target = max(0, n - target)
            left = _days_until(by)
            overdue = left is not None and left < 0 and over_target > 0
            # Record the debt whatever the verdict below turns out to be. The summary line has to be
            # able to say how much is being carried even in the run where every row happens to be a
            # WARN, because that is exactly the run a reader would otherwise call clean.
            GRANDFATHER_DEBT["entries"] += 1
            GRANDFATHER_DEBT["over_target"] += over_target
            GRANDFATHER_DEBT["overdue"] += 1 if overdue else 0
            GRANDFATHER_DEBT["rows"].append(
                "%s: %d chars, target %d by %s (%s), over target by %d"
                % (os.path.relpath(p, root).replace(os.sep, "/"), n, target, by,
                   "OVERDUE" if overdue else ("%d days left" % left if left is not None
                                              else "unparseable date"),
                   over_target))
            if n > ceiling:
                check(label, False,
                      "%d chars, above its %s grandfathered ceiling of %d. Grandfathered files may "
                      "shrink, never grow." % (n, when, ceiling))
            elif overdue:
                # The date was the whole point. An allowlist entry that sails past its own deadline
                # and keeps warning is the permanent exemption this design exists to prevent.
                check(label, False,
                      "%d chars, still %d over its %d target, which was due %s. The grandfather "
                      "clause has EXPIRED: cut the file or argue for a new dated target in the "
                      "allowlist." % (n, over_target, target, by))
            elif n > SKILL_MD_FAIL:
                check(label, WARN,
                      "GRANDFATHERED DEBT: %d chars, %d over the %d target due %s (%s). Ceiling %d "
                      "set %s. Paid on every single invocation of this skill."
                      % (n, over_target, target, by,
                         "%d days left" % left if left is not None else "unparseable date",
                         ceiling, when))
            else:
                check(label, True,
                      "%d chars, now under the %d line. Retire its allowlist entry."
                      % (n, SKILL_MD_FAIL))
        elif n > SKILL_MD_FAIL:
            check(label, False, "%d chars, over the %d limit. Move on-demand material into "
                                "reference/<shard>.md." % (n, SKILL_MD_FAIL))
        elif n > SKILL_MD_WARN:
            check(label, WARN, "%d chars, over the %d warn line (limit %d)."
                  % (n, SKILL_MD_WARN, SKILL_MD_FAIL))
        else:
            check(label, True, "%d chars" % n)


# =====================================================================================
# Shard pointers resolve (Spec v1 s11)
# =====================================================================================
# WHAT BREAKS WITHOUT IT
#     Progressive disclosure is the whole SKILL.md design: the always-loaded file names shards and
#     the agent loads them on demand. A shard pointer that does not resolve is therefore not a typo,
#     it is an instruction the agent cannot carry out, and it is invisible until a run needs it.
#
# THE ROOT MODEL (the thing a naive checker gets wrong)
#     A pointer written inside skills/<name>/SKILL.md is by convention relative to the SKILL
#     DIRECTORY, which is how `reference/foo.md` works everywhere. Repo-root-relative pointers also
#     occur, so resolution tries the skill directory first and then the repo root. In the root-skill
#     layout (SKILL.md at the repo root) the two are the same directory and nothing changes.
#
# FAIL VERSUS WARN, DECIDED BY CORROBORATION, NOT BY TASTE
#     Plenty of legitimate paths do not resolve in this repo: an output file a run creates, a path
#     inside the user's private companion repo, a shard named in a sibling skill's repo. A checker
#     that fails those cries wolf. So an unresolved pointer only FAILS when something corroborates
#     that it meant a file HERE:
#       (a) its parent directory exists under the SKILL's own root (you named a directory we ship
#           and a file in it that is missing), or
#       (b) its basename exists exactly once elsewhere in this repo (it moved, the pointer did not).
#     Everything else is WARN.
#     Measured on the fleet 2026-07-31: 225 pointers resolved, 3 FAIL, 3 WARN, and each of the 3
#     FAILs was hand-verified as a genuinely dangling shard while each of the 3 WARNs was verified
#     correct by design. Corroboration by REPO root instead of skill root was tried first and
#     produced 3 false FAILs, because a companion-config repo mirrors the main repo's directory
#     names.
POINTER_EXTS = (".md", ".py", ".ps1", ".sh", ".yml", ".yaml", ".tmpl", ".json", ".txt",
                ".vbs", ".js", ".ts")
# Files every repo carries, so "it exists exactly once elsewhere" says nothing about a pointer.
POINTER_GENERIC = {"skill.md", "readme.md", "readme_cn.md", "changelog.md", "roadmap.md", "license"}
_MD_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
_MD_CODE = re.compile(r"`([^`\n]+)`")
# A placeholder is not a path: <name>, {slug}, $VAR, *.md, 50%.
_PLACEHOLDER = re.compile(r"[*<>{}$%?|\"']")


def pointer_candidates(text):
    """Markdown link targets and inline code spans, in source order."""
    out = [m.group(1) for m in _MD_LINK.finditer(text)]
    out += [m.group(1) for m in _MD_CODE.finditer(text)]
    return out


def as_relpath(tok):
    """The token as a repo-relative file path, or None if it is not one.

    Deliberately narrow. A code span holding a whole command ("python scripts/x.py --flag") is
    rejected on the space: splitting commands into tokens was measured on the fleet and added two
    false positives and no true ones, because a companion repo's scripts/ has the same names.
    """
    t = (tok or "").strip()
    if not t or " " in t:
        return None
    if "://" in t or t.startswith(("#", "mailto:", "http", "www.")):
        return None
    if t.startswith(("/", "~", "\\")) or re.match(r"^[A-Za-z]:[\\/]", t):
        return None
    if _PLACEHOLDER.search(t):
        return None
    t = t.split("#", 1)[0].rstrip(":,.;")
    if "/" not in t or not t.lower().endswith(POINTER_EXTS):
        return None
    return t


def basename_index(root):
    idx = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d not in (".git", "__pycache__", "node_modules", ".pytest_cache")]
        for fn in filenames:
            idx.setdefault(fn.lower(), []).append(os.path.join(dirpath, fn))
    return idx


def check_shard_pointers(root, contents=None):
    if contents is None:
        contents = check_skill_md_content(root)
    if not contents:
        return
    idx = basename_index(root)
    for p, text in contents.items():
        base = os.path.dirname(p)
        rel_skill = os.path.relpath(p, root).replace(os.sep, "/")
        seen, dangling, unresolved = set(), [], []
        n_ok = 0
        for tok in pointer_candidates(text):
            rp = as_relpath(tok)
            if not rp or rp in seen:
                continue
            seen.add(rp)
            if any(os.path.exists(os.path.normpath(os.path.join(r, rp))) for r in (base, root)):
                n_ok += 1
                continue
            parent = os.path.dirname(rp)
            if parent and os.path.isdir(os.path.normpath(os.path.join(base, parent))):
                dangling.append("%s (its %s/ is right there, the file is not)" % (rp, parent))
                continue
            bn = os.path.basename(rp).lower()
            elsewhere = [] if bn in POINTER_GENERIC else idx.get(bn, [])
            if len(elsewhere) == 1:
                dangling.append("%s (moved? the one %s in this repo is %s)"
                                % (rp, bn, os.path.relpath(elsewhere[0], root).replace(os.sep, "/")))
            else:
                unresolved.append(rp)
        # The count goes in the LABEL, not the detail, because details are only printed for rows
        # that are not PASS. A pointer check that found zero candidates and a pointer check that
        # verified twenty-one both print "[PASS] shard pointers resolve" otherwise, and those are
        # very different sentences.
        label = "shard pointers resolve (%d): %s" % (len(seen), rel_skill)
        if dangling:
            check(label, False, "%d of %d dangling -> %s" % (len(dangling), len(seen),
                                                             "; ".join(dangling)))
        elif unresolved:
            check(label, WARN,
                  "%d of %d do not resolve here (fine if they name a runtime output or another "
                  "repo) -> %s" % (len(unresolved), len(seen), ", ".join(unresolved)))
        else:
            check(label, True, "%d resolved" % n_ok)


# =====================================================================================
# Retrofit markers in instruction text (Spec v1 s11)
# =====================================================================================
# THE DEFECT
#     "Phase 5 adds a catalyst modifier" tells a reader what CHANGED. It does not tell them what the
#     rule IS, and it silently assumes they know which phase they are in. Instruction text should
#     state the rule; the history belongs in CHANGELOG.md.
#
# WHY THIS ONE IS DELIBERATELY SMALL
#     The first version of this lint matched seven patterns and hit 261 times across 48 files, with
#     the largest violator being a designated source of truth, and three patterns were ordinary
#     English ("pending" is a state name, "TODO" appears in prose about an output field, a version
#     pin is correct in install instructions). A lint needing a 20 entry allowlist on day one is a
#     lint that gets muted. So this matches only the RETROFIT SYNTAX: an iteration marker adjacent to
#     a rule verb.
#
# WHAT WAS MEASURED BEFORE SHIPPING (2026-07-31, whole fleet)
#     Including bare version numbers (v1.2, 0.15): 16 hits, of which 6 were false (a price per kWh,
#     a third party API version, a config spec's own version history). Dropped.
#     Iteration markers only: 8 hits in 5 files, all in one repo, all hand-verified genuine. That is
#     what ships. Scope is SKILL.md plus reference/, the instruction surface. README, ROADMAP,
#     CHANGELOG and PHILOSOPHY are excluded by design: a changelog's job IS to say "v0.2 adds X",
#     and including them added 4 hits, all legitimate narrative.
#     Marker findings report WARN: 8 of 8 precision on one fleet on one day is good enough to
#     surface prose, not good enough to block a commit on it. An unreadable target is a separate
#     scan failure, because no conclusion about its instruction text was established.
_FENCE = re.compile(r"^\s*```")
_RETROFIT = re.compile(
    r"(?:\b(?:iteration|round|revision|rev|pass|phase)\s*#?\d+\b|#\d+\b)"   # the marker
    r"[^.\n]{0,40}?\s"                                                      # a short span
    r"(?:adds|now|introduces|changes|refines|removes|replaces|is\s+removed|no\s+longer)\b",
    re.I)


def retrofit_hits(path):
    """Markers outside fenced code blocks, or None when the file could not be read."""
    hits, in_fence = [], False
    text = read(path)
    if text is None:
        return None
    for i, line in enumerate(text.splitlines(), 1):
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _RETROFIT.search(line)
        if m:
            hits.append((i, m.group(0).strip()))
    return hits


def check_retrofit_markers(root, contents=None):
    if contents is None:
        contents = check_skill_md_content(root)
    targets = []
    for p in contents:
        targets.append(p)
        targets += sorted(glob.glob(os.path.join(os.path.dirname(p), "reference", "**", "*.md"),
                                    recursive=True))
    hits, unreadable = [], []
    hit_files = set()
    for t in targets:
        file_hits = retrofit_hits(t)
        if file_hits is None:
            unreadable.append(os.path.relpath(t, root).replace(os.sep, "/"))
            continue
        for ln, frag in file_hits:
            hits.append("%s:%d %r" % (os.path.relpath(t, root).replace(os.sep, "/"), ln, frag))
            hit_files.add(t)
    if not targets:
        return
    scanned = len(targets) - len(unreadable)
    if unreadable:
        check("instruction text scan complete", False,
              "%d of %d files scanned; unreadable: %s"
              % (scanned, len(targets), "; ".join(unreadable)))
    if hits:
        shown = "; ".join(hits[:4])
        more = "" if len(hits) <= 4 else " (+%d more)" % (len(hits) - 4)
        # "across %d file(s)" used to be handed len(targets), the number of files SCANNED, so
        # small-cap-deepdive's 8 markers in 5 files read as "8 markers across 10 files". Both
        # numbers are worth having and they answer different questions, so both are named: how many
        # files CARRY a marker, and how many were looked at.
        check("instruction text states rules, not version deltas", WARN,
              "%d retrofit marker(s) in %d of %d file(s) scanned -> %s%s. State the rule; the "
              "history belongs in CHANGELOG.md."
              % (len(hits), len(hit_files), scanned, shown, more))
    elif not unreadable:
        check("instruction text states rules, not version deltas (%d files scanned)" % scanned,
              True)


def kit_path(root, key, rel):
    """A file in the local kit checkout named by `git config fleet.<key>`, or None."""
    p = subprocess.run(["git", "config", "--get", "fleet." + key], cwd=root,
                       capture_output=True, text=True)
    base = p.stdout.strip()
    return os.path.join(base, *rel.split("/")) if base else None


def check_provenance(root):
    """The skill-smith provenance mark (reference/repo-layout.md, Provenance). WARN only: it is a
    presentation duty, filled by apply_provenance.py, and never a gate."""
    import apply_provenance
    label = "provenance: Built with skill-smith mark"
    owner = apply_provenance.origin_owner(root)
    if owner is None:
        check(label, NOT_APPLICABLE, "no origin; owner unknown")
        return
    if owner.lower() != apply_provenance.OWNER.lower():
        check(label, NOT_APPLICABLE, "origin owner %s; the mark goes only into %s repositories"
              % (owner, apply_provenance.OWNER))
        return
    name = apply_provenance.repo_metadata(root)[0]
    cff = read(os.path.join(root, "CITATION.cff")) or ""
    if name == "skill-smith":
        check("provenance: CITATION.cff", True if cff.startswith("cff-version:") else WARN,
              "" if cff else "missing CITATION.cff")
        return
    readme = read(os.path.join(root, "README.md")) or ""
    readme_cn = read(os.path.join(root, "README_CN.md"))
    missing = []
    if "Built with skill-smith" not in readme:
        missing.append("README badge")
    if apply_provenance.SECTION_EN not in readme:
        missing.append("README section")
    if readme_cn is not None and apply_provenance.SECTION_CN not in readme_cn:
        missing.append("README_CN section")
    if "title: skill-smith" not in cff:
        missing.append("CITATION.cff skill-smith reference")
    check(label, WARN if missing else True,
          "missing %s; run scripts/apply_provenance.py" % ", ".join(missing) if missing else "")


def check_documentation(root, stage="accepted"):
    """Delegate structural documentation rules to the fleet-style checkout."""
    checker = kit_path(root, "style", "tools/doc_contract.py")
    if not checker or not os.path.isfile(checker):
        check("documentation: checker available", False,
              "git config fleet.style is unset or its checkout has no tools/doc_contract.py")
        return
    try:
        result = subprocess.run([sys.executable, checker, "--root", root, "--profile", "skill",
                                 "--stage", stage, "--json"], cwd=root, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=60)
        report = json.loads(result.stdout)
        if not isinstance(report, dict):
            raise ValueError("documentation report must be an object")
        rows = report["checks"]
        expected = {"docs.required", "readme.philosophy", "readme.install", "docs.placeholders",
                    "version.source", "version.current", "changelog.releases", "roadmap.current",
                    "links.local"}
        maintenance = {"readme.maintenance", "changelog.maintenance"}
        if (type(report.get("schema_version")) is not int or report["schema_version"] != 1
                or report.get("profile") != "skill"
                or report.get("stage") != stage or type(report.get("ok")) is not bool
                or not isinstance(rows, list) or len(rows) not in (len(expected), len(expected | maintenance))):
            raise ValueError("unsupported or incomplete checker report")
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("name"), str)
                    or not row["name"] or row.get("status") not in (PASS, FAIL, NOT_APPLICABLE)
                    or (row.get("status") == NOT_APPLICABLE and row["name"] not in maintenance)
                    or (row["name"] in maintenance and row.get("status") != NOT_APPLICABLE)
                    or not isinstance(row.get("detail", ""), str)):
                raise ValueError("invalid documentation check row")
        names = [row["name"] for row in rows]
        if len(set(names)) != len(names) or set(names) not in (expected, expected | maintenance):
            raise ValueError("schema v1 requires a complete supported set of named documentation checks")
        unverified = report.get("unverified")
        if (not isinstance(unverified, list) or not unverified
                or any(not isinstance(item, str) or not item.strip() for item in unverified)):
            raise ValueError("documentation report must retain explicit unverified boundaries")
        failures = report.get("failures")
        if not isinstance(failures, list) or any(
                not isinstance(row, dict) or not isinstance(row.get("name"), str)
                or not isinstance(row.get("detail"), str) for row in failures):
            raise ValueError("invalid documentation failure list")
        failed_names = [row["name"] for row in failures]
        if (len(set(failed_names)) != len(failed_names)
                or set(failed_names) != {row["name"] for row in rows if row["status"] == FAIL}):
            raise ValueError("documentation failure list disagrees with check rows")
        passed = all(row["status"] != FAIL for row in rows)
        if report["ok"] != passed or result.returncode != (0 if passed else 1):
            raise ValueError("checker exit status disagrees with report")
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
        check("documentation: check completed", False, str(exc))
        return
    for row in rows:
        detail = row.get("detail", "")
        check("documentation: " + row["name"],
              NOT_APPLICABLE if row["status"] == NOT_APPLICABLE else row["status"] != FAIL, detail)
    check("documentation: unverified boundaries", WARN, "; ".join(unverified))


def main(root, stage="accepted"):
    root = os.path.abspath(os.path.expanduser(root))
    name = os.path.basename(root)

    # 1) required files
    required = ["README.md", "README_CN.md", "LICENSE",
                os.path.join(".claude-plugin", "plugin.json"), "ROADMAP.md", "CHANGELOG.md"]
    for rel in required:
        check("file: %s" % rel, os.path.isfile(os.path.join(root, rel)))

    # 1b) the PII gate (Spec v1 section 8) -- REQUIRED, not a later hardening pass.
    # Private records in public history require history remediation, not only a working-file edit.
    # Run the safety gate before commit so examples and generated artifacts remain synthetic.
    # A repo without the gate is a repo accumulating that debt right now.
    # The checks live in the local fleet-guards and fleet-style checkouts named by
    # git config fleet.guards and fleet.style; the repo carries the .githooks shims that run
    # them, plus .pii-allow and .dataclass.json, which are facts about THIS repo.
    for rel in [".githooks/pre-commit", ".githooks/pre-push", ".pii-allow", ".dataclass.json"]:
        check("gate file: %s" % rel, os.path.isfile(os.path.join(root, *rel.split("/"))))
    staged = subprocess.run(["git", "ls-files", "-s", "--", ".githooks/pre-commit", ".githooks/pre-push"],
                            cwd=root, capture_output=True, text=True).stdout.split("\n")
    modes = [line.split()[0] for line in staged if line.strip()]
    check("hooks: .githooks shims tracked as executable", modes == ["100755", "100755"],
          "modes %s" % (modes or "untracked"))
    hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
    check("hooks: core.hooksPath = .githooks", hooks_path == ".githooks", hooks_path or "unset")

    # FAIL, not skip, when a scanner is absent: a report that drops a check reads exactly like
    # one where the check passed.
    guard = kit_path(root, "guards", "tools/pii_guard.py")
    if not guard or not os.path.isfile(guard):
        check("PII gate: scan completed (tree + history)", False,
              "git config fleet.guards is unset or has no tools/pii_guard.py, so NOTHING scanned this repo")
    else:
        p = subprocess.run([sys.executable, guard, "--tree", "--history"],
                           cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
        diagnostics = "\n".join(part.strip() for part in (p.stdout, p.stderr) if part.strip())
        if p.returncode:
            check("PII gate: scan completed (tree + history)", False,
                  "exit %d%s" % (p.returncode, ":\n" + diagnostics if diagnostics else "; no diagnostics"))
        else:
            warned = bool(p.stderr.strip() or re.search(
                r"\bWARN(?:ING)?\b|HISTORY-DEBT|CROSS-REPO|NOT examined|no blocking findings",
                diagnostics, re.IGNORECASE))
            check("PII gate: no blocking findings (tree + history)", WARN if warned else True,
                  diagnostics)

    # 1c) the DATA BOUNDARY (Spec v1 section 9) -- the PRIMARY control; the scan above is a backstop.
    # Runtime records can disclose private activity without containing an email or phone number,
    # so every path is TOOL, FIXTURE or DATA and the shipped repository is an UNINITIALIZED TOOL.
    boundary = kit_path(root, "guards", "tools/data_boundary.py")
    if not boundary or not os.path.isfile(boundary):
        check("data boundary: repo is an uninitialized tool", False,
              "git config fleet.guards is unset or has no tools/data_boundary.py, so it asserted nothing")
    else:
        p = subprocess.run([sys.executable, boundary], cwd=root, capture_output=True, text=True)
        check("data boundary: repo is an uninitialized tool", p.returncode == 0,
              (p.stderr or "").strip().splitlines()[0] if p.returncode else "")

    # 1d) the DASH gate (Spec v1 section 10): published prose carries no en/em dash.
    dguard = kit_path(root, "style", "tools/dash_guard.py")
    if not dguard or not os.path.isfile(dguard):
        check("dash gate: prose is dash-clean (tree)", False,
              "git config fleet.style is unset or has no tools/dash_guard.py, so nothing was examined")
    else:
        p = subprocess.run([sys.executable, dguard, "--tree"], cwd=root, capture_output=True, text=True)
        check("dash gate: prose is dash-clean (tree)", p.returncode == 0,
              (p.stderr or "").strip().splitlines()[0] if p.returncode else "")

    # at least one skills/*/SKILL.md
    skill_mds = skill_md_paths(root)
    check("skills/*/SKILL.md present", len(skill_mds) > 0, "%d found" % len(skill_mds))

    # 1e) what the SKILL.md itself costs and whether it keeps its promises (Spec v1 section 11).
    # Everything above asks whether a FILE exists. These three ask whether the always-loaded file is
    # affordable, whether the shards it points at are actually there, and whether it states rules
    # rather than a version history. All three were unmeasured until 2026-07-31, and the fleet had
    # drifted accordingly: a 41,959-char always-loaded file, three dangling shard pointers, and
    # instruction text that told the reader which phase added a rule instead of what the rule is.
    contents = check_skill_md_content(root)
    check_skill_md_size(root, contents)
    check_shard_pointers(root, contents)
    check_retrofit_markers(root, contents)

    # 2) plugin.json fingerprint
    pj_raw = read(os.path.join(root, ".claude-plugin", "plugin.json"))
    if pj_raw:
        try:
            pj = json.loads(pj_raw)
            check("plugin.author.name == DaizeDong", pj.get("author", {}).get("name") == "DaizeDong")
            check("plugin.license == MIT", pj.get("license") == "MIT")
            check("plugin.homepage pattern",
                  pj.get("homepage") == "https://github.com/DaizeDong/%s" % pj.get("name", ""),
                  pj.get("homepage", ""))
            kw = pj.get("keywords", [])
            check("plugin.keywords end with 'skill'", bool(kw) and kw[-1] == "skill", str(kw[-3:]))
            check("plugin.name kebab-case", bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", pj.get("name", ""))),
                  pj.get("name", ""))
        except Exception as e:
            check("plugin.json valid JSON", False, str(e))
    else:
        check("plugin.json readable", False)

    # Documentation version surfaces belong to the shared checker. Plugin packaging above
    # remains skill-only; repository kinds without a plugin use the shared checker directly.
    readme = read(os.path.join(root, "README.md")) or ""
    readme_cn = read(os.path.join(root, "README_CN.md")) or ""

    # 4) packaging badge block; version badges and current-source declarations are shared rules.
    check("README badge: Claude Code Skill (orange)",
          "Claude%20Code-Skill-orange" in readme)
    check("README badge: License MIT (blue)", "License-MIT-blue" in readme)
    # EN + CN is the floor, not the ceiling: a repo that also ships ES writes
    # "Languages-EN%20%2F%20CN%20%2F%20ES-blue", which is a superset of the requirement. The old
    # substring test read that as a MISSING badge, i.e. it penalized a repo for translating more.
    check("README badge: Languages (blue)",
          bool(re.search(r"Languages-EN%20%2F%20CN(?:%20%2F%20[A-Z]{2})*-blue", readme)))
    check("README bilingual switch line", "[English](README.md)" in readme and "README_CN.md" in readme)
    check_documentation(root, stage)
    check_provenance(root)

    # report
    print("Skill Repo Spec v1 conformance: %s" % root)
    print("-" * 60)
    n_fail = n_warn = 0
    for nm, ok, detail in results:
        if ok is True:
            tag = PASS
        elif ok == NOT_APPLICABLE:
            tag = NOT_APPLICABLE
        elif ok == WARN:
            tag = WARN
            n_warn += 1
        else:
            tag = FAIL
            n_fail += 1
        line = "  [%s] %s" % (tag, nm)
        if detail and (tag != PASS or detail.startswith("NOT_APPLICABLE:")):
            line += "  -> %s" % detail
        print(line)
    # The grandfathered always-loaded debt, restated on its own, every run, whatever the verdict.
    # It is printed here and not only as WARN rows because the rows scroll and this is the number
    # that decides whether "the fleet is within budget" is a true sentence.
    if GRANDFATHER_DEBT["entries"]:
        print("-" * 60)
        print("  GRANDFATHERED ALWAYS-LOADED DEBT (carried, not fixed):")
        for r in GRANDFATHER_DEBT["rows"]:
            print("    %s" % r)
    print("-" * 60)
    total = len(results)
    not_applicable = sum(ok == NOT_APPLICABLE for _, ok, _ in results)
    # This summary line is what fleet_check.py lifts into the nightly digest, so the WARN count has
    # to be ON it. A warning that only exists in the full log is a warning nobody reads.
    #
    # The grandfather clause has to be on it for the same reason and a stronger one: the allowlist
    # was seeded with exactly the files over the fail line, so without this the very first fleet run
    # printed "N/N passed" over 59,007 characters of exempted always-loaded debt. A summary that can
    # say "passed" while carrying an exemption it does not mention is the gate reassuring its reader,
    # which is the one thing this file is not allowed to do.
    tail = []
    if n_fail:
        tail.append("%d FAIL" % n_fail)
    if n_warn:
        tail.append("%d WARN" % n_warn)
    if not_applicable:
        tail.append("%d NOT_APPLICABLE" % not_applicable)
    if GRANDFATHER_DEBT["entries"]:
        tail.append("%d grandfathered, %d chars over target%s"
                    % (GRANDFATHER_DEBT["entries"], GRANDFATHER_DEBT["over_target"],
                       ", %d OVERDUE" % GRANDFATHER_DEBT["overdue"]
                       if GRANDFATHER_DEBT["overdue"] else ""))
    print("%d/%d passed%s" % (total - n_fail - n_warn - not_applicable, total - not_applicable,
                              "" if not tail else "  (%s)" % ", ".join(tail)))
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check a skill repository against Skill Repo Spec v1.")
    parser.add_argument("repo_dir", help="skill repository directory")
    parser.add_argument("--stage", choices=("draft", "accepted", "release"), default="accepted",
                        help="trusted invocation stage; draft checks never establish acceptance")
    args = parser.parse_args()
    sys.exit(main(args.repo_dir, args.stage))
