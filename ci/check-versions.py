#!/usr/bin/env python3
"""Fail if a page hard-codes a release number where readers copy it: image tags, chart versions,
the install VERSION, the Cargo git tag, the image-tag table and "Current release". Those must use
{{talaan_version}}, {{talaan_minor}}, {{chart_version}} or {{core_version}} (ci/versions.py), so a
release bump is one line in book.toml.

Pages that record history or measurements may name old versions anywhere."""
import glob
import re
import sys

HISTORY = {"src/reference/changelog.md", "src/performance/benchmarks.md"}
V = r"\d+\.\d+\.\d+"
PATTERNS = [
    (rf"ghcr\.io/talaan-dev/talaan:{V}", "image tag: use talaan:{{talaan_version}}"),
    (rf"docker\.io/[\w.-]+/talaan:{V}", "image tag: use talaan:{{talaan_version}}"),
    (rf"charts/talaan\b.*--version\s+{V}", "chart version: use --version {{chart_version}}"),
    (rf"VERSION=v{V}", "install version: use VERSION=v{{talaan_version}}"),
    (rf"talaan-core\b.*tag\s*=\s*\"v{V}\"", "Cargo tag: use v{{core_version}}"),
    (rf"Current release:?\**\s*{V}", "current release: use {{talaan_version}}"),
    (rf"^\|\s*`{V}`,\s*`\d+\.\d+`\s*\|", "image-tag table: use {{talaan_version}} and {{talaan_minor}}"),
]


def check(files):
    bad = []
    for f in files:
        if f in HISTORY:
            continue
        for no, line in enumerate(open(f, encoding="utf-8"), 1):
            for pat, fix in PATTERNS:
                if re.search(pat, line):
                    bad.append(f"{f}:{no}: hard-coded {fix}")
    return bad


if __name__ == "__main__":
    assert re.search(PATTERNS[0][0], "cosign verify ghcr.io/talaan-dev/talaan:0.5.0 \\")
    assert not re.search(PATTERNS[0][0], "ghcr.io/talaan-dev/talaan:{{talaan_version}}")
    assert re.search(PATTERNS[2][0], "helm install talaan oci://ghcr.io/talaan-dev/charts/talaan -n talaan --version 0.6.1")
    assert re.search(PATTERNS[2][0], "helm upgrade x oci://ghcr.io/talaan-dev/charts/talaan --version 0.6.0 \\")
    assert not re.search(PATTERNS[2][0], "charts/talaan -n talaan --version {{chart_version}}")
    assert re.search(PATTERNS[5][0], "**Current release: 0.5.0** (30 November")
    assert re.search(PATTERNS[6][0], "| `0.5.0`, `0.5` | the latest release |")
    problems = check(sorted(glob.glob("src/**/*.md", recursive=True)))
    print("\n".join(problems) or "no hard-coded current versions")
    sys.exit(1 if problems else 0)
