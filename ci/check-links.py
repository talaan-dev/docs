#!/usr/bin/env python3
"""Check every internal link in src/: the target file exists and, with a #fragment, the target
page has a heading with that id (mdBook's rules). Exit 1 on any broken link.

External links (http/https) are checked separately by lychee, which only warns."""
import glob
import os
import re
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else "src"
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")


def strip_code(text, inline=True):
    """Drop fenced code blocks and (unless inline=False) inline code, where brackets are not links."""
    out, fenced = [], False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else re.sub(r"`[^`]*`", "", line) if inline else line)
    return out


def heading_id(title):
    """mdBook's normalize_id: lowercase; keep letters, digits, _ and -; spaces become -."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)  # [text](url) -> text
    title = re.sub(r"<[^>]+>", "", title).replace("`", "")
    out = []
    for ch in title.strip():
        if ch.isalnum() or ch in "_-":
            out.append(ch.lower())
        elif ch.isspace():
            out.append("-")
    return "".join(out)


def ids_of(path, cache={}):
    if path not in cache:
        seen, ids = {}, set()
        for line in strip_code(open(path, encoding="utf-8").read(), inline=False):  # mdBook keeps code text in ids
            m = HEADING.match(line)
            if not m:
                continue
            base = heading_id(m.group(2))
            n = seen.get(base, 0)
            ids.add(base if n == 0 else f"{base}-{n}")
            seen[base] = n + 1
        cache[path] = ids
    return cache[path]


def check(src):
    bad = []
    for f in sorted(glob.glob(os.path.join(src, "**", "*.md"), recursive=True)):
        lines = strip_code(open(f, encoding="utf-8").read())
        for no, line in enumerate(lines, 1):
            for m in list(LINK.finditer(line)) + list(IMAGE.finditer(line)):
                link = m.group(1)
                if link.startswith(("http://", "https://", "mailto:")):
                    continue
                target, _, frag = link.partition("#")
                path = os.path.normpath(os.path.join(os.path.dirname(f), target)) if target else f
                if not os.path.exists(path):
                    bad.append(f"{f}:{no}: missing file: {link}")
                elif frag and path.endswith(".md") and frag not in ids_of(path):
                    bad.append(f"{f}:{no}: no heading #{frag} in {os.path.relpath(path, src)}")
    return bad


if __name__ == "__main__":
    assert heading_id("Limits (0.5.1)") == "limits-051"
    assert heading_id("9. Set a password, unlock an account") == "9-set-a-password-unlock-an-account"
    assert heading_id("Why not Kerberos, trusts and Group Policy") == "why-not-kerberos-trusts-and-group-policy"
    assert heading_id("Behind a TCP load balancer (PROXY protocol)") == "behind-a-tcp-load-balancer-proxy-protocol"
    assert heading_id("Stale `pwdReset: TRUE` marks") == "stale-pwdreset-true-marks"
    problems = check(SRC)
    print("\n".join(problems) or "all internal links and anchors resolve")
    sys.exit(1 if problems else 0)
