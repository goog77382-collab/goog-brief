#!/usr/bin/env python3
"""Goog Brief daily trend pipeline (stdlib only — runs anywhere, incl. free CI).

What it does, in order:
  1. Fetches direct publisher RSS feeds (TOI, Bollywood Hungama, DNA,
     Koimoi, BBC Cricket) — headlines + links only; we never
     scrape or republish other publications' full articles. Google News
     RSS is deliberately avoided: its links are JS-redirects, not article
     URLs, so they cannot serve as citable sources.
  2. De-duplicates against state, clusters similar headlines, and scores
     each cluster into entertainment / sports / claims-examined.
  3. Holds high-risk clusters (death, arrests, allegations, minors,
     health scares, betting tips...) — they are written to automation/inbox/
     as held drafts and NEVER auto-published.
  4. For eligible clusters (>= config min_publishers distinct outlets):
     drafts an original article with an OpenAI-compatible LLM if
     LLM_API_KEY is configured, otherwise writes a held template draft.
  5. Runs the guardrail validator; only passing articles are written to
     content/<section>/ for the next Hugo deploy. Failures go to inbox/.
  6. Caps output at config.max_articles_per_run and records everything
     in automation/last-run.json.

Environment (all optional):
  LLM_API_KEY (or GROQ_API_KEY), LLM_BASE_URL, LLM_MODEL. A repo-root
  .env file (see .env.example, gitignored) is loaded for local runs and
  never overrides real environment variables / GitHub secrets.
  Groq free-tier defaults when a `gsk_...` key is used:
  LLM_BASE_URL=https://api.groq.com/openai/v1,
  LLM_MODEL=openai/gpt-oss-120b. Otherwise defaults are OpenAI's
  (https://api.openai.com/v1, gpt-4o-mini).
  PEXELS_API_KEY (licensed photos; without it, SVG covers are generated).
"""
import argparse
import hashlib
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTODIR = os.path.join(ROOT, "automation")
sys.path.insert(0, AUTODIR)
sys.path.insert(0, os.path.join(ROOT, "scripts"))


def load_local_env():
    """Load repo-root .env for local runs (stdlib only, no dependencies).

    Real environment variables always win, so GitHub Actions secrets are
    never shadowed by a stray local file. The .env file itself is
    gitignored — see .env.example."""
    path = os.path.join(ROOT, ".env")
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name, value = name.strip(), value.strip().strip('"').strip("'")
        if name and value and name not in os.environ:
            os.environ[name] = value


load_local_env()

from validate_articles import validate_text, parse_frontmatter  # noqa: E402

UA = "GoogBriefBot/1.0 (India trend monitoring; contact via site)"
STOPWORDS = {
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "as", "at", "by", "with", "from", "india", "indian", "new", "after",
    "over", "amid", "says", "say", "said",
}


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def http_get(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get_content_type()


def resolve_link(url):
    """Resolve a Google News redirect URL to the publisher's article URL.

    Source boxes must link the original publisher, not news.google.com
    (which would also collapse every source to one domain). Falls back to
    the original URL on any failure — the validator then simply holds the
    draft, which is the safe outcome.
    """
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ("news.google.com", "www.google.com", "google.com"):
        return url
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA}, method=method)
            with urllib.request.urlopen(req, timeout=15) as resp:
                final = resp.geturl()
                if method == "GET":
                    resp.read(2048)
            fhost = (urllib.parse.urlparse(final).hostname or "").lower()
            if fhost and fhost not in ("news.google.com", "www.google.com", "google.com"):
                return final
        except Exception:
            continue
    return url


def local_tag(tag):
    return tag.rsplit("}", 1)[-1]


def strip_html(text):
    text = html.unescape(text or "")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def _clean_field(text):
    text = re.sub(r"^\s*<!\[CDATA\[(.*)\]\]>\s*$", r"\1", text or "", flags=re.S)
    return html.unescape(html.unescape(text)).strip()


