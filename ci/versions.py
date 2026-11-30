#!/usr/bin/env python3
"""mdBook preprocessor: put the current release numbers into the pages.

The numbers live in one place, book.toml:

    [preprocessor.versions]
    command = "python3 -I ci/versions.py"
    talaan = "0.5.1"      # {{talaan_version}}, and {{talaan_minor}} = 0.5
    chart = "0.6.1"       # {{chart_version}}
    core = "0.4.4"        # {{core_version}}

A release bump edits those lines only; ci/check-versions.py keeps hard-coded copies out.
mdBook runs this with `supports <renderer>` first, then sends [context, book] as JSON on stdin
and reads the book back on stdout."""
import json
import re
import sys

KEYS = {"talaan": "talaan_version", "chart": "chart_version", "core": "core_version"}


def values(cfg):
    out = {}
    for key, name in KEYS.items():
        v = cfg.get(key)
        if not isinstance(v, str) or not re.fullmatch(r"\d+\.\d+\.\d+", v):
            sys.exit(f"versions: book.toml [preprocessor.versions] {key} must be X.Y.Z, got {v!r}")
        out[name] = v
    out["talaan_minor"] = out["talaan_version"].rsplit(".", 1)[0]
    return out


def substitute(text, vals):
    def one(m):
        if m.group(1) not in vals:
            sys.exit(f"versions: unknown placeholder {{{{{m.group(1)}}}}}")
        return vals[m.group(1)]
    return re.sub(r"\{\{\s*([a-z_]+_(?:version|minor))\s*\}\}", one, text)


def walk(node, vals):
    """Every chapter's `content`, nested sub-items included, whatever mdBook's JSON layout."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "content" and isinstance(v, str):
                node[k] = substitute(v, vals)
            else:
                walk(v, vals)
    elif isinstance(node, list):
        for v in node:
            walk(v, vals)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "supports":
        sys.exit(0)  # plain text substitution works for every renderer
    context, book = json.load(sys.stdin)
    vals = values(context["config"]["preprocessor"]["versions"])
    walk(book, vals)
    json.dump(book, sys.stdout)


if __name__ == "__main__":
    v = {"talaan_version": "0.5.1", "chart_version": "0.6.1", "core_version": "0.4.4", "talaan_minor": "0.5"}
    assert substitute("talaan:{{talaan_version}} `{{ talaan_minor }}` {{#include x}}", v) == \
        "talaan:0.5.1 `0.5` {{#include x}}"
    main()
