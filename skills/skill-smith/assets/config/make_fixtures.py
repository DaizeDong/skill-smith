"""Generate the synthetic public config examples from config.schema.json; never reads real data.

Each document gets `<file name>.example` at the repository root (a collection item is named after
its document), built from each field's synthetic `examples`, else its default; optional groups are
included so every field is shown. Run: python tools/make_fixtures.py --out .
"""
import argparse
import json
import re
from pathlib import Path


def build(schema, node):
    while isinstance(node, dict) and "$ref" in node:
        target = schema
        for part in node["$ref"][2:].split("/"):
            target = target[part]
        node = dict(target, **{k: v for k, v in node.items() if k != "$ref"})
    if node.get("examples"):
        return node["examples"][0]
    if "default" in node:
        return node["default"]
    if node.get("type") == "object" and "properties" in node:
        return {k: build(schema, sub) for k, sub in node["properties"].items()}
    if node.get("type") == "object" and isinstance(node.get("additionalProperties"), dict):
        return {"example": build(schema, node["additionalProperties"])}
    if node.get("type") == "array":
        return [build(schema, node["items"])] if isinstance(node.get("items"), dict) else []
    kind = node.get("type")
    kind = [t for t in kind if t != "null"][0] if isinstance(kind, list) else kind
    return {"integer": node.get("minimum", 0), "number": node.get("minimum", 0), "boolean": False}.get(kind, "example")


def config_nodes(layout):
    """{address: file pattern} for the config nodes of layout.json; a parameter reads as `*`."""
    found = {}

    def walk(nodes, base):
        for address, node in (nodes or {}).items():
            here = "/".join(p for p in (base, node.get("path")) if p)
            if "entry" in node:
                found[address] = re.sub(r"\{[a-z][a-z0-9_]*\}", "*", here + "/" + node["entry"])
            elif "path" in node and "nodes" not in node:
                found[address] = here
            walk(node.get("nodes"), here)
    walk(((layout.get("companion") or {}).get("config") or {}).get("nodes"), "config")
    return found


def config_examples(repo, out):
    """Write one example per declared document; returns the written names."""
    repo, out = Path(repo), Path(out)
    schema = json.loads((repo / "config.schema.json").read_text(encoding="utf-8"))
    if (repo / "layout.json").is_file():
        rows = config_nodes(json.loads((repo / "layout.json").read_text(encoding="utf-8")))
    else:
        rows = {a["artifact_id"]: a["path_pattern"]
                for a in json.loads((repo / "storage.contract.json").read_text(encoding="utf-8"))["artifacts"]}
    written = []
    for doc, spec in schema["x-config"]["documents"].items():
        pattern = rows[spec.get("node") or spec["artifact"]]
        node = schema["properties"][doc]
        value = build(schema, node)
        if "*" in pattern:
            value = value["example"]
        name = pattern.rsplit("/", 1)[-1].replace("*", doc) + ".example"
        out.mkdir(parents=True, exist_ok=True)
        (out / name).write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        written.append(name)
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    for name in config_examples(Path(__file__).resolve().parents[1], args.out):
        print("wrote %s" % name)


if __name__ == "__main__":
    main()