def _parse_items(raw):
    """Return list of field dicts. ET first; regex fallback for feeds whose
    XML contains unescaped entities (seen in the wild)."""
    out = []
    try:
        tree = ET.fromstring(raw)
    except Exception:
        tree = None
    if tree is not None:
        for el in tree.iter():
            if local_tag(el.tag) != "item":
                continue
            fields = {}
            for child in el:
                tag = local_tag(child.tag)
                if tag == "source":
                    fields["source"] = (child.text or "").strip()
                    fields["source_url"] = child.get("url", "")
                elif tag in ("title", "link", "description", "pubDate"):
                    fields[tag] = (child.text or "").strip()
            if fields.get("title") and fields.get("link"):
                out.append(fields)
        if out:
            return out
    text = raw.decode("utf-8", "ignore")
    for block in re.findall(r"<item[^>]*>(.*?)</item>", text, flags=re.S):
        fields = {}
        for tag in ("title", "link", "description", "pubDate"):
            m = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", block, flags=re.S)
            if m:
                fields[tag] = _clean_field(m.group(1))
        m = re.search(r"<source[^>]*url=\"([^\"]+)\"[^>]*>(.*?)</source>", block, flags=re.S)
        if m:
            fields["source_url"], fields["source"] = m.group(1), _clean_field(m.group(2))
        if fields.get("title") and fields.get("link"):
            out.append(fields)
    return out


def fetch_feed(feed):
    items = []
    try:
        raw, _ = http_get(feed["url"])
    except Exception as exc:
        print(f"[feed] FAILED {feed['name']}: {exc}")
        return items
    for fields in _parse_items(raw):
        title = _clean_field(fields.get("title", ""))
        link = _clean_field(fields.get("link", ""))
        if not title or not link:
            continue
        source_name = fields.get("source", "")
        source_url = fields.get("source_url", "")
        # Google News appends " - Publisher" to titles (if such a feed is used).
        if source_name and title.endswith(" - " + source_name):
            title = title[: -(len(source_name) + 3)].strip()
        pub_url = source_url or link
        host = urllib.parse.urlparse(pub_url).hostname or ""
        host = host.removeprefix("www.")
        publisher = source_name or ("BBC" if "bbc." in host else host)
        for suffix, display in (("indiatimes.com", "Times of India"),
                                ("bollywoodhungama.com", "Bollywood Hungama"),
                                ("dnaindia.com", "DNA India"),
                                ("koimoi.com", "Koimoi")):
            if host.endswith(suffix):
                publisher = display
        snippet = strip_html(fields.get("description", ""))[:400]
        must = feed.get("must_contain_any") or []
        if must:
            hay = f"{title} {snippet}".lower()
            if not any(term in hay for term in must):
                continue
        items.append({
            "title": title,
            "link": link,
            "publisher": publisher,
            "domain": host or publisher.lower(),
            "published": fields.get("pubDate", ""),
            "snippet": snippet,
            "feed": feed["name"],
            "feed_hint": feed.get("category_hint", ""),
        })
    print(f"[feed] {feed['name']}: {len(items)} items")
    return items


def is_relevant(item, config):
    """Drop off-topic general news (business, world, crime desks) early."""
    if item.get("feed_hint"):
        return True
    url_low = item["link"].lower()
    if any(seg in url_low for seg in ("/entertainment/", "/sports/", "/bollywood/", "/cricket/", "/television/", "/movies/")):
        return True
    text = item["title"].lower()
    strong_claims = ("fact check", "fact-check", "deepfake", "viral claim", "conspiracy")
    if any(term in text for term in strong_claims):
        return True
    for cat in ("entertainment", "sports"):
        if any(kw in text for kw in config.get("category_keywords", {}).get(cat, [])):
            return True
    return False


def tokens(title):
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in STOPWORDS and len(w) > 2}


