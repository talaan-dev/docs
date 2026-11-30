#!/usr/bin/env python3
"""After `mdbook build`: search-engine metadata that mdBook doesn't write.

For every page in src/SUMMARY.md, in book/<page>.html:
  - the book-wide <meta name="description"> becomes the page's own: its first paragraph,
    shortened to about 155 characters;
  - <link rel="canonical">, Open Graph and Twitter card tags (with the site's social image).
print.html (the whole book on one page) and 404.html get `noindex`, so they don't compete
with the real pages. book/sitemap.xml lists every page, with <lastmod> from git (CI must
check out with fetch-depth: 0, or every page gets the same date).

Usage: python3 ci/seo.py [base-url]   (default https://talaan-dev.github.io/docs/)"""
import html
import os
import re
import subprocess
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://talaan-dev.github.io/docs/"
IMAGE = "https://talaan-dev.github.io/social.png"
SITE = "Talaan"
DESC = re.compile(r'<meta name="description" content="[^"]*">')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import versions  # noqa: E402  the same {{talaan_version}} values the pages get


def version_values(path="book.toml"):
    sect = re.search(r"\[preprocessor\.versions\](.*?)(?:\n\[|\Z)", open(path, encoding="utf-8").read(), re.S)
    return versions.values(dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"', sect.group(1), re.M))) if sect else {}


def pages(summary="src/SUMMARY.md"):
    out = []
    for link in re.findall(r"\]\(([^)]+\.md)\)", open(summary, encoding="utf-8").read()):
        if link not in out:
            out.append(link)
    return out


def html_path(md):
    """mdBook builds README.md as index.html; every other page keeps its path."""
    return re.sub(r"(^|/)README\.html$", r"\1index.html", md[:-3] + ".html")


def url_of(md):
    path = html_path(md)
    return BASE + ("" if path == "index.html" else path)


def plain(text):
    """Markdown inline → plain text."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\*\*|\*|`", "", text)  # bold, italics, code; keep _ (TALAAN_CONFIG)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def description(md, limit=155):
    """The first prose paragraph after the title; skips banners (>), lists, tables, code."""
    para, fenced = [], False
    for line in open(os.path.join("src", md), encoding="utf-8"):
        s = line.strip()
        if s.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        if not s:
            if para and len(plain(" ".join(para))) >= 80:  # a short tagline: read on
                break
            continue
        if para or not re.match(r"(#|>|\||!\[|<|[-*+] |\d+\. )", s):
            para.append(s)
    text = plain(versions.substitute(" ".join(para), VALUES)) if VALUES else plain(" ".join(para))
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return text


def title_of(page_html):
    m = re.search(r"<title>(.*?)</title>", page_html, re.S)
    return html.unescape(m.group(1).strip()) if m else SITE


def head_tags(md, page_html):
    a = lambda s: html.escape(s, quote=True)  # noqa: E731
    url, desc, title = url_of(md), description(md), title_of(page_html)
    return "\n".join([
        f'<meta name="description" content="{a(desc)}">',
        f'<link rel="canonical" href="{a(url)}">',
        '<meta property="og:type" content="article">',
        f'<meta property="og:site_name" content="{SITE}">',
        f'<meta property="og:title" content="{a(title)}">',
        f'<meta property="og:description" content="{a(desc)}">',
        f'<meta property="og:url" content="{a(url)}">',
        f'<meta property="og:image" content="{IMAGE}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta name="twitter:card" content="summary_large_image">',
    ])


def lastmod(md):
    return subprocess.run(["git", "log", "-1", "--format=%cs", "--", os.path.join("src", md)],
                          capture_output=True, text=True).stdout.strip() or None


VALUES = {}


def main():
    global VALUES
    VALUES = version_values()
    assert html_path("README.md") == "index.html" and url_of("README.md") == BASE
    assert html_path("guides/web-ui.md") == "guides/web-ui.html"
    assert plain("**Talaan** is [an LDAP](x.md) `server`.") == "Talaan is an LDAP server."
    assert plain("`TALAAN_CONFIG` or *x*") == "TALAAN_CONFIG or x"
    rows = []
    for md in pages():
        path = os.path.join("book", html_path(md))
        if not os.path.exists(path):
            sys.exit(f"seo: {md} is in SUMMARY.md but {path} was not built")
        page = open(path, encoding="utf-8").read()
        if 'rel="canonical"' in page:
            sys.exit(f"seo: {path} already has a canonical link: run on a fresh build only")
        if not DESC.search(page):
            sys.exit(f"seo: no <meta name=description> to replace in {path}")
        page = DESC.sub(lambda _: head_tags(md, page), page, count=1)
        open(path, "w", encoding="utf-8").write(page)
        mod = lastmod(md)
        rows.append(f"  <url><loc>{html.escape(url_of(md))}</loc>"
                    + (f"<lastmod>{mod}</lastmod>" if mod else "") + "</url>")
    for extra in ("print.html", "404.html"):
        path = os.path.join("book", extra)
        if os.path.exists(path):
            page = open(path, encoding="utf-8").read()
            if 'name="robots"' in page:  # mdBook's print.html already has one
                continue
            page = page.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
            open(path, "w", encoding="utf-8").write(page)
    open("book/sitemap.xml", "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows) + "\n</urlset>\n")
    print(f"seo: {len(rows)} pages, sitemap.xml written")


if __name__ == "__main__":
    main()
