# Automation — guarded trend pipeline

Daily flow (GitHub Actions `daily-trends.yml`, 07:00 IST, or run locally):

```
RSS feeds ──► relevance filter ──► dedupe (state.json) ──► IDF-cluster headlines
                                                              │
              ┌───────────────────────────────────────────────┤
              ▼                                               ▼
   high-risk / single-source                         ≥2 publishers?
              │                                               │
              ▼                                    LLM draft (if key set)
   automation/inbox/ (held,                        else held template draft
   never published)                                        │
                                                          ▼
                                              validate_articles.py ──fail──► inbox/
                                                          │ pass
                                                          ▼
                                            content/<section>/<slug>.md
                                            (deploy rebuilds site automatically)
```

## Files

| File | Role |
|---|---|
| `fetch_trends.py` | The pipeline. Stdlib only — no `pip install` anywhere. |
| `validate_articles.py` | Guardrails. Run on any article file/dir before publish. |
| `config.json` | Feeds, keywords, hold terms, per-run cap (`max_articles_per_run: 2`). |
| `state.json` | De-duplication memory (seen links, processed clusters, published slugs). Committed back by CI. |
| `inbox/` | Held drafts: high-risk topics, missing-LLM templates, validation failures. Reviewed by a human/agent later; Hugo never builds this folder. |
| `last-run.json` | Latest run report (counts, actions, failure reasons). |

## Guardrails (non-negotiable)

- **≥2 distinct publisher domains** whose headlines agree on the story.
- **High-risk headlines are held**: death/injury, arrests, allegations against
  named people, minors, health diagnoses, betting tips, election results.
  See `hold_title_terms` in `config.json` and `HOLD_PATTERNS` in the validator.
- **Sources are linked, never copied**: inputs are headlines + short RSS
  snippets only; output must be original wording citing `[1] [2]…`.
- **Validator gates every publish**: metadata complete, ≥250 words
  (the draft prompt targets 550–750), ≥2 subheadings, https sources on ≥2 domains,
  local image exists (licensed photo or generated cover), no TODOs, no
  guarantee/advice language, slug/title/description length limits.
- **Related clips (links only):** if the draft discusses a specific scene/dialogue, it may return up to 2 `clip_queries`; the pipeline turns them into Clip.Cafe / PlayPhrase.me **search links** (max 3 cards). Footage is never downloaded or re-hosted, and the validator only allows those two hosts.
- **Claims Examined** gets a stricter prompt: claims framed as claims,
  verified vs unverified separated, verdict starts "What is verified:".
- **Attempts are capped** (`limit + 2`) so a misconfiguration can't flood
  the inbox or the site in one run. Deferred clusters stay unseen and can
  be picked up tomorrow inside the feed window.

## Feeds note

Direct publisher RSS only (TOI, Bollywood Hungama, DNA, Koimoi, BBC Cricket —
all verified working). Google News RSS was tested and dropped: its links are
JavaScript redirect interstitials (`news.google.com/rss/articles/...`), not
citable article URLs, so a sources box built from them would point at Google
instead of the original reporting. `resolve_link()` remains as a safety net
if a redirect-style feed is ever re-added (it follows HTTP redirects and
keeps the original URL — and thus a held draft — if resolution fails).

## Environment variables (GitHub secrets)

