"""Static checks of a skill's config.schema.json (reference/config-spec.md sections 1 and 8).

problems(root) returns a list of findings, empty when the schema holds: x-config against
assets/config/descriptor.schema.json, the root against the 2020-12 metaschema, the authoring
keyword subset, scope plus description plus default-or-required on every leaf, always-active groups
in `required`, unique override destinations and none under collections or arrays, a storage row for
every document, asset and `artifact:` secret source with a matching collection shape, existing
`checks` paths, and migrations.json contiguous from 0 to schema_version. It reports; it never blocks.
"""
import importlib.util
import json
import os
import re

SCHEMA = "config.schema.json"
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets", "config")
ALLOWED = {
    "$schema", "$id", "$defs", "$ref", "title", "description", "type", "properties", "additionalProperties",
    "required", "items", "minItems", "maxItems", "uniqueItems", "enum", "const", "minimum", "maximum",
    "exclusiveMinimum", "exclusiveMaximum", "minLength", "maxLength", "pattern", "format", "default", "examples",
}
SCOPES = {"shared", "per-user", "per-machine", "secret"}


def template():
    """skill-smith's loader template, used to navigate a target's declarations."""
    spec = importlib.util.spec_from_file_location("_skill_config_template", os.path.join(ASSETS, "skill_config.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _keywords(node, where, out):
    if isinstance(node, list):
        for i, item in enumerate(node):
            _keywords(item, "%s/%d" % (where, i), out)
        return
    if not isinstance(node, dict):
        return
    for key, value in node.items():
        if key.startswith("x-"):
            continue
        if key not in ALLOWED:
            out.append("%s: keyword %s is outside the authoring subset" % (where or "/", key))
            continue
        if key in ("properties", "$defs"):
            for name, sub in value.items():
                _keywords(sub, "%s/%s/%s" % (where, key, name), out)
        elif key in ("items", "additionalProperties") and isinstance(value, dict):
            _keywords(value, "%s/%s" % (where, key), out)


def _leaves(skill, out):
    dests = {}
    for doc in skill.documents():
        start = skill.resolve(skill.schema["properties"][doc])
        node = skill.resolve(start["additionalProperties"]) if skill.is_collection(doc) else start
        stack = [(node, (doc,), skill.is_collection(doc))]
        while stack:
            n, path, dynamic = stack.pop()
            where = "/".join(path)
            n = skill.resolve(n)
            required = set(n.get("required", []))
            for key, raw in n.get("properties", {}).items():
                sub = skill.resolve(raw)
                at = "%s/%s" % (where, key)
                if sub.get("type") == "object" and "properties" in sub:
                    if sub.get("x-optional"):
                        if key in required or "default" in sub:
                            out.append("%s: an x-optional group is never required and has no default" % at)
                    elif key not in required:
                        out.append("%s: an always-active group must be listed in its parent's required" % at)
                    stack.append((sub, path + (key,), dynamic))
                    continue
                if sub.get("x-scope") not in SCOPES:
                    out.append("%s: x-scope must be one of %s" % (at, ", ".join(sorted(SCOPES))))
                if not str(sub.get("description", "")).strip():
                    out.append("%s: description is required" % at)
                if ("default" in sub) == (key in required):
                    out.append("%s: a leaf has a default or is required, never both or neither" % at)
                if sub.get("x-scope") == "secret" and raw.get("$ref") != "#/$defs/secret_ref":
                    out.append("%s: a secret-scoped field is a $ref to #/$defs/secret_ref" % at)
                for kind in ("x-env", "x-cli"):
                    if sub.get(kind):
                        if dynamic:
                            out.append("%s: %s is not allowed under a collection or an array" % (at, kind))
                        dest = sub[kind].lstrip("-").replace("-", "_") if kind == "x-cli" else "env:" + sub[kind]
                        if dest in dests:
                            out.append("%s: override %s is also used by %s" % (at, sub[kind], dests[dest]))
                        dests[dest] = at
                items = sub.get("items")
                if sub.get("type") == "array" and isinstance(items, dict) and skill.resolve(items).get("type") == "object":
                    stack.append((items, path + (key, "*"), True))
            extra = n.get("additionalProperties")
            if isinstance(extra, dict) and skill.resolve(extra).get("type") == "object":
                stack.append((extra, path + ("*",), True))


def _rows(skill, out):
    x = skill.x
    for doc, spec in x.get("documents", {}).items():
        row = skill.rows.get(spec["artifact"])
        if row is None:
            out.append("document %s: no storage row %s" % (doc, spec["artifact"]))
            continue
        node = skill.resolve(skill.schema.get("properties", {}).get(doc, {}))
        if not node:
            out.append("document %s: no root property" % doc)
            continue
        collection = "*" in row["path_pattern"]
        is_map = node.get("type") == "object" and isinstance(node.get("additionalProperties"), dict) \
            and "properties" not in node
        if row["path_pattern"].count("*") > 1 or "**" in row["path_pattern"]:
            out.append("document %s: a collection row has exactly one *" % doc)
        if collection != is_map:
            out.append("document %s: row %s and the root property disagree on collection shape" % (doc, row["path_pattern"]))
    for name in skill.schema.get("properties", {}):
        if name not in x.get("documents", {}):
            out.append("root property %s is not a declared document" % name)
    for aid, spec in x.get("assets", {}).items():
        if spec["artifact"] not in skill.rows:
            out.append("asset %s: no storage row %s" % (aid, spec["artifact"]))
    for name, spec in x.get("secrets", {}).items():
        for source in spec["sources"]:
            if source.startswith("artifact:"):
                artifact = source[len("artifact:"):].split("#")[0]
                if artifact not in skill.rows:
                    out.append("secret %s: no storage row %s" % (name, artifact))
                elif "*" in skill.rows[artifact]["path_pattern"]:
                    out.append("secret %s: the storage row %s names one file, not a pattern" % (name, artifact))


def _migrations(skill, root, out):
    rel = (skill.skill_dir / "config" / "migrations.json").as_posix()
    if not os.path.isfile(os.path.join(root, rel)):
        out.append("%s is missing" % rel)
        return
    expected = 0
    for t in skill.migrations:
        if t.get("from") != expected or t.get("to") != expected + 1:
            out.append("migrations.json: transitions must be contiguous from 0 (found %s->%s)" % (t.get("from"), t.get("to")))
            return
        if t.get("kind") not in ("identity", "transform") or not str(t.get("summary", "")).strip():
            out.append("migrations.json %d->%d: kind identity or transform, with a summary" % (t["from"], t["to"]))
        if t.get("module") and not os.path.isfile(os.path.join(root, skill.skill_dir, "config", "migrations", t["module"])):
            out.append("migrations.json %d->%d: module %s is missing" % (t["from"], t["to"], t["module"]))
        if t.get("kind") == "transform" and not t.get("module") and not t.get("default_changes"):
            out.append("migrations.json %d->%d: a transform with neither module nor default_changes changes "
                       "nothing; declare it kind identity" % (t["from"], t["to"]))
        for dc in t.get("default_changes", []):
            if dc.get("existing") not in ("keep", "inherit"):
                out.append("migrations.json %d->%d: default change needs existing keep or inherit" % (t["from"], t["to"]))
        expected += 1
    if expected != skill.version:
        out.append("migrations.json ends at %d, schema_version is %d" % (expected, skill.version))


def problems(root):
    """Findings for root/config.schema.json; empty when it holds."""
    path = os.path.join(root, SCHEMA)
    try:
        with open(path, encoding="utf-8") as f:
            schema = json.load(f)
    except (OSError, ValueError) as exc:
        return ["%s unreadable: %s" % (SCHEMA, type(exc).__name__)]
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return ["jsonschema is not installed; run: python -m pip install 'jsonschema>=4.17'"]
    out = []
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:  # noqa: BLE001  SchemaError
        out.append("not a valid 2020-12 schema at %s" % "/".join(str(p) for p in getattr(exc, "path", [])))
    with open(os.path.join(ASSETS, "descriptor.schema.json"), encoding="utf-8") as f:
        descriptor = json.load(f)
    x_errors = list(Draft202012Validator(descriptor).iter_errors(schema.get("x-config", None)))
    out += ["x-config%s: violates %s" % ("/" + "/".join(str(p) for p in e.absolute_path) if e.absolute_path else "",
                                         e.validator) for e in x_errors]
    if x_errors:
        return out
    _keywords({k: v for k, v in schema.items() if k != "x-config"}, "", out)
    if schema.get("type") != "object" or schema.get("additionalProperties") is not False:
        out.append("the root is an object with additionalProperties false")
    x = schema["x-config"]
    stem = x["skill"].upper().replace("-", "_")
    if x["discovery"] != {"env": stem + "_CONFIG", "sibling": x["skill"] + "-config"}:
        out.append("x-config/discovery must be %s_CONFIG and %s-config" % (stem, x["skill"]))
    plugin = os.path.join(root, ".claude-plugin", "plugin.json")
    if os.path.isfile(plugin):
        with open(plugin, encoding="utf-8") as f:
            if json.load(f).get("name") != x["skill"]:
                out.append("x-config/skill differs from plugin.json name")
    cli = x.get("commands", {}).get("cli")
    if cli is None and not os.path.isfile(os.path.join(root, "skills", x["skill"], "SKILL.md")):
        out.append("x-config/commands/cli is required when skills/%s/ is not the skill directory" % x["skill"])
    elif cli and not (os.path.isfile(os.path.join(root, os.path.dirname(os.path.dirname(cli)), "SKILL.md"))
                      or (cli == "skills/%s/scripts/config_cli.py" % x["skill"]
                          and os.path.isfile(os.path.join(root, "SKILL.md")))):
        out.append("x-config/commands/cli must sit in a skill directory: skills/<dir>/scripts/config_cli.py with "
                   "skills/<dir>/SKILL.md, or skills/<skill>/scripts/config_cli.py with SKILL.md at the root")
    for spec in x.get("checks", []):
        if not os.path.isfile(os.path.join(root, spec.rsplit(":", 1)[0])):
            out.append("check %s: file not found" % spec)
    if not re.fullmatch(r"urn:skill-config:" + re.escape(x["skill"]), str(schema.get("$id", ""))):
        out.append("$id must be urn:skill-config:%s" % x["skill"])
    try:
        skill = template().Skill(path)
    except Exception as exc:  # noqa: BLE001  report what could not be read
        return out + ["declarations unreadable: %s %s" % (type(exc).__name__, exc)]
    _rows(skill, out)
    if not any("no storage row" in p or "no root property" in p for p in out):
        _leaves(skill, out)
    _migrations(skill, root, out)
    return out
