#!/usr/bin/env python3
"""Render a repository's README diagrams: every docs/diagrams/*.dot becomes the .png beside it.

Run it from the skill-smith checkout against any skill repository:

    python tools/render_diagrams.py <repo> [--check] [--dot PATH] [--font NAME]

--check renders into a temporary directory and exits 1 when a committed PNG differs from its source.
Graphviz must be installed; Chinese labels need a CJK font (--font "Noto Sans CJK SC").
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def render(dot, source, destination, font):
    command = [dot, "-Tpng", "-Gdpi=144"]
    if font:
        command.extend("-%sfontname=%s" % (kind, font) for kind in ("G", "N", "E"))
    subprocess.run(command + [str(source), "-o", str(destination)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo")
    parser.add_argument("--dot", default="dot", help="Graphviz executable or path")
    parser.add_argument("--font", help="override all diagram fonts")
    parser.add_argument("--check", action="store_true", help="report PNG drift without writing")
    args = parser.parse_args()
    dot = shutil.which(args.dot)
    if not dot:
        parser.error("Graphviz was not found; install it or pass --dot PATH")
    sources = sorted((Path(args.repo) / "docs" / "diagrams").glob("*.dot"))
    if not sources:
        parser.error("no docs/diagrams/*.dot in %s" % args.repo)
    if not args.check:
        for source in sources:
            render(dot, source, source.with_suffix(".png"), args.font)
            print("rendered %s" % source.with_suffix(".png"))
        return 0
    drift = []
    with tempfile.TemporaryDirectory(prefix="diagrams-") as tmp:
        for source in sources:
            fresh = Path(tmp) / (source.stem + ".png")
            render(dot, source, fresh, args.font)
            committed = source.with_suffix(".png")
            if not committed.is_file() or committed.read_bytes() != fresh.read_bytes():
                drift.append(committed.name)
    print("PNG drift: " + ", ".join(drift) if drift else "all PNGs match their sources")
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