| Variable | Required | Purpose |
|---|---|---|
| `LLM_API_KEY` (alias `GROQ_API_KEY`) | for auto-publishing | Any OpenAI-compatible provider key. Without it: held template drafts. A Groq `gsk_...` key auto-selects the Groq base URL + free model below, so the key alone is enough. |
| `LLM_BASE_URL` | only if not OpenAI | Groq: `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | if using a non-OpenAI provider | Groq free: `openai/gpt-oss-120b` (default for Groq keys), also `openai/gpt-oss-20b`, `qwen/qwen3.8-27b` |
| `PEXELS_API_KEY` | optional | Licensed photos via Pexels; otherwise generated SVG covers. |

### Groq free tier (recommended, no card)

Groq has no "credits" balance on the free plan — it is **daily rate limits
that reset**, per model, per organization (official docs, checked
2026-12-24; your exact numbers: console.groq.com → Settings → Limits):

| Limit | Free per chat model |
|---|---|
| Requests | 10/min, 100/day |
| Tokens | 8K/min, 200K/day |

This pipeline uses ~1 request (~3K tokens) per article, capped at
2 articles/day — roughly **2 requests / 6K tokens per day, ~3% of the free
allowance**. Even 10× that fits comfortably. Notes:

- `llama-3.3-70b-versatile` / `llama-3.1-8b-instant` left Groq's free and
  Developer plans on 2026-08-16 (Enterprise only) — use `openai/gpt-oss-120b`.
  The pipeline sends `reasoning_effort: low` + `reasoning_format: hidden`
  for Groq reasoning models so replies stay clean JSON within 8K tokens/min.
- Limits are per model, so `openai/gpt-oss-20b` / `qwen/qwen3.8-27b` are
  separate buckets you can point `LLM_MODEL` at later.
- Need more than the free limits? Groq's Developer plan is pay-as-you-go
  per token with much higher limits (set a spend limit in the console) —
  not multiple free accounts, which risks the accounts being banned.

Setup (2 minutes, key never goes in chat or git):

1. console.groq.com → sign up free (Google/GitHub, no card) → **API Keys →
   Create API Key** → copy the `gsk_...` key once.
2. **GitHub Actions:** repo → Settings → Secrets and variables → Actions → add
   `LLM_API_KEY` = the key, `LLM_BASE_URL` = `https://api.groq.com/openai/v1`,
   `LLM_MODEL` = `openai/gpt-oss-120b`. Then Actions → **Daily trends &
   guarded drafts → Run workflow** to test; check `automation/last-run.json`.
3. **Locally:** `cp .env.example .env`, paste the key into `.env` (gitignored),
   then `python3 automation/test_llm.py` (one tiny request; prints remaining
   rate-limit headers) and `python3 automation/fetch_trends.py`.

## Run locally

```bash
cp .env.example .env                            # local only; paste your Groq key into .env
python3 automation/test_llm.py                  # verify key + see remaining free limits
python3 automation/fetch_trends.py --dry-run   # cluster report, writes nothing
python3 automation/fetch_trends.py             # real run (needs LLM_API_KEY to publish)
python3 automation/validate_articles.py content/entertainment/my-post.md
```

## Pinterest (official API pinning)

Articles already carry a **Pin it** share button (official Pinterest share
URL with the article's hero image as `media=`), so readers can pin today with
no setup. To pin *from* the automation/server side via the official
Pinterest API v5 (`scripts/pinterest_pin.py`):

1. developers.pinterest.com → create an app for your account and request access.
2. Generate a token with scopes `boards:read` + `pins:write`
   (never paste tokens in chat).
3. Store as GitHub repo secrets: `PINTEREST_ACCESS_TOKEN`, and `PINTEREST_BOARD_ID`
   (find it via `python3 scripts/pinterest_pin.py --list-boards` with the token in env).
4. Run **Actions → Pin article to Pinterest** with an article slug
   (dry-run first), or locally:
   `PINTEREST_ACCESS_TOKEN=... PINTEREST_BOARD_ID=... python3 scripts/pinterest_pin.py --slug comments-decoded`
5. Optional domain verification: Pinterest Settings → Claim → paste the token
   into `params.pinterestVerification` in `hugo.toml` (public meta tag).

Until the secrets exist the workflow skips with a notice, and the on-site
Pin buttons keep working regardless.

Homepage embeds: create a board named "Goog Brief" in the Pinterest app and
set `params.pinterestBoardUrl` in `hugo.toml` to its public board URL — the
official Pinterest board widget (assets.pinterest.com/js/pinit.js) then
renders on the homepage. We never scrape or re-host Pinterest images; the
homepage "Visual feed" masonry uses our own licensed/generated imagery with
per-pin Pin-it saves.

## Kill switch

Repo → Actions → **Daily trends & guarded drafts** → ⋯ → **Disable workflow**.
Held drafts in `inbox/` can be promoted manually after editing: fix the TODOs,
move the file to `content/<section>/`, set `draft: false`, then run the
validator and push.
