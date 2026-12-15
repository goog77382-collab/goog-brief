#!/usr/bin/env python3
"""Validate Goog Brief articles before they may publish.

This is the guardrail between the automated drafter and the live site.
An article passes only if it has complete metadata, at least two sources
on distinct domains, sufficient original-body length and structure, no
high-risk auto-publish patterns, no advice/guarantee language, and a
local featured image that actually exists.

Usage:
    python3 automation/validate_articles.py content/entertainment/new.md
    python3 automation/validate_articles.py content/   # recursive
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HOLD_PATTERNS = [
    r"\bhas died\b", r"\bpassed away\b", r"\bwas arrested\b", r"\baccused of\b",
    r"\balleged to have\b", r"\bcommitted suicide\b", r"\bsexual assault\b",
    r"\braped\b", r"\bdiagnosed with cancer\b", r"\bsure-shot\b",
    r"\bguaranteed returns\b", r"\bbetting tip\b",
]
BANNED_PHRASES = [
    "guaranteed returns", "100% guaranteed", "sure-shot prediction",
    "invest now", "double your money", "correct score guaranteed",
]


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        try:
            return json.loads(value) if value[0] == '"' else value[1:-1]
        except Exception:
            return value[1:-1]
    return value


def parse_frontmatter(text):
    """Tiny YAML-subset parser for the frontmatter schema this site uses."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    block = text[3:end]
    body = text[end + 4:]
    meta = {}
    current_key = None
    current_item = None
    for raw in block.splitlines():
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        # List item under a key (e.g. sources:)
        m_item = re.match(r"^(\s*)-\s+(.*)$", raw)
        if m_item and current_key:
            indent = len(m_item.group(1))
            content = m_item.group(2)
            if content.strip() == "":
                current_item = {}
                meta.setdefault(current_key, []).append(current_item)
                continue
            kv = re.match(r"^([^:]+):\s*(.*)$", content)
            if kv and indent <= 4 and not content.startswith(("http://", "https://")):
                # In this schema a "- key: value" line always begins a new
                # mapping item; following indented keys extend it (below).
                current_item = {}
                meta.setdefault(current_key, []).append(current_item)
                meta[current_key][-1][kv.group(1).strip()] = _unquote(kv.group(2))
                continue
            # Scalar list item
            if isinstance(meta.get(current_key), list) and meta[current_key] and isinstance(meta[current_key][-1], dict):
                meta[current_key].append(_unquote(content))
            else:
                meta.setdefault(current_key, []).append(_unquote(content))
            continue
        m_kv = re.match(r"^([A-Za-z_][\w]*):\s*(.*)$", raw)
        if m_kv:
            key, val = m_kv.group(1), m_kv.group(2).strip()
            current_key = key
            current_item = None
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                items = []
                if inner:
                    # split on commas not inside quotes (good enough for tags)
                    for part in re.findall(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'|[^,]+', inner):
                        items.append(_unquote(part.strip()))
                meta[key] = items
            elif val == "":
                meta[key] = []
            else:
                meta[key] = _unquote(val)
            continue
        # Continuation of a mapping value (indented key under current list item)
        m_sub = re.match(r"^\s+([^:]+):\s*(.*)$", raw)
        if m_sub and current_key and isinstance(meta.get(current_key), list) and meta[current_key] and isinstance(meta[current_key][-1], dict):
            meta[current_key][-1][m_sub.group(1).strip()] = _unquote(m_sub.group(2))
    return meta, body


