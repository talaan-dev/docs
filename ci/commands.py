#!/usr/bin/env python3
"""The documented-commands manifest for the docs-commands e2e (talaan-e2e).

Every ```sh block in src/ is a command a reader may copy, so each one must be classified:

  <!-- e2e-page: needs=single -->            once per page: the default for its blocks
  <!-- e2e: id=first-whoami expect=exit0 --> right before a block, to name it or override

Keys: id (default <page>-<n>), old / new (what ldappasswd's -A / -S prompt for), now (a time literal in the block that the harness replaces
with the current time, so a past-time example has data on a fresh server), pw (the password `-W` prompts for; default the admin's), needs = none | single | cluster | k8s | skip:<reason>,
expect = exit0 | fail | stdout~<regex> (no spaces: one token each), fresh (start a new server first), after=<id>.
A page's blocks run in order against one fresh server unless they say otherwise.

  python3 ci/commands.py --check            fail if a block isn't classified (CI)
  python3 ci/commands.py book/commands.json write the manifest (after mdbook build)

Placeholders ({{talaan_version}} etc.) are filled from book.toml, as on the pages."""
import datetime
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import versions  # noqa: E402

SHELLS = {"sh", "bash", "shell", "console"}
NEEDS = re.compile(r"^(none|single|cluster|k8s|skip:.+)$")
EXPECT = re.compile(r"^(exit0|fail|stdout~.+)$")
ADMIN_PW = "a-long-admin-passphrase"  # the one admin password every page uses
MARK = re.compile(r"<!--\s*e2e(-page)?:(.*?)-->")


def parse(attrs, where):
    out = {}
    for tok in attrs.split():
        k, _, v = tok.partition("=")
        if k in ("fresh",) and not v:
            out[k] = True
        elif k in ("id", "needs", "expect", "after", "pw", "now", "old", "new") and v:
            out[k] = v
        else:
            raise ValueError(f"{where}: unknown e2e key {tok!r}")
    if "needs" in out and not NEEDS.match(out["needs"]):
        raise ValueError(f"{where}: needs={out['needs']!r}")
    if "expect" in out and not EXPECT.match(out["expect"]):
        raise ValueError(f"{where}: expect={out['expect']!r}")
    return out


def blocks(path):
    """(marker, page marker, start line, end line, lang, body) for each fenced block."""
    lines = open(path, encoding="utf-8").read().splitlines()
    page, pending, out, i = None, None, [], 0
    while i < len(lines):
        line = lines[i]
        m = MARK.search(line)
        if m:
            attrs = parse(m.group(2), f"{path}:{i + 1}")
            if m.group(1):
                page = attrs
            else:
                pending = (attrs, i + 1)
            i += 1
            continue
        f = re.match(r"^(\s*)(```|~~~)\s*([\w+-]*)", line)
        if f:
            fence, lang, start, body = f.group(2), f.group(3), i + 1, []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                body.append(lines[i])
                i += 1
            marker = pending[0] if pending and pending[1] >= start - 2 else None
            out.append((marker, page, start, i + 1, lang, "\n".join(body)))
            pending = None
        elif line.strip():
            pending = None if pending and pending[1] < i else pending
        i += 1
    return out


def manifest(src="src"):
    entries, errors, ids = [], [], set()
    vals = versions.values(versions_config())
    for path in sorted(glob.glob(os.path.join(src, "**", "*.md"), recursive=True)):
        page = os.path.relpath(path, src)
        slug = page[:-3].replace("/", "-")
        n = 0
        try:
            found = blocks(path)
        except ValueError as e:
            errors.append(str(e))
            continue
        for marker, pagemark, start, end, lang, body in found:
            if lang not in SHELLS:
                if marker:
                    errors.append(f"{path}:{start}: e2e marker on a ```{lang} block")
                continue
            n += 1
            if marker is None and pagemark is None:
                errors.append(f"{path}:{start}: ```{lang} block without an e2e marker (or e2e-page)")
                continue
            e = {**(pagemark or {}), **(marker or {})}
            e.setdefault("id", f"{slug}-{n}")
            e.setdefault("expect", "exit0")
            if "needs" not in e:
                errors.append(f"{path}:{start}: no needs= (block or page marker)")
                continue
            if re.search(r"(^|\s)curl\s", body) and e["expect"] == "exit0" and not e["needs"].startswith("skip"):
                errors.append(f"{path}:{start}: a curl block needs expect=stdout~... (curl -s exits 0 on HTTP errors)")
            if e["id"] in ids:
                errors.append(f"{path}:{start}: duplicate id {e['id']}")
            ids.add(e["id"])
            entries.append({"id": e["id"], "page": page, "lines": [start, end],
                            "needs": e["needs"], "expect": e["expect"],
                            "fresh": bool(e.get("fresh")), "after": e.get("after"),
                            "password": e.get("pw", ADMIN_PW), "now": e.get("now"),
                            "old_password": e.get("old"), "new_password": e.get("new"),
                            "script": versions.substitute(body, vals)})
    for e in entries:
        if e["after"] and e["after"] not in ids:
            errors.append(f"{e['page']}:{e['lines'][0]}: after={e['after']} names no block")
    return entries, errors


def versions_config():
    text = open("book.toml", encoding="utf-8").read()
    sect = re.search(r"\[preprocessor\.versions\](.*?)(?:\n\[|\Z)", text, re.S)
    return dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"', sect.group(1), re.M)) if sect else {}


def main():
    entries, errors = manifest()
    if errors:
        sys.exit("\n".join(errors))
    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        print(f"commands: {len(entries)} blocks classified")
        return
    out = sys.argv[1] if len(sys.argv) > 1 else "book/commands.json"
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    doc = {"v": 1, "docs_commit": sha,
           "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "admin_password": ADMIN_PW, "commands": entries}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1)
    print(f"commands: {len(entries)} blocks written to {out}")


if __name__ == "__main__":
    t = parse("id=a needs=skip:real-host expect=stdout~ok fresh", "t")
    assert t == {"id": "a", "needs": "skip:real-host", "expect": "stdout~ok", "fresh": True}
    main()
