#!/usr/bin/env python3
"""Check a skill repository against reference/repo-layout.md.

Usage:  python check_conformance.py <repo_dir> [--inventory]

--inventory also lists companion path literals still written in code, a migration aid for
moving readers to layout addresses (reference/companion-layout.md).

Checks what keeps a repository true, not its form: SKILL.md metadata, size and pointers,
`plugin.json` fields, version agreement, contract validity, the config schema with its vendored
loader and synthetic examples, Derived blocks in sync (README badges, language blocks, CONFIG.md),
placeholder text, the language pairs `.skill-profile.json` calls for,
PHILOSOPHY.md and that each document selected in .skill-profile.json meets its catalog contract,
plus the privacy checks run from the local fleet-guards and fleet-style checkouts. The provenance
mark and the configuration applicability are WARNs.

PASS holds; WARN is real but not blocking; FAIL is fixable by an edit and exits 1. A check that
does not apply prints a `note:` line and is not counted, so "clean" and "not checked" differ.
Requires PyYAML.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from budget_check import frontmatter_end, parse_frontmatter  # noqa: E402

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
DESCRIPTION_CAP = 180
SKILL_MD_WARN, SKILL_MD_FAIL = 12000, 16000
SEMVER = r"[0-9]+\.[0-9]+\.[0-9]+"
results, notes = [], []


def check(name, ok, detail=""):
    """ok is True, False or WARN."""
    results.append((name, ok, detail))


def note(text):
    notes.append(text)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeError):
        return None


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, "/")


def skill_md_paths(root):
    out = sorted(glob.glob(os.path.join(root, "skills", "*", "SKILL.md")))
    if os.path.isfile(os.path.join(root, "SKILL.md")):
        out.append(os.path.join(root, "SKILL.md"))
    return out


# --- SKILL.md: metadata, L0 budget, size ----------------------------------------------------------
def check_skills(root):
    contents = {}
    paths = skill_md_paths(root)
    check("skills/*/SKILL.md present", bool(paths), "%d found" % len(paths))
    for path in paths:
        label = rel(root, path)
        text = read(path)
        if text is None:
            check("SKILL.md readable: " + label, False)
            continue
        name, description = parse_frontmatter(text)
        lines = text.lstrip("﻿").splitlines()
        body = re.sub(r"<!--.*?-->", "", "\n".join(lines[frontmatter_end(lines) + 1:]), flags=re.S)
        ok = (bool(name) and bool(description) and len(name) <= 64
              and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) is not None and re.search(r"\w", body))
        check("SKILL.md metadata and body: " + label, bool(ok),
              "" if ok else "needs a kebab-case name, a description and a nonempty body")
        if not ok:
            continue
        n = len(description)
        check("L0 description <= %d chars (%d): %s" % (DESCRIPTION_CAP, n, label), n <= DESCRIPTION_CAP,
              "" if n <= DESCRIPTION_CAP else "state only trigger conditions")
        size = len(text)
        verdict = True if size <= SKILL_MD_WARN else (WARN if size <= SKILL_MD_FAIL else False)
        check("SKILL.md size (%d chars): %s" % (size, label), verdict,
              "" if verdict is True else "move step-specific material to reference/<step>.md")
        contents[path] = text
    return contents


# --- pointers and references ----------------------------------------------------------------------
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
_CODE = re.compile(r"`([^`\n]+)`")
_NOT_PATH = re.compile(r"[*<>{}$%?|\"']")
EXTS = (".md", ".py", ".ps1", ".sh", ".yml", ".yaml", ".tmpl", ".json", ".txt", ".js", ".ts")


def as_relpath(token):
    t = (token or "").strip()
    if (not t or " " in t or "://" in t or t.startswith(("#", "mailto:", "/", "~", "\\"))
            or re.match(r"^[A-Za-z]:[\\/]", t) or _NOT_PATH.search(t)):
        return None
    t = t.split("#", 1)[0].rstrip(":,.;")
    return t if "/" in t and t.lower().endswith(EXTS) else None


def check_pointers(root, contents):
    """Every relative file a SKILL.md names resolves against the skill directory or the repo root;
    every reference file is named by its SKILL.md or another reference (something loads it)."""
    for path, text in contents.items():
        base = os.path.dirname(path)
        tokens = {as_relpath(t) for t in _LINK.findall(text) + _CODE.findall(text)} - {None}
        missing = sorted(t for t in tokens if not any(
            os.path.exists(os.path.normpath(os.path.join(r, t))) for r in (base, root)))
        dangling = [t for t in missing if os.path.isdir(os.path.join(base, os.path.dirname(t) or "."))
                    and os.path.dirname(t)]
        label = "SKILL.md pointers resolve (%d): %s" % (len(tokens), rel(root, path))
        if dangling:
            check(label, False, "missing: " + ", ".join(dangling))
        elif missing:
            check(label, WARN, "not in this repo (fine for runtime outputs or other repos): "
                  + ", ".join(missing))
        else:
            check(label, True)
        refs = sorted(glob.glob(os.path.join(base, "reference", "**", "*.md"), recursive=True))
        corpus = text + "".join(read(r) or "" for r in refs)
        unloaded = [rel(base, r) for r in refs
                    if os.path.basename(r) not in corpus.replace(read(r) or "", "", 1)]
        if refs:
            check("reference files have a load condition: " + rel(root, base), WARN if unloaded else True,
                  "nothing names " + ", ".join(unloaded) + "; delete it or state when to load it"
                  if unloaded else "")


# --- placeholders and retired documents -----------------------------------------------------------
_PLACEHOLDER = re.compile(r"^\s*(?:[-*+]\s+|#+\s+)?(?:TODO|TBD|FIXME)\b|<\s*(?:fill|insert)\b[^>]*>"
                          r"|\{\{[^}\n]+\}\}|\bREPLACE_ME\b|待填写|待补充", re.I)
_RETROFIT = re.compile(r"\b(?:iteration|round|revision|phase)\s*#?\d+\b[^.\n]{0,40}?\s"
                       r"(?:adds|now|introduces|changes|removes|replaces|no\s+longer)\b", re.I)


def tracked(root):
    p = git(root, "ls-files", "-z")
    if p.returncode:
        raise SystemExit("git ls-files failed in %s: %s" % (root, p.stderr.strip()))
    return [f for f in p.stdout.split("\0") if f]


def prose_lines(text):
    fence = False
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence:
            yield i, line


def check_placeholders(root, files):
    hits, history = [], []
    for f in files:
        if os.path.basename(f) == ".gitkeep":
            hits.append(f)
            continue
        if not f.endswith(".md"):
            continue
        text = read(os.path.join(root, f)) or ""
        hits += ["%s:%d" % (f, i) for i, line in prose_lines(text) if _PLACEHOLDER.search(line)]
        if "/skills/" in "/" + f or f == "SKILL.md":
            history += ["%s:%d" % (f, i) for i, line in prose_lines(text) if _RETROFIT.search(line)]
    check("no placeholder text or .gitkeep", not hits,
          "" if not hits else "fill or delete: " + ", ".join(hits[:8]) + (" (+%d)" % (len(hits) - 8)
                                                                        if len(hits) > 8 else ""))
    if history:
        check("instructions state rules, not history", WARN, ", ".join(history[:6]))
    log = read(os.path.join(root, "CHANGELOG.md")) or ""
    if re.search(r"^##\s*\[?Unreleased", log, re.M | re.I):
        check("CHANGELOG has released sections only", WARN, "fold the Unreleased section into the next release")


# --- PHILOSOPHY.md and selected documents (reference/repo-layout.md sections 2 and 3) -------------
def check_selection(root):
    import artifact_catalog
    phil = read(os.path.join(root, "PHILOSOPHY.md"))
    check("PHILOSOPHY.md present with a principle", bool(phil) and re.search(r"^###?\s+\S", phil, re.M) is not None,
          "" if phil else "write the skill's real tradeoffs; restore a prior version from git history if one exists")
    try:
        profile = artifact_catalog.load_profile(root)
    except ValueError as exc:
        check(artifact_catalog.PROFILE + " valid", False, str(exc))
        return
    record = os.path.join(root, artifact_catalog.PROFILE)
    if artifact_catalog.legacy_profile(root):
        both = os.path.isfile(record)
        check(artifact_catalog.PROFILE + " name", False if both else WARN,
              "both profile.json and .skill-profile.json exist" if both
              else "rename profile.json with scripts/render_docs.py")
    elif not os.path.isfile(record):
        note("%s absent: no optional documents selected" % artifact_catalog.PROFILE)
    else:
        try:
            from jsonschema import Draft202012Validator
            with open(os.path.join(artifact_catalog.ASSETS, "skill-profile.schema.json"), encoding="utf-8") as f:
                errors = list(Draft202012Validator(json.load(f)).iter_errors(profile))
            check(artifact_catalog.PROFILE + " matches its schema", not errors,
                  "; ".join("%s %s" % ("/".join(map(str, e.absolute_path)), e.validator) for e in errors[:4]))
        except ImportError:
            note("jsonschema absent: %s shape not checked" % artifact_catalog.PROFILE)
    problems = []
    for doc, meta in profile["selected"].items():
        path = os.path.join(root, *doc.rstrip("/").split("/"))
        if not os.path.exists(path):
            problems.append("%s selected but absent" % doc)
            continue
        if not str(meta.get("why", "")).strip():
            problems.append("%s has no why" % doc)
        text = read(path) if os.path.isfile(path) else ""
        if doc == "ROADMAP.md":
            items = [l for l in text.splitlines() if l.startswith("- ")]
            bad = [l for l in items if not artifact_catalog.ROADMAP_ITEM.match(l) or "Done when:" not in l]
            if not items or bad:
                problems.append("ROADMAP.md needs '- **R<n>** intent. Done when: check' items")
        elif doc == "CONFIG.md" and os.path.isfile(os.path.join(root, "config.schema.json")):
            problems.append("CONFIG.md is derived from config.schema.json; remove its selected entry")
        elif doc == "CONFIG.md" and not os.path.isfile(os.path.join(root, "config.contract.json")):
            problems.append("CONFIG.md without config.schema.json")
        elif doc == "DATA.md" and not any(os.path.isfile(os.path.join(root, f))
                                          for f in ("layout.json", "storage.contract.json")):
            problems.append("DATA.md without layout.json")
        elif doc.startswith(("docs/decisions/", "docs/evidence/")) and os.path.isdir(path):
            undated = [f for f in os.listdir(path) if not re.match(r"\d{4}-\d{2}-\d{2}-", f)]
            if undated:
                problems.append("%s undated: %s" % (doc, ", ".join(undated)))
    for doc, meta in profile["pending"].items():
        if os.path.exists(os.path.join(root, *doc.rstrip("/").split("/"))):
            problems.append("%s is present; move it to selected" % doc)
        if not str(meta.get("until", "")).strip():
            problems.append("%s pending without until" % doc)
    problems += ["%s declined without reopen" % d for d, m in profile["declined"].items()
                 if not str(m.get("reopen", "")).strip()]
    check("selected documents meet their contracts (%d)" % len(profile["selected"]), not problems,
          "; ".join(problems))
    unrecorded = [p for e in artifact_catalog.load_catalog() if e["kind"] == "optional"
                  for p in artifact_catalog.paths_of(e)
                  if p not in profile["selected"] and p not in profile["pending"]
                  and os.path.exists(os.path.join(root, *p.rstrip("/").split("/")))]
    if unrecorded:
        check("present optional documents are selected in " + artifact_catalog.PROFILE, WARN,
              "add a selected entry with a why: " + ", ".join(unrecorded))
    check_pairs(root, profile)


def check_pairs(root, profile):
    """Each language pair the profile calls for exists, and both files carry the switcher."""
    import artifact_catalog
    lang = artifact_catalog.creator_language(profile)
    if "creator_language" not in profile:
        note("creator_language not recorded in %s: English only, no language pairs" % artifact_catalog.PROFILE)
        if os.path.isfile(os.path.join(root, "README_CN.md")):
            check("language pairs", WARN, "README_CN.md present: record creator_language and drop its selected entry")
        return
    if lang not in artifact_catalog.load_languages():
        check("language pairs", False, "creator_language %s has no entry under languages in catalog.json" % lang)
        return
    problems = ["%s is not pairable in catalog.json" % d for d in profile.get("paired") or []
                if artifact_catalog.pairable(d) is None]
    pairs = artifact_catalog.pairs(root, profile)
    for en, cn in pairs:
        for doc in (en, cn):
            text = read(os.path.join(root, *doc.split("/")))
            if text is None:
                problems.append("%s missing" % doc)
            elif "<!-- generated:languages -->" not in text:
                problems.append("%s has no switcher; run scripts/render_docs.py" % doc)
    if lang != "en" or pairs:
        check("language pairs (%d, %s)" % (len(pairs), lang), not problems, "; ".join(problems))
    else:
        note("creator_language en: no language pairs")


# --- plugin.json and versions ---------------------------------------------------------------------
def origin_owner(root):
    import apply_provenance
    return apply_provenance.origin_owner(root)


def check_manifest_and_versions(root, owner):
    raw = read(os.path.join(root, ".claude-plugin", "plugin.json"))
    try:
        pj = json.loads(raw) if raw else None
    except ValueError as exc:
        check("plugin.json valid JSON", False, str(exc))
        return
    if not isinstance(pj, dict):
        check("plugin.json present", False)
        return
    name = pj.get("name", "")
    check("plugin.name kebab-case", re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) is not None, name)
    check("plugin.license == MIT", pj.get("license") == "MIT")
    kw = pj.get("keywords") or []
    check("plugin.keywords end with 'skill'", bool(kw) and kw[-1] == "skill", str(kw[-2:]))
    desc = pj.get("description") or ""
    check("plugin.description <= %d chars (%d)" % (DESCRIPTION_CAP, len(desc)),
          True if desc and len(desc) <= DESCRIPTION_CAP else WARN)
    if owner:
        check("plugin.author.name == origin owner", (pj.get("author") or {}).get("name") == owner,
              str(pj.get("author")))
        check("plugin.homepage == github.com/<owner>/<name>",
              pj.get("homepage") == "https://github.com/%s/%s" % (owner, name), pj.get("homepage", ""))
    else:
        note("plugin author and homepage not checked: no origin")

    version = pj.get("version", "")
    sites = {"plugin.json": version}
    cff = read(os.path.join(root, "CITATION.cff"))
    if cff is not None:
        m = re.search(r'^version:\s*"?(' + SEMVER + ')', cff, re.M)
        sites["CITATION.cff"] = m.group(1) if m else None
    py = read(os.path.join(root, "pyproject.toml"))
    if py and re.search(r"^\[project\]", py, re.M):
        m = re.search(r'^version\s*=\s*"(' + SEMVER + ')"', py, re.M)
        sites["pyproject.toml"] = m.group(1) if m else None
    log = read(os.path.join(root, "CHANGELOG.md"))
    released = re.findall(r"^##\s*\[(" + SEMVER + r")\]", log or "", re.M)
    sites["CHANGELOG.md"] = released[0] if released else None
    agree = re.fullmatch(SEMVER, version or "") and len(set(sites.values())) == 1
    check("version agreement (%s)" % version, bool(agree),
          "" if agree else ", ".join("%s=%s" % kv for kv in sites.items()))
    keys = [tuple(map(int, v.split("."))) for v in released]
    check("CHANGELOG releases newest first", keys == sorted(keys, reverse=True))
    if agree:
        tagged = git(root, "tag", "--list", "v" + version).stdout.strip()
        check("release tag v%s" % version, True if tagged else WARN,
              "" if tagged else "no v tag: tag the first release, or cut a baseline with bump_version.py --baseline")


# --- contracts and configuration -------------------------------------------------------------------
def check_layout(root):
    """layout.json compiles; when the companion is reachable, its README and .gitignore are current and
    every companion file has an owning node."""
    try:
        from fleet_guards.runtime import layout
    except ImportError as exc:
        check("layout.json readers importable", False, '%s; run: pip install -e "$(git config --get fleet.guards)"' % exc)
        return
    try:
        lay = layout(source_root=root)
        check("layout.json compiles (%d nodes)" % len(lay.nodes), True)
    except (OSError, ValueError) as exc:
        check("layout.json compiles", False, str(exc))
        return
    try:
        from jsonschema import Draft202012Validator
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "companion", "layout.schema.json")
        with open(here, encoding="utf-8") as f, open(os.path.join(root, "layout.json"), encoding="utf-8") as g:
            errors = list(Draft202012Validator(json.load(f)).iter_errors(json.load(g)))
        check("layout.json matches layout.schema.json", not errors,
              "; ".join("%s %s" % ("/".join(map(str, e.absolute_path)), e.validator) for e in errors[:4]))
    except ImportError:
        note("jsonschema absent: layout.json shape not checked against layout.schema.json")
    try:
        companion = lay.companion_root(required=False)
    except (OSError, ValueError, RuntimeError) as exc:
        check("companion resolvable", WARN, str(exc))
        return
    if companion is None:
        note("companion not found on this machine; its README, .gitignore and files not checked")
        return
    import companion_readme
    import render_docs
    rows = companion_readme.declarations(root)
    readme = render_docs.read(os.path.join(companion, "README.md"))
    stale = [name for name, current, want in (
        ("README.md", readme, companion_readme.render(root, str(companion), rows, readme)),
        (".gitignore", render_docs.read(os.path.join(companion, ".gitignore")), render_docs.companion_gitignore(root)))
        if current != want]
    check("companion README and .gitignore generated from layout.json", WARN if stale else True,
          "run scripts/companion_readme.py %s %s: %s" % (root, companion, ", ".join(stale)) if stale else "")
    unowned = companion_readme.unowned(root, str(companion))
    check("companion files have an owning node", WARN if unowned else True,
          ", ".join("%s (%d)" % kv for kv in unowned[:6]) + ("; declare them in layout.json or remove them" if unowned else ""))


def inventory_literals(root):
    """Companion path literals in code: candidates to replace with layout addresses."""
    try:
        from fleet_guards.runtime import layout_module
        lay = layout_module().compile_value(json.load(open(os.path.join(root, "layout.json"), encoding="utf-8")))
    except (ImportError, OSError, ValueError) as exc:
        print("inventory: layout.json unreadable (%s)" % exc)
        return
    needles = {}
    for node in lay.nodes.values():
        literal = (node.spec.get("path") or "")
        if literal and len(literal) > 3 and "{" not in literal:
            needles.setdefault(literal, node.address)
    print("Companion path literals in code (a migration aid; addresses replace them):")
    for f in tracked(root):
        if not f.endswith((".py", ".ps1", ".sh", ".js", ".cmd")) and not f.startswith("automation/"):
            continue
        text = read(os.path.join(root, f)) or ""
        for i, line in enumerate(text.splitlines(), 1):
            for literal, address in needles.items():
                if "lay." not in line and re.search(r"""(^|["'/\\])%s(["'/\\]|$)""" % re.escape(literal), line) and (
                        "." in literal or re.search(r"""[/\\]%s|%s[/\\]""" % (re.escape(literal), re.escape(literal)), line)):
                    print("  %s:%d  %s -> %s" % (f, i, literal, address))


def check_contracts(root):
    has_layout = os.path.isfile(os.path.join(root, "layout.json"))
    has_contract = os.path.isfile(os.path.join(root, "storage.contract.json"))
    if has_layout and has_contract:
        check("one storage declaration", False, "delete storage.contract.json; layout.json replaces it")
    if has_layout:
        check_layout(root)
        return
    if not has_contract:
        note("storage.contract.json absent; not checked")
    try:
        if os.path.isfile(os.path.join(root, "storage.contract.json")):
            from fleet_guards.runtime import storage_contract
            try:
                storage_contract().validate_contract(root)
                check("storage.contract.json valid", True)
            except (OSError, ValueError) as exc:
                check("storage.contract.json valid", False, str(exc))
    except ImportError as exc:
        check("contract validators importable", False,
              '%s; run: pip install -e "$(git config --get fleet.guards)"' % exc)
    if os.path.isfile(os.path.join(root, "config.contract.json")):
        check("config.contract.json converted", WARN,
              "config.schema.json replaces it (reference/config-spec.md section 9)")


def check_configuration(root):
    import check_config_conformance as ccc
    import render_docs
    schema_path = os.path.join(root, "config.schema.json")
    schema = render_docs.load_json(schema_path) if os.path.isfile(schema_path) else None
    state, detail = ccc.applicability(root, schema)
    check("configuration applicability", True if state == "PASS" else WARN, detail if state != "PASS" else "")
    present = os.path.isfile(os.path.join(root, "CONFIG.md"))
    legacy = os.path.isfile(os.path.join(root, "config.contract.json"))
    check("CONFIG.md exists exactly when config.schema.json does",
          True if present == bool(schema) else (WARN if legacy else False),
          "" if present == bool(schema) else ("run scripts/render_docs.py" if schema
                                              else "delete CONFIG.md or add the schema"))
    if schema:
        import config_contract
        problems = config_contract.problems(root)
        check("config.schema.json valid", not problems, "; ".join(problems[:6]))
        stale = ccc.loader_current(root, schema.get("x-config", {}).get("skill", ""))
        migrated = os.path.isfile(os.path.join(root, "layout.json"))
        check("vendored config loader current", True if not stale else (False if migrated else WARN),
              ("regenerate: " + ", ".join(stale) + ("" if migrated else " (when the skill moves to layout.json)"))
              if stale else "")
        if not problems:
            check_examples(root, config_contract.template().Skill(schema_path))
    try:
        drift = [rel for rel, _o, _n in render_docs.planned(root)]
    except Exception as exc:  # noqa: BLE001  report, never crash the checker
        drift = ["unrenderable (%s)" % type(exc).__name__]
    converted = "<!-- generated:badges -->" in (read(os.path.join(root, "README.md")) or "")
    check("Derived blocks current (badges, language blocks, CONFIG.md)", True if not drift else (False if converted else WARN),
          ("run scripts/render_docs.py: " + ", ".join(drift)) if drift else "")


def check_examples(root, skill):
    """Each synthetic `<document file>.example` validates against the stored schema."""
    found = 0
    for doc in skill.documents():
        name = os.path.basename(skill.doc_pattern(doc)).replace("*", doc) + ".example"
        path = os.path.join(root, name)
        if not os.path.isfile(path):
            continue
        found += 1
        try:
            with open(path, encoding="utf-8") as f:
                value = json.load(f)
        except ValueError:
            check("example validates: " + name, False, "not valid JSON")
            continue
        problems = skill.problems({doc: {"example": value} if skill.is_collection(doc) else value}, stored=True)
        check("example validates: " + name, not problems, "; ".join(problems[:4]))
    if not found:
        note("no config example fixtures; tools/make_fixtures.py writes them from the schema's examples")


# --- privacy: run the fleet-guards and fleet-style checks -----------------------------------------
def kit(root, key, relpath):
    base = git(root, "config", "--get", "fleet." + key).stdout.strip()
    path = os.path.join(base, *relpath.split("/")) if base else ""
    return path if path and os.path.isfile(path) else None


def run_kit(root, label, key, relpath, args):
    tool = kit(root, key, relpath)
    if not tool:
        check(label, False, "git config fleet.%s is unset or has no %s; nothing was checked" % (key, relpath))
        return
    p = subprocess.run([sys.executable, tool, *args], cwd=root, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = "\n".join(s.strip() for s in (p.stdout, p.stderr) if s.strip())
    if p.returncode:
        check(label, False, "exit %d: %s" % (p.returncode, out.splitlines()[-1] if out else "no output"))
    else:
        check(label, True)


def check_privacy(root):
    check(".dataclass.json present", os.path.isfile(os.path.join(root, ".dataclass.json")))
    staged = git(root, "ls-files", "-s", "--", ".githooks/pre-commit", ".githooks/pre-push").stdout
    modes = [line.split()[0] for line in staged.splitlines() if line.strip()]
    check(".githooks shims tracked as executable", modes == ["100755", "100755"], str(modes or "untracked"))
    hooks = git(root, "config", "--get", "core.hooksPath").stdout.strip()
    check("core.hooksPath = .githooks", hooks == ".githooks", hooks or "unset")
    run_kit(root, "PII scan (tree + history)", "guards", "tools/pii_guard.py", ["--tree", "--history"])
    run_kit(root, "data boundary", "guards", "tools/data_boundary.py", [])
    run_kit(root, "dash-clean prose (tree)", "style", "tools/dash_guard.py", ["--tree"])


# --- provenance (WARN only) -----------------------------------------------------------------------
def check_provenance(root, owner):
    import apply_provenance
    if owner is None or owner.lower() != apply_provenance.OWNER.lower():
        note("provenance not applicable: origin owner %s" % (owner or "unknown"))
        return
    cff = read(os.path.join(root, "CITATION.cff")) or ""
    name = apply_provenance.repo_metadata(root)[0]
    if name == "skill-smith":
        check("provenance: CITATION.cff", True if cff.startswith("cff-version:") else WARN)
        return
    import render_docs
    decision, detail = render_docs.attribution(root)
    if decision != "yes":
        note("provenance not expected: %s" % detail)
        return
    readme = read(os.path.join(root, "README.md")) or ""
    readme_cn = read(os.path.join(root, "README_CN.md"))
    missing = [part for part, ok in (
        ("CITATION.cff skill-smith reference", "title: skill-smith" in cff),
        ("README badge", "Built%20with-skill--smith" in readme),
        ("README section", apply_provenance.SECTION_EN in readme),
        ("README_CN section", readme_cn is None or apply_provenance.SECTION_CN in readme_cn)) if not ok]
    check("provenance: Built with skill-smith mark", WARN if missing else True,
          "missing %s; run scripts/apply_provenance.py" % ", ".join(missing) if missing else "")


def main(root, inventory=False):
    root = os.path.abspath(os.path.expanduser(root))
    owner = origin_owner(root)
    files = tracked(root)
    contents = check_skills(root)
    check_pointers(root, contents)
    check_placeholders(root, files)
    check_selection(root)
    check_manifest_and_versions(root, owner)
    check_contracts(root)
    check_configuration(root)
    check_privacy(root)
    check_provenance(root, owner)

    print("Skill repository conformance (reference/repo-layout.md): %s" % root)
    print("-" * 60)
    n_fail = n_warn = 0
    for name, ok, detail in results:
        tag = PASS if ok is True else (WARN if ok == WARN else FAIL)
        n_fail += tag == FAIL
        n_warn += tag == WARN
        print("  [%s] %s%s" % (tag, name, "  -> " + detail if detail and tag != PASS else ""))
    for text in notes:
        print("  note: %s" % text)
    print("-" * 60)
    tail = ", ".join(s for s in ("%d FAIL" % n_fail if n_fail else "",
                                 "%d WARN" % n_warn if n_warn else "") if s)
    print("%d/%d passed%s" % (len(results) - n_fail - n_warn, len(results),
                              "  (%s)" % tail if tail else ""))
    if inventory and os.path.isfile(os.path.join(root, "layout.json")):
        inventory_literals(root)
    return 1 if n_fail else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Check a skill repository against reference/repo-layout.md.")
    ap.add_argument("repo_dir")
    ap.add_argument("--inventory", action="store_true", help="list companion path literals still in code")
    args = ap.parse_args()
    sys.exit(main(args.repo_dir, args.inventory))