def validate_text(text, source_path=""):
    errors = []
    meta, body = parse_frontmatter(text)

    def need(field):
        if not meta.get(field):
            errors.append(f"missing frontmatter field: {field}")

    for f in ["title", "description", "slug", "featured_image"]:
        need(f)
    if not meta.get("categories"):
        errors.append("missing frontmatter field: categories")

    title = str(meta.get("title", ""))
    if title and not (25 <= len(title) <= 130):
        errors.append(f"title length {len(title)} outside 25-130 chars")

    desc = str(meta.get("description", ""))
    if desc and not (60 <= len(desc) <= 220):
        errors.append(f"description length {len(desc)} outside 60-220 chars")

    slug = str(meta.get("slug", ""))
    if slug and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        errors.append(f"slug is not kebab-case: {slug!r}")
    if len(slug) > 70:
        errors.append("slug longer than 70 chars")

    # Sources: at least two, distinct domains, https links.
    sources = meta.get("sources") or []
    domains = set()
    for s in sources:
        if not isinstance(s, dict):
            errors.append("sources entry is not a mapping")
            continue
        url = str(s.get("url", ""))
        if not url:
            errors.append("source without url")
            continue
        parsed = urlparse(url)
        if parsed.scheme != "https":
            errors.append(f"source url not https: {url}")
        host = (parsed.hostname or "").removeprefix("www.")
        if host:
            domains.add(host)
    if len(sources) < 2:
        errors.append(f"needs >=2 sources, found {len(sources)}")
    if len(domains) < 2:
        errors.append(f"needs >=2 distinct source domains, found {sorted(domains)}")

    # Body checks
    words = re.findall(r"[A-Za-z0-9']+", body)
    if len(words) < 250:
        errors.append(f"body too short: {len(words)} words (<250)")
    if len(re.findall(r"^##\s+", body, flags=re.M)) < 2:
        errors.append("body needs at least two ## subheadings")

    blob = f"{title}\n{body}".lower()
    for pat in HOLD_PATTERNS:
        if re.search(pat, blob):
            errors.append(f"high-risk auto-publish pattern matched: {pat}")
    for phrase in BANNED_PHRASES:
        if phrase in blob:
            errors.append(f"banned advice/guarantee phrase: {phrase!r}")
    for marker in ["TODO", "TBD", "Lorem ipsum", "[insert", "PLACEHOLDER"]:
        if marker.lower() in blob:
            errors.append(f"unfinished marker present: {marker}")

    # Related clips (optional): external Clip.Cafe/PlayPhrase.me links only.
    # We never download or re-host footage; cards link out to the host.
    clips = meta.get("related_clips") or []
    if clips:
        if not isinstance(clips, list):
            errors.append("related_clips is not a list")
        elif len(clips) > 3:
            errors.append(f"related_clips has {len(clips)} entries (max 3)")
        else:
            allowed_hosts = {"clip.cafe", "www.clip.cafe", "playphrase.me", "www.playphrase.me"}
            for c in clips:
                if not isinstance(c, dict):
                    errors.append("related_clips entry is not a mapping")
                    continue
                if not str(c.get("title", "")).strip():
                    errors.append("related_clips entry without title")
                curl = str(c.get("url", ""))
                parsed = urlparse(curl)
                if parsed.scheme != "https" or (parsed.hostname or "") not in allowed_hosts:
                    errors.append(f"related_clips url must be an https Clip.Cafe/PlayPhrase.me link: {curl[:80]}")

    # Optional official YouTube embed (facade in template; footage stays on YouTube).
    yt_id = str(meta.get("youtube_id", ""))
    if yt_id and not re.fullmatch(r"[A-Za-z0-9_-]{11}", yt_id):
        errors.append(f"youtube_id is not a valid 11-char video id: {yt_id!r}")

    # Featured image must exist locally (licensed photo or original cover).
    img = str(meta.get("featured_image", ""))
    if img.startswith("/"):
        local = os.path.join(ROOT, "static", img.lstrip("/"))
        if not os.path.exists(local):
            errors.append(f"featured image not found in static/: {img}")
    elif img:
        errors.append("featured_image must be a local /images/... path")

    return errors


def _is_static_page(text):
    head = text[:2000]
    return bool(re.search(r'^(type|layout):\s*["\']?(page|search|staticpage)["\']?\s*$', head, flags=re.M))


def collect(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            for dirpath, _, files in os.walk(p):
                # Skip section _index.md files and static trust pages
                # (About, Privacy, ...) — article rules don't apply to them.
                for f in sorted(files):
                    if f.endswith(".md") and f != "_index.md":
                        full = os.path.join(dirpath, f)
                        if _is_static_page(open(full, encoding="utf-8").read()):
                            continue
                        out.append(full)
        elif p.endswith(".md"):
            out.append(p)
    return out


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    files = collect(argv)
    if not files:
        print("No markdown files found.")
        return 2
    failed = 0
    for path in files:
        text = open(path, encoding="utf-8").read()
        errors = validate_text(text, path)
        rel = os.path.relpath(path, ROOT)
        if errors:
            failed += 1
            print(f"FAIL {rel}")
            for e in errors:
                print(f"  - {e}")
        else:
            print(f"PASS {rel}")
    print(f"\n{len(files) - failed}/{len(files)} passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
