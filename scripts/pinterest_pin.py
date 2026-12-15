#!/usr/bin/env python3
"""Pin a Goog Brief article to Pinterest via the official Pinterest API v5.

One-time connection setup (never paste tokens in chat):
  1. developers.pinterest.com -> create an app, request access.
  2. Generate a token with scopes: boards:read, pins:write (user_accounts:read optional).
  3. Store it as GitHub repo secret PINTEREST_ACCESS_TOKEN, and the target
     board id as PINTEREST_BOARD_ID (find it with --list-boards below).
     Locally: export PINTEREST_ACCESS_TOKEN=... PINTEREST_BOARD_ID=...

Usage:
    python3 scripts/pinterest_pin.py --slug comments-decoded --dry-run
    python3 scripts/pinterest_pin.py --slug comments-decoded
    python3 scripts/pinterest_pin.py --list-boards
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "automation"))
from validate_articles import parse_frontmatter  # noqa: E402

API = "https://api.pinterest.com/v5"


def base_url():
    text = (ROOT / "hugo.toml").read_text(encoding="utf-8")
    m = re.search(r'^baseURL\s*=\s*"([^"]+)"', text, re.M)
    return (m.group(1) if m else "").rstrip("/")


def find_article(slug):
    hits = sorted((ROOT / "content").rglob(slug + ".md"))
    # Exclude section indexes that might share a name.
    hits = [h for h in hits if h.name != "_index.md"]
    if not hits:
        raise SystemExit(f"Article slug not found under content/: {slug}")
    return hits[0]


def api_request(method, path, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:600]
        raise SystemExit(f"Pinterest API HTTP {e.code}: {detail}")


def build_payload(article_path, board_id):
    meta, _ = parse_frontmatter(article_path.read_text(encoding="utf-8"))
    slug = str(meta.get("slug") or article_path.stem)
    section = article_path.parent.name
    base = base_url()
    image = str(meta.get("featured_image", ""))
    image_url = image if image.startswith("http") else f"{base}{image if image.startswith('/') else '/' + image}"
    payload = {
        "board_id": board_id or "<PINTEREST_BOARD_ID>",
        "title": str(meta.get("title", ""))[:100],
        "description": str(meta.get("description", ""))[:800],
        "link": f"{base}/{section}/{slug}/",
        "media_source": {"source_type": "image_url", "url": image_url},
    }
    alt = str(meta.get("image_alt", "")).strip()
    if alt:
        payload["alt_text"] = alt[:500]
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", help="article slug, e.g. comments-decoded")
    ap.add_argument("--file", help="explicit path to an article .md file")
    ap.add_argument("--dry-run", action="store_true", help="print the pin payload, do not post")
    ap.add_argument("--list-boards", action="store_true", help="list boards (id + name) and exit")
    args = ap.parse_args()

    token = os.environ.get("PINTEREST_ACCESS_TOKEN", "").strip()
    board_id = os.environ.get("PINTEREST_BOARD_ID", "").strip()

    if args.list_boards:
        if not token:
            print("Set PINTEREST_ACCESS_TOKEN first (see DEPLOY.md / automation README).")
            return 2
        resp = api_request("GET", "/boards?page_size=50", token)
        for b in (resp.get("items") or []):
            print(f"{b.get('id')}  {b.get('name')}  {b.get('url', '')}")
        return 0

    if not args.slug and not args.file:
        ap.error("give --slug or --file")

    article = Path(args.file) if args.file else find_article(args.slug)
    payload = build_payload(article, board_id)

    if args.dry_run:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if not token or not board_id:
        print("Missing PINTEREST_ACCESS_TOKEN and/or PINTEREST_BOARD_ID env vars. "
              "Add them as GitHub secrets (never paste tokens in chat). See automation/README.md.")
        return 2

    resp = api_request("POST", "/pins", token, payload)
    pin = resp.get("id") or (resp.get("result") or {}).get("id", "")
    print(f"Pin created: https://www.pinterest.com/pin/{pin}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