def cluster_items(items, threshold):
    parent = list(range(len(items)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    toks = [tokens(i["title"]) for i in items]
    # IDF weights: distinctive words (film/team/person names) count far more
    # than generic words ("box", "office", "day") that would otherwise glue
    # every entertainment headline into one mega-cluster.
    df = {}
    for t in toks:
        for w in t:
            df[w] = df.get(w, 0) + 1
    n_docs = max(len(items), 1)
    idf = {w: math.log((n_docs + 1) / (c + 1)) + 1.0 for w, c in df.items()}

    def wjaccard(a, b):
        inter = sum(idf.get(w, 1.0) for w in (a & b))
        unionw = sum(idf.get(w, 1.0) for w in (a | b))
        return inter / unionw if unionw else 0.0

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if not toks[i] or not toks[j]:
                continue
            if wjaccard(toks[i], toks[j]) >= threshold:
                union(i, j)
    groups = {}
    for idx, item in enumerate(items):
        groups.setdefault(find(idx), []).append(item)
    return list(groups.values())


def _jaccard(a, b):
    return len(a & b) / len(a | b) if (a | b) else 0.0


def order_cluster(cluster):
    """Order by closeness to the medoid headline (the most typical story)."""
    if len(cluster) <= 2:
        return list(cluster)
    toks = [tokens(i["title"]) for i in cluster]
    medoid = max(range(len(cluster)), key=lambda i: sum(_jaccard(toks[i], toks[j]) for j in range(len(cluster))))
    order = sorted(range(len(cluster)), key=lambda i: -_jaccard(toks[medoid], toks[i]))
    return [cluster[i] for i in order]


def pick_sources(ordered_cluster, max_items=5):
    """Prefer distinct publisher domains, then fill remaining slots."""
    chosen, seen_domains = [], set()
    for item in ordered_cluster:
        if item["domain"] not in seen_domains:
            chosen.append(item)
            seen_domains.add(item["domain"])
        if len(chosen) >= max_items:
            return chosen
    for item in ordered_cluster:
        if item not in chosen:
            chosen.append(item)
        if len(chosen) >= max_items:
            break
    return chosen[:max_items]


def classify(cluster, config):
    text = " ".join(i["title"].lower() for i in cluster)
    scores = {}
    for cat, keywords in config.get("category_keywords", {}).items():
        scores[cat] = sum(3 if kw in text else 0 for kw in keywords)
    # Strong claim signals win the Claims Examined column.
    claim_hits = [k for k in config.get("category_keywords", {}).get("claims-examined", []) if k in text]
    if claim_hits:
        scores["claims-examined"] = scores.get("claims-examined", 0) + 6
    best = max(scores, key=lambda c: scores[c]) if scores else "entertainment"
    return best if scores.get(best, 0) > 0 else "entertainment"


def is_held(cluster, config):
    terms = [t.lower() for t in config.get("hold_title_terms", [])]
    for item in cluster:
        low = item["title"].lower()
        for term in terms:
            if term in low:
                return True, term
    return False, ""


def fingerprint(cluster):
    titles = sorted(" ".join(i["title"].lower().split()) for i in cluster)
    return hashlib.sha256("|".join(titles).encode("utf-8")).hexdigest()[:16]


def slugify(title, max_len=60):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    words, out = slug.split("-"), []
    for w in words:
        if len("-".join(out + [w])) > max_len:
            break
        out.append(w)
    return "-".join(out) or "trend-brief"


def unique_slug(slug, section, taken):
    base = slug
    n = 2
    while slug in taken or os.path.exists(os.path.join(ROOT, "content", section, slug + ".md")):
        slug = f"{base}-{n}"
        n += 1
    return slug


def representative(cluster):
    # Longest informative title, original-cased, capped for headline use.
    return max(cluster, key=lambda i: min(len(i["title"]), 130))["title"]


def llm_draft(cluster, category, config):
    # GROQ_API_KEY is accepted as an alias for LLM_API_KEY. Empty env vars
    # (e.g. unset GitHub secrets expand to "") must fall back to defaults,
    # and a `gsk_...` Groq key auto-selects Groq's base URL + free model —
    # so setting only the key is enough locally and in GitHub Actions.
    # Note: llama-3.3-70b-versatile is no longer on Groq free/Developer
    # plans (Enterprise only since 2026-08-16); gpt-oss-120b is the
    # current free replacement.
    key = (os.environ.get("LLM_API_KEY") or os.environ.get("GROQ_API_KEY") or "").strip()
    if not key or "replace_with" in key:  # placeholder copied from .env.example
        return None, "LLM_API_KEY not set (held template draft written instead)"
    groq_key = key.startswith("gsk_") or bool((os.environ.get("GROQ_API_KEY") or "").strip())
    base = (os.environ.get("LLM_BASE_URL") or "").strip().rstrip("/") or (
        "https://api.groq.com/openai/v1" if groq_key else "https://api.openai.com/v1")
    is_groq = "groq.com" in base
    model = (os.environ.get("LLM_MODEL") or os.environ.get("GROQ_MODEL") or "").strip() or (
        "openai/gpt-oss-120b" if is_groq else "gpt-4o-mini")
    label = config.get("category_labels", {}).get(category, category)
    sources_brief = []
    for n, item in enumerate(cluster, 1):
        sources_brief.append({
            "n": n, "headline": item["title"], "publisher": item["publisher"],
            "published": item["published"], "url": item["link"],
            "snippet": item["snippet"],
        })
    system = (
        "You write for Goog Brief, an India entertainment/sports explainer site. "
        "Write ONLY from the provided headlines/snippets. Never invent facts, quotes, "
        "numbers, dates or names that are not in the inputs. Never treat a rumour as "
        "fact. Never reproduce source text. Output strict JSON only."
    )
    if category == "claims-examined":
        task = (
            "Write a claim-check article. Frame the circulating claim as a claim, "
            "state what the provided sources actually confirm and what remains "
            "unverified, and end with how a reader can check such claims. "
            "The 'verdict' field must start with 'What is verified:' and clearly "
            "separate verified from unverified; if the inputs do not verify the "
            "claim, say so plainly."
        )
    else:
        task = (
            "Write a clear explainer/trend article: what is happening, why people "
            "in India are talking about it, and what is still unclear. "
            "The 'verdict' field is a 1-2 sentence short answer."
        )
    user = (
        f"Section: {label}. {task}\n"
        "Requirements: 550-750 words; 3-5 markdown ## subheadings; title 40-110 chars, "
        "accurate, no [clickbait] and no claims beyond the inputs; description 90-170 "
        "chars; cite sources in the body as [1], [2] matching the numbered sources; "
        "tags: 3-5 short India-relevant tags; article_type one of Explainer/Analysis/Claim Check; "
        "clip_queries: up to 2 exact dialogue/scene search phrases ONLY if the article discusses a "
        "specific scene, dialogue or film moment (empty list otherwise; never invent a quote attribution).\n"
        f"Sources:\n{json.dumps(sources_brief, indent=2, ensure_ascii=False)}\n"
        'Return JSON: {"title":..., "description":..., "body":..., "tags":[...], '
        '"article_type":..., "verdict":..., "clip_queries":[...]}'
    )
    # Groq's free gpt-oss / qwen3 models are reasoning models: reasoning
    # tokens count toward the completion budget, system prompts are
    # discouraged (fold instructions into the user message), and low
    # reasoning effort + hidden reasoning keeps the JSON reply clean and
    # well inside the free 8K tokens/minute limit.
    is_reasoning = is_groq and (
        model.startswith("openai/gpt-oss") or model.startswith("qwen/qwen3"))
    if is_reasoning:
        messages = [{"role": "user", "content": system + "\n\n" + user}]
        limits = {"max_completion_tokens": 3500, "reasoning_effort": "low",
                  "reasoning_format": "hidden"}
    else:
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        limits = {"max_tokens": 2200}
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": 0.3,
        **limits,
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions", data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "User-Agent": UA},
        method="POST",
    )
    content = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.load(resp)
            content = data["choices"][0]["message"]["content"]
            break
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read()[:300].decode("utf-8", "ignore").strip()
            except Exception:
                pass
            if exc.code == 429 and attempt == 0:
                try:
                    wait = int(float(exc.headers.get("Retry-After") or 5))
                except (TypeError, ValueError):
                    wait = 5
                time.sleep(min(max(wait, 1), 30))
                continue
            return None, f"LLM call failed: HTTP {exc.code} {detail}".strip()
        except Exception as exc:
            return None, f"LLM call failed: {exc}"
    if content is None:
        return None, "LLM call failed: HTTP 429 (rate limited, retry window passed)"
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        return None, "LLM returned no JSON object"
    try:
        parsed = json.loads(content[start:end + 1])
    except Exception as exc:
        return None, f"LLM JSON parse failed: {exc}"
    for field in ["title", "description", "body"]:
        if not str(parsed.get(field, "")).strip():
            return None, f"LLM JSON missing field: {field}"
    return parsed, "ok"


def try_pexels(slug, category):
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return None
    queries = {
        "entertainment": "indian cinema film",
        "sports": "cricket stadium",
        "claims-examined": "news verification fact check",
    }
    query = queries.get(category, "india news")
    url = "https://api.pexels.com/v1/search?" + urllib.parse.urlencode(
        {"query": query, "per_page": 1, "orientation": "landscape", "size": "large"})
    try:
        raw, _ = http_get(url, headers={"Authorization": key})
        photo = json.loads(raw)["photos"][0]
        src = photo["src"]["landscape"] or photo["src"]["large"]
        data, _ = http_get(src)
        if len(data) > 6 * 1024 * 1024:
            return None
        out = os.path.join(ROOT, "static", "images", "photos", slug + ".jpg")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(data)
        credit = f"Photo by {photo.get('photographer', 'Pexels')} via Pexels (Pexels Licence)"
        return f"/images/photos/{slug}.jpg", credit
    except Exception as exc:
        print(f"[image] Pexels failed for {slug}: {exc}")
        return None


def make_cover_image(slug, category, headline):
    from generate_covers import make_cover
    try:
        from zoneinfo import ZoneInfo
    except Exception:
        ZoneInfo = None
    label = {"entertainment": "ENTERTAINMENT", "sports": "SPORTS · CRICKET",
             "claims-examined": "CLAIM CHECK"}.get(category, "GOOG BRIEF")
    out = os.path.join(ROOT, "static", "images", "covers", slug + ".svg")
    make_cover(out, slug, category, label, headline)
    return f"/images/covers/{slug}.svg", "Original cover art by Goog Brief"


def related_links(section, tags):
    links = []
    section_dir = os.path.join(ROOT, "content", section)
    if not os.path.isdir(section_dir):
        return links
    wanted = {str(t).lower() for t in tags}
    for fname in sorted(os.listdir(section_dir)):
        if not fname.endswith(".md") or fname == "_index.md":
            continue
        try:
            meta, _ = parse_frontmatter(open(os.path.join(section_dir, fname), encoding="utf-8").read())
        except Exception:
            continue
        have = {str(t).lower() for t in (meta.get("tags") or [])}
        if wanted & have and meta.get("slug") and meta.get("title"):
            links.append((str(meta["title"]), f"/{section}/{meta['slug']}/"))
        if len(links) >= 2:
            break
    return links


def build_frontmatter(title, description, slug, category, label, tags, article_type,
                      verdict, sources, image_path, image_credit, now_iso, draft=False,
                      related_clips=None):
    fm = {
        "title": title, "slug": slug, "description": description,
        "date": now_iso, "lastmod": now_iso,
        "categories": [label],
        "tags": tags,
        "article_type": article_type,
        "featured_image": image_path,
        "image_alt": title,
        "image_credit": image_credit,
        "draft": "true" if draft else "false",
        "auto_generated": "true" if not draft else "false",
        "sources_reviewed": str(len(sources)),
    }
    if verdict:
        fm["verdict"] = verdict
    lines = ["---"]
    for key, val in fm.items():
        if isinstance(val, list):
            lines.append(f"{key}: {json.dumps(val, ensure_ascii=True)}")
        elif val in ("true", "false"):
            lines.append(f"{key}: {val}")
        else:
            lines.append(f"{key}: {json.dumps(str(val), ensure_ascii=True)}")
    lines.append("sources:")
    for s in sources:
        lines.append(f"  - title: {json.dumps(s['title'], ensure_ascii=True)}")
        lines.append(f"    url: {json.dumps(s['url'], ensure_ascii=True)}")
        lines.append(f"    publisher: {json.dumps(s['publisher'], ensure_ascii=True)}")
    if related_clips:
        lines.append("related_clips:")
        for c in related_clips:
            lines.append(f"  - title: {json.dumps(c['title'], ensure_ascii=True)}")
            if c.get("movie"):
                lines.append(f"    movie: {json.dumps(c['movie'], ensure_ascii=True)}")
            lines.append(f"    source: {json.dumps(c.get('source', 'Clip.Cafe'), ensure_ascii=True)}")
            lines.append(f"    url: {json.dumps(c['url'], ensure_ascii=True)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def held_draft_body(cluster, reason, category):
    lines = [
        f"<!-- HELD — not published. Reason: {reason} -->",
        "",
        "## What is circulating",
        "TODO: summarise the circulating claim/story in our own words, labelled as unverified until confirmed.",
        "",
    ]
    if category == "claims-examined":
        lines += [
            "## What sources actually confirm",
            "TODO: list only facts supported by the linked credible sources below.",
            "",
            "## What is not verified",
            "TODO: state clearly what remains unproven.",
            "",
        ]
    lines += [
        "## Source headlines gathered",
        "",
    ]
    for item in cluster:
        lines.append(f"- [{item['title']}]({item['link']}) — {item['publisher']}")
    lines += [
        "",
        "## Next step",
        "TODO: draft 550+ original words from these sources only, then run automation/validate_articles.py before any publish decision.",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--config", default=os.path.join(AUTODIR, "config.json"))
    ap.add_argument("--state", default=os.path.join(AUTODIR, "state.json"))
    args = ap.parse_args()

    config = load_json(args.config, {})
    state = load_json(args.state, {"seen_links": [], "processed_clusters": {}, "published_slugs": []})
    limit = args.limit if args.limit is not None else int(config.get("max_articles_per_run", 2))
    seen_links = set(state.get("seen_links", []))
    processed = state.get("processed_clusters", {})
    taken = set(state.get("published_slugs", []))

    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(config.get("timezone", "Asia/Kolkata"))
    except Exception:
        tz = timezone.utc
    now = datetime.now(tz)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%S+05:30") if str(tz) == "Asia/Kolkata" else now.isoformat()

    all_items = []
    for feed in config.get("feeds", []):
        all_items.extend(fetch_feed(feed))
    relevant = [i for i in all_items if is_relevant(i, config)]
    fresh = [i for i in relevant if i["link"] not in seen_links]
    print(f"[pipeline] {len(all_items)} fetched, {len(relevant)} relevant, {len(fresh)} unseen")

    clusters = cluster_items(fresh, float(config.get("cluster_similarity", 0.3))) if fresh else []
    report = {"run_at": now_iso, "dry_run": args.dry_run, "fetched": len(all_items),
              "unseen": len(fresh), "clusters": len(clusters), "actions": []}

    def cluster_rank(c):
        domains = {i["domain"] for i in c}
        return (-len(domains), -len(c))

    clusters.sort(key=cluster_rank)
    published = 0
    attempts = 0
    max_attempts = limit + 2
    held_done = 0
    acted_links = set()

    for cluster in clusters:
        fp = fingerprint(cluster)
        if fp in processed:
            continue
        category = classify(cluster, config)
        label = config.get("category_labels", {}).get(category, category)
        held, term = is_held(cluster, config)
        domains = {i["domain"] for i in cluster}
        min_pub = int(config.get("min_publishers", 2))
        ordered = order_cluster(cluster)
        core = ordered[:8]
        draft_items = []
        for _item in pick_sources(core, 5):
            _entry = dict(_item)
            _entry["link"] = resolve_link(_item["link"])
            draft_items.append(_entry)
        headline = representative(draft_items or ordered)
        act = {"fingerprint": fp, "section": category, "headline": headline,
               "items": len(cluster), "publishers": sorted(domains)}

        if held:
            act["action"] = "held_high_risk"
            act["detail"] = f"hold term in headline: {term}"
            if held_done < 3 and not args.dry_run:
                slug = unique_slug(slugify(headline), category, taken)
                sources = [{"title": i["title"], "url": i["link"], "publisher": i["publisher"]} for i in draft_items]
                body = held_draft_body(core, act["detail"], category)
                text = build_frontmatter(headline, f"Held trend brief: {headline}"[:170], slug, category, label,
                                         ["India", category.replace("-", " ")], "Trend Brief", "",
                                         sources, "/images/logo.svg", "", now_iso, draft=True) + "\n" + body
                inbox = os.path.join(AUTODIR, "inbox", now.strftime("%Y-%m-%d") + "-" + slug + ".md")
                with open(inbox, "w", encoding="utf-8") as fh:
                    fh.write(text)
                act["inbox_file"] = os.path.relpath(inbox, ROOT)
                held_done += 1
            report["actions"].append(act)
            acted_links.update(i["link"] for i in cluster)
            if not args.dry_run:
                processed[fp] = {"at": now_iso, "action": act["action"]}
            continue

        if len(domains) < min_pub:
            act["action"] = "skipped_single_source"
            report["actions"].append(act)
            acted_links.update(i["link"] for i in cluster)
            if not args.dry_run:
                processed[fp] = {"at": now_iso, "action": act["action"]}
            continue

        if published >= limit or attempts >= max_attempts:
            act["action"] = "deferred_over_limit"
            report["actions"].append(act)
            continue

        slug = unique_slug(slugify(headline), category, taken)
        sources = [{"title": i["title"], "url": i["link"], "publisher": i["publisher"]} for i in draft_items]

        if args.dry_run:
            act["action"] = "would_draft"
            act["slug"] = slug
            report["actions"].append(act)
            published += 1
            continue

        attempts += 1
        drafted, detail = llm_draft(draft_items, category, config)
        photo = try_pexels(slug, category)
        if photo:
            image_path, image_credit = photo
        else:
            image_path, image_credit = make_cover_image(slug, category, headline)

        if not drafted:
            act["action"] = "held_needs_draft"
            act["detail"] = detail
            body = held_draft_body(core, detail, category)
            text = build_frontmatter(headline, f"Trend brief awaiting draft: {headline}"[:170], slug, category, label,
                                     ["India"], "Trend Brief", "", sources, image_path, image_credit, now_iso, draft=True) + "\n" + body
            inbox = os.path.join(AUTODIR, "inbox", now.strftime("%Y-%m-%d") + "-" + slug + ".md")
            with open(inbox, "w", encoding="utf-8") as fh:
                fh.write(text)
            act["inbox_file"] = os.path.relpath(inbox, ROOT)
            report["actions"].append(act)
            acted_links.update(i["link"] for i in cluster)
            processed[fp] = {"at": now_iso, "action": act["action"], "slug": slug}
            continue

        tags = [str(t).strip() for t in drafted.get("tags", []) if str(t).strip()]
        for extra in ("India", label):
            if extra not in tags:
                tags.append(extra)
        body = str(drafted["body"]).strip() + "\n"
        # Related scene clips: external links only (Clip.Cafe / PlayPhrase.me
        # search pages built from phrases the article actually discusses).
        # Footage stays on the hosts' sites — never downloaded or re-hosted.
        related_clips = []
        clip_templates = config.get("clip_search", {}) or {}
        clip_queries = [str(q).strip() for q in (drafted.get("clip_queries") or []) if str(q).strip()][:2]
        for idx, cq in enumerate(clip_queries):
            enc = urllib.parse.quote_plus(cq[:120])
            if clip_templates.get("clipcafe"):
                related_clips.append({"title": cq[:120], "source": "Clip.Cafe",
                                      "url": clip_templates["clipcafe"].format(q=enc)})
            if idx == 0 and clip_templates.get("playphrase"):
                related_clips.append({"title": cq[:120], "source": "PlayPhrase.me",
                                      "url": clip_templates["playphrase"].format(q=enc)})
            if len(related_clips) >= 3:
                break
        rel_links = related_links(category, tags)
        if rel_links:
            body += "\n## Related reading on Goog Brief\n\n" + "".join(
                f"- [{t}]({u})\n" for t, u in rel_links)
        text = build_frontmatter(
            str(drafted["title"]).strip(), str(drafted["description"]).strip(), slug, category, label,
            tags[:6], str(drafted.get("article_type", "Explainer")).strip(),
            str(drafted.get("verdict", "")).strip(), sources, image_path,
            image_credit, now_iso, draft=False, related_clips=related_clips) + "\n" + body

        errors = validate_text(text)
        if errors:
            act["action"] = "held_validation_failed"
            act["detail"] = errors
            inbox = os.path.join(AUTODIR, "inbox", now.strftime("%Y-%m-%d") + "-" + slug + ".md")
            with open(inbox, "w", encoding="utf-8") as fh:
                fh.write(text)
            act["inbox_file"] = os.path.relpath(inbox, ROOT)
            report["actions"].append(act)
            acted_links.update(i["link"] for i in cluster)
            processed[fp] = {"at": now_iso, "action": act["action"], "slug": slug, "errors": errors}
            continue

        out_path = os.path.join(ROOT, "content", category, slug + ".md")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
        taken.add(slug)
        state.setdefault("published_slugs", []).append(slug)
        act["action"] = "published"
        act["slug"] = slug
        act["path"] = os.path.relpath(out_path, ROOT)
        report["actions"].append(act)
        acted_links.update(i["link"] for i in cluster)
        processed[fp] = {"at": now_iso, "action": "published", "slug": slug}
        published += 1

    # Mark links seen only for clusters we acted on. Deferred clusters stay
    # unseen so tomorrow's run can still pick them up inside the feed window.
    if not args.dry_run:
        new_seen = list(state.get("seen_links", []))
        seen_set = set(new_seen)
        for item in all_items:
            if item["link"] in acted_links and item["link"] not in seen_set:
                new_seen.append(item["link"])
                seen_set.add(item["link"])
        state["seen_links"] = new_seen[-3000:]
        state["processed_clusters"] = processed
        save_json(args.state, state)
        save_json(os.path.join(AUTODIR, "last-run.json"), report)

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"[pipeline] done: published={report.get('published', published)} actions={len(report['actions'])} dry={args.dry_run}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
