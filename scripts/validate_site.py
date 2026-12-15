#!/usr/bin/env python3
"""Validate the built Hugo output in public/.

Checks: homepage + all article pages exist, every HTML page has a title,
meta description, canonical and OG tags, JSON-LD parses, and internal
links resolve to a real file. Exits non-zero on any failure.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = os.path.join(ROOT, "public")
failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL:", msg)


def check_page(path, rel):
    text = open(path, encoding="utf-8", errors="ignore").read()
    # Paginator redirect stubs (page/1/) intentionally carry no head metadata.
    if "http-equiv=refresh" in text or 'http-equiv="refresh"' in text:
        return text
    # Google Search Console HTML-file verification files are plain text by design.
    if re.fullmatch(r"google[0-9a-f]+\.html", os.path.basename(path)) and text.strip().startswith("google-site-verification:"):
        return text
    if "<title>" not in text:
        fail(f"{rel}: missing <title>")
    if not re.search(r'name="?description"?', text):
        fail(f"{rel}: missing meta description")
    if not re.search(r'rel="?canonical"?', text):
        fail(f"{rel}: missing canonical")
    if "og:title" not in text:
        fail(f"{rel}: missing Open Graph tags")
    for block in re.findall(r'<script[^>]*type="?application/ld\+json"?>.*?</script>', text, re.S):
        block = re.sub(r'^<script[^>]*>', "", block)
        block = re.sub(r'</script>$', "", block)
        try:
            json.loads(block)
        except Exception as exc:
            fail(f"{rel}: invalid JSON-LD ({exc})")
    return text


def main():
    if not os.path.isdir(PUB):
        print("FAIL: public/ not found — run hugo --gc --minify first")
        return 1

    html_files = []
    for dirpath, _, files in os.walk(PUB):
        for f in files:
            if f.endswith(".html"):
                html_files.append(os.path.join(dirpath, f))
    print(f"Checking {len(html_files)} HTML pages...")

    texts = {}
    for path in html_files:
        rel = os.path.relpath(path, PUB)
        texts[path] = check_page(path, rel)

    # Required pages
    for rel in ["index.html", "about/index.html", "search/index.html",
                "entertainment/index.html", "sports/index.html",
                "claims-examined/index.html", "404.html",
                "robots.txt", "sitemap.xml", "index.xml"]:
        if not os.path.exists(os.path.join(PUB, rel)):
            fail(f"missing required page: {rel}")

    # Article count (sections)
    for section in ["entertainment", "sports", "claims-examined", "gen-z"]:
        d = os.path.join(PUB, section)
        count = 0
        if os.path.isdir(d):
            for sub in os.listdir(d):
                if os.path.isfile(os.path.join(d, sub, "index.html")):
                    count += 1
        print(f"  {section}: {count} articles")
        if count == 0:
            fail(f"section {section} has no articles")

    # Internal links resolve
    broken = set()
    for path, text in texts.items():
        for href in re.findall(r'href="?(/[^"\s>#?]*)"?', text):
            if href == "/" or href.startswith("//"):
                continue
            target = os.path.join(PUB, href.lstrip("/"))
            if os.path.isdir(target):
                target = os.path.join(target, "index.html")
            if not os.path.exists(target):
                broken.add(href)
    for href in sorted(broken)[:20]:
        fail(f"broken internal link: {href}")
    if len(broken) > 20:
        fail(f"... and {len(broken) - 20} more broken links")

    # Article pages must use the full article layout (byline/share/sources/author).
    # Regression guard: Hugo's default single-page template can silently win
    # over _default/single.html if a page.html template reappears.
    for section in ["entertainment", "sports", "claims-examined", "gen-z"]:
        d = os.path.join(PUB, section)
        if not os.path.isdir(d):
            continue
        for sub in os.listdir(d):
            article = os.path.join(d, sub, "index.html")
            if os.path.isfile(article):
                text = texts.get(article, "")
                for needle, label in [("share-row", "share row"), ("sources-box", "sources box"),
                                      ("author-box", "author box"), ("byline", "byline")]:
                    if needle not in text:
                        fail(f"{section}/{sub}: article layout missing {label} (wrong template?)")

    # RSS and sitemap parse
    for name in ["index.xml", "sitemap.xml"]:
        try:
            ET.parse(os.path.join(PUB, name))
        except Exception as exc:
            fail(f"{name} does not parse: {exc}")

    # CSS/JS fingerprinted assets referenced and present
    home = texts.get(os.path.join(PUB, "index.html"), "")
    css = re.findall(r'href="?(/css/[^"\s>]+\.css)"?', home)
    js = re.findall(r'src="?(/js/[^"\s>]+\.js)"?', home)
    if not css:
        fail("homepage has no CSS asset")
    if not js:
        fail("homepage has no JS asset")
    for asset in css + js:
        if not os.path.exists(os.path.join(PUB, asset.lstrip("/"))):
            fail(f"missing asset: {asset}")

    if failures:
        print(f"\n{len(failures)} failure(s).")
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
