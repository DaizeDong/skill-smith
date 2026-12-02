#!/usr/bin/env python3
"""Configuration report for a skill repository (reference/config-spec.md section 8). It never blocks.

Five reports: schema valid (scripts/config_contract.py), loader current (the vendored
skill_config.py and config_cli.py equal skill-smith's templates), CONFIG.md current (render_docs
--check), migrations contiguous, and applicability: N/A for a recorded `none` with no reader in
code, a discrepancy for readers without a schema, `pending` while no decision is recorded, and
`legacy` while a config.contract.json remains.

--inventory is a migration aid, not proof: it lists observed readers (env names read in code,
argparse defaults, DEFAULT_* dicts, companion keys absent from the schema, schema fields no code
names) and an unresolved list that static reading cannot see, to be closed by hand.

Usage: python check_config_conformance.py <repo> [--inventory]
Exit 0 when every applicable report passes, 1 otherwise.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import artifact_catalog  # noqa: E402
import config_contract  # noqa: E402
import render_docs  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "config")
VENDORED = ("skill_config.py", "config_cli.py")
ENV_READ = re.compile(r"""(?:os\.environ\.get|os\.getenv|environ\.get)\(\s*["']([A-Z][A-Z0-9_]+)["']"""
                      r"""|os\.environ\[\s*["']([A-Z][A-Z0-9_]+)["']\s*\]|\$env:([A-Z][A-Z0-9_]+)\b(?!\s*=(?!=))""")
ARG_DEFAULT = re.compile(r"""add_argument\(\s*["'](--[a-z0-9-]+)["'][^)]*?default\s*=\s*(?!argparse\.SUPPRESS|None|False)""", re.S)
DEFAULT_DICT = re.compile(r"^\s*(DEFAULT_[A-Z0-9_]*)\s*=\s*\{", re.M)


def code_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", "node_modules")]
        for name in files:
            if name.endswith((".py", ".ps1", ".sh")) and name not in VENDORED:
                yield os.path.join(base, name)


def readers(root):
    """{"env": {name: [files]}, "argparse": [...], "dicts": [...]} observed in code."""
    env, args, dicts = {}, [], []
    for path in code_files(root):
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        text = render_docs.read(path) or ""
        for m in ENV_READ.finditer(text):
            env.setdefault(next(g for g in m.groups() if g), set()).add(rel)
        args += ["%s %s" % (rel, m.group(1)) for m in ARG_DEFAULT.finditer(text)]
        dicts += ["%s %s" % (rel, m.group(1)) for m in DEFAULT_DICT.finditer(text)]
    return env, args, dicts


def config_readers(env):
    """Env names that look like configuration of this skill rather than platform variables."""
    platform = {"HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PATH", "TEMP", "TMP", "PYTHONPATH",
                "PYTHONIOENCODING", "CI", "GITHUB_TOKEN", "GH_TOKEN", "COMPUTERNAME", "USERNAME", "PROGRAMDATA",
                "PUBLIC", "USERDOMAIN", "ALLUSERSPROFILE", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC",
                "PROGRAMFILES", "HOMEDRIVE", "HOMEPATH", "PROCESSOR_ARCHITECTURE", "OS",
                "CLAUDE_CONFIG_DIR", "JAVA_HOME"}
    return sorted(n for n in env if n not in platform)


def applicability(root, schema):
    profile = artifact_catalog.load_profile(root)
    decision = (profile.get("configuration") or {}).get("decision")
    env, _, _ = readers(root)
    found = config_readers(env)
    if os.path.isfile(os.path.join(root, "config.contract.json")):
        return "FAIL", "legacy: config.contract.json remains; convert it to config.schema.json"
    if schema:
        return "PASS", "config.schema.json declares the configuration"
    if decision == "none":
        return ("PASS" if not found else "FAIL",
                "N/A (recorded none)" if not found else "recorded none, yet code reads %s" % ", ".join(found[:6]))
    if decision == "pending":
        return "PASS", "pending: %s" % profile["configuration"].get("reopen", "")
    if found:
        return "FAIL", "code reads %s without a config.schema.json or a recorded decision" % ", ".join(found[:6])
    return "FAIL", "no config.schema.json and no recorded configuration decision in %s" % artifact_catalog.PROFILE


def skill_dir(root, skill_name):
    """skills/<dir> holding the vendored loader: the directory of x-config commands.cli, else skills/<skill>."""
    schema = render_docs.load_json(os.path.join(root, "config.schema.json")) or {}
    cli = schema.get("x-config", {}).get("commands", {}).get("cli")
    return os.path.dirname(os.path.dirname(cli)) if cli else os.path.join("skills", skill_name)


def loader_current(root, skill_name):
    stale = []
    for name in VENDORED:
        with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
            want = f.read()
        have = render_docs.read(os.path.join(root, skill_dir(root, skill_name), "scripts", name))
        if have != want:
            stale.append(name if have is not None else name + " (absent)")
    return stale


def inventory(root, schema):
    env, args, dicts = readers(root)
    declared = set()
    if schema:
        x = schema["x-config"]
        declared |= set(x.get("env", {})) | {x["discovery"]["env"], x["discovery"]["env"][:-len("CONFIG")] + "DATA_DIR"}
        for doc, parts, node, _dyn in config_contract.template().Skill(os.path.join(root, "config.schema.json")).walk_leaves():
            if node.get("x-env"):
                declared.add(node["x-env"])
    print("Observed readers (a migration aid, not proof):")
    for name in config_readers(env):
        print("  env %s%s: %s" % (name, "" if name in declared else " (undeclared)", ", ".join(sorted(env[name]))))
    for line in args:
        print("  argparse default: " + line)
    for line in dicts:
        print("  default dict: " + line)
    if schema:
        texts = "".join(render_docs.read(p) or "" for p in code_files(root))
        skill = config_contract.template().Skill(os.path.join(root, "config.schema.json"))
        for doc, parts, node, _dyn in skill.walk_leaves():
            pointer = "/" + "/".join(parts)
            if parts and parts[-1] != "*" and pointer not in texts and parts[-1] not in texts:
                print("  schema field with no reader in code: %s %s" % (doc, pointer))
        try:
            root_dir, _ = skill.resolve_root()
            raw = skill.read_documents(root_dir)
            for problem in skill.problems(raw, stored=True):
                if problem.endswith("unknown key"):
                    print("  companion key absent from the schema: %s" % problem.rsplit(":", 1)[0])
        except Exception as exc:  # noqa: BLE001  the companion is optional for the inventory
            print("  companion not read (%s)" % type(exc).__name__)
    tasks = render_docs.load_json(os.path.join(root, "automation", "tasks.json")) or {}
    print("Unresolved (close each by hand in the conversion notes):")
    for task in tasks.get("tasks", []):
        print("  scheduled argv of %s: %s" % (task.get("id"), " ".join(task.get("argv", []))))
    print("  env injected by wrappers or launchers")
    print("  files chosen at run time from arguments or data")
    print("  external callers of this skill's scripts")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("repo")
    ap.add_argument("--inventory", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.abspath(os.path.expanduser(a.repo))
    schema = render_docs.load_json(os.path.join(root, "config.schema.json"))
    if a.inventory:
        inventory(root, schema)
        return 0
    rows = []
    state, detail = applicability(root, schema)
    rows.append(("applicability", state, detail))
    if schema:
        problems = config_contract.problems(root)
        rows.append(("schema valid", "FAIL" if problems else "PASS", "; ".join(problems[:6])))
        stale = loader_current(root, schema.get("x-config", {}).get("skill", ""))
        rows.append(("loader current", "FAIL" if stale else "PASS",
                     "regenerate from skill-smith assets/config: " + ", ".join(stale) if stale else ""))
        try:
            docs = [rel for rel, _o, _n in render_docs.planned(root, "config")]
        except Exception as exc:  # noqa: BLE001
            docs = ["unrenderable (%s)" % type(exc).__name__]
        rows.append(("CONFIG.md current", "FAIL" if docs else "PASS",
                     "run scripts/render_docs.py" if docs else ""))
        migrations = [p for p in problems if p.startswith("migrations.json") or "migrations.json" in p]
        rows.append(("migrations contiguous", "FAIL" if migrations else "PASS", "; ".join(migrations)))
    print("Configuration report: %s" % root)
    for name, state, detail in rows:
        print("  [%s] %s%s" % (state, name, "  -> " + detail if detail else ""))
    return 1 if any(state == "FAIL" for _n, state, _d in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
