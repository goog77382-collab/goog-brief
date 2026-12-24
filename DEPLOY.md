# Goog Brief — live status & remaining setup

## Status right now

- **Live site:** https://www.googbrief.workers.dev/
  (Cloudflare Worker `www` serving Hugo `public/` assets; the previous
  `goog-brief.googbrief.workers.dev` host 301-redirects to `www`. Verified 200s
  on home, sections, articles, search, RSS, sitemap. The Google verification
  meta token is configured in `hugo.toml` and deployed.)
- **GitHub repo:** https://github.com/goog77382-collab/goog-brief — **pushed to `main`.**
  (The token's Contents/Workflows permissions were fixed by the repo owner and
  the push succeeded.) Still to do: revoke/rotate that chat-shared token (Step 1).
- **Daily automation:** code + workflows are ready; they start working once the
  repo is pushed (Step 1) and — for publishing, not just drafting — an LLM key
  secret is added (Step 3).

Everything else (site, build, validators, pipeline) is done and tested locally.

---

## Step 1 — Rotate the chat-shared token (your 2-minute action)

The token pasted in chat has now served its purpose (repo created + pushed).
**Revoke it** in GitHub → Settings → Developer settings → Fine-grained tokens,
and create a fresh short-lived one only if you ever need direct API access —
entered locally, never pasted in chat. (Contents/Workflows write on this repo
is the scope a replacement would need; do not paste it anywhere.)

1. GitHub → **Settings → Developer settings → Fine-grained tokens** → open your token.
2. **Repository access:** make sure `goog-brief` is selected (add it if missing —
   the repo was created after the token, so it likely isn't linked yet).
3. **Repository permissions:** set **Contents: Read and write** and
   **Workflows: Read and write**. (Metadata: Read is automatic.)
4. Save. Then either:
   - tell the agent "token fixed, push now" (the agent re-runs the push with the
     token you already used — it is not stored in the repo or remote URL), or
   - push it yourself from a terminal inside this folder:
     ```bash
     git remote add origin https://github.com/goog77382-collab/goog-brief.git  # if not already set
     git push -u origin main   # enter the token as the HTTPS password when prompted
     ```
5. After the push succeeds, **revoke/rotate that token anyway** — it was shared
   in plaintext chat. GitHub Actions uses its own built-in token for daily
   commits, so nothing breaks. Create a fresh short-lived token only if you
   later need direct API access.

> Note: a remote named `origin` pointing at the repo above may already be set
> locally from the failed push attempt — harmless, no credential embedded.

## Step 2 — Google Search Console (free, required for search visibility)

1. search.google.com/search-console → Add property → **URL prefix** →
   `https://www.googbrief.workers.dev/`
2. Choose **HTML tag** verification; copy the `content` value.
3. In `hugo.toml` set `params.googleVerification = "<value>"`, commit, push
   (or ask the agent). The deploy workflow picks it up automatically once
   Step 4 secrets exist; until then, tell the agent "redeploy" after pushing.
4. Verify, then **Sitemaps → submit `sitemap.xml`**, and use
   **URL Inspection → Request indexing** for the homepage + 2–3 articles.
   (Verification tokens are public — they're printed in the page HTML — so
   sharing that one value is safe.)

## Step 3 — Turn on fully-automatic publishing (free-tier LLM key)

Without this, the daily pipeline runs but **holds drafts** in
`automation/inbox/` instead of publishing (safe by design).

1. Get a free Groq key: console.groq.com → sign up (no card) → **API Keys →
   Create API Key**. Free plan = resetting daily limits, not credits:
   100 req/day + 200K tokens/day per model (see `automation/README.md`
   "Groq free tier"). This site needs ~2 req/day. Never paste the key in
   chat or commit it.
2. GitHub repo → **Settings → Secrets and variables → Actions** → add:
   - `LLM_API_KEY` = your `gsk_...` key
   - `LLM_MODEL` = `openai/gpt-oss-120b` (current Groq free model;
     `llama-3.3-70b-versatile` is Enterprise-only on Groq since 2026-08-16)
   - `LLM_BASE_URL` = `https://api.groq.com/openai/v1`
   - `PEXELS_API_KEY` = optional free key from pexels.com/api (licensed photos
     instead of generated covers)
3. Actions tab → enable workflows → **Daily trends & guarded drafts → Run workflow**
   once to test. Check `automation/last-run.json` in the repo after.
   Locally instead: `cp .env.example .env`, paste the key into `.env`,
   run `python3 automation/test_llm.py` to verify it.

## Step 4 — Auto-deploy on every publish (Cloudflare token)

The live Worker was deployed directly (assets upload). To make future article
publishes go live automatically, `.github/workflows/deploy.yml` is ready and
only needs two secrets:

1. Cloudflare dashboard → **My Profile → API Tokens → Create Token** →
   template **Edit Cloudflare Workers** (includes Workers Scripts + Assets write).
2. Add GitHub secrets: `CLOUDFLARE_API_TOKEN` (the token) and
   `CLOUDFLARE_ACCOUNT_ID` = `b476fade15cb9cf66b62a21dd51814d8`.
3. The deploy workflow then runs on every content push (including the daily
   bot's commits) and publishes via `wrangler deploy` (`wrangler.toml`).

Until these secrets exist, the workflow builds/validates and skips deployment
with a notice — the live site simply stays at the last deployed version.

## Step 5 — Optional polish (free)

- **Analytics:** GA4 property → Measurement ID into `hugo.toml`
  `params.analyticsID` → commit/push.
- **Pinterest:** every article already has a "Pin it" button. To pin
  automatically via the official Pinterest API, create an app at
  developers.pinterest.com, add `PINTEREST_ACCESS_TOKEN` +
  `PINTEREST_BOARD_ID` as GitHub secrets, then use the
  "Pin article to Pinterest" workflow — steps in `automation/README.md`.
- **Newsletter:** the signup box is demo-mode (browser-local, labelled).
  Connect a free provider (e.g. Buttondown) and update the handler comment in
  `assets/js/main.js`.
- **Replace placeholder contact email** `editor@googbrief.in` (in `hugo.toml`
  and `content/contact.md`) with your real inbox.
- **Custom domain later:** buy a domain, attach it to the Worker
  (Cloudflare dashboard → Worker → Settings → Domains & Routes, or Pages),
  set `baseURL` in `hugo.toml` to the new domain, commit/push.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `403 Resource not accessible by personal access token` on push | Token lacks Contents/Workflows write on `goog-brief` — Step 1 |
| Daily workflow publishes nothing | `automation/last-run.json`: usually `LLM_API_KEY` missing → held drafts in `automation/inbox/` |
| Articles in git but site unchanged | Deploy secrets missing (Step 4) — workflow notice says so |
| Search Console can't verify | `googleVerification` committed + deployed, then retry |
| Schedule stopped | GitHub disables cron after 60 days inactive on public repos — visit repo once |
