# Deploy Goog Brief — free subdomain to live site

Everything here is free-tier. You need two accounts (sign-up needs your own
email/password, so these steps are yours — everything technical is prepared).

## Step 1 — Put the code on GitHub (free)

1. Create a free account at github.com if you don't have one.
2. Create a new **public** repository named `goog-brief` (empty, no README).
3. Push this project (run inside the `goog-brief` folder):

```bash
git init
git add .
git commit -m "Goog Brief: India entertainment, sports & claims site"
git branch -M main
git remote add origin https://github.com/<your-username>/goog-brief.git
git push -u origin main
```

(If this folder was handed to you already initialised with a first commit,
skip `git init/add/commit` and just add the remote + push.)

## Step 2 — Go live on Cloudflare Pages (free `*.pages.dev` subdomain)

1. Create a free account at cloudflare.com → **Workers & Pages → Create → Pages → Connect to Git**.
2. Select the `goog-brief` repo. Production branch: `main`.
3. Build settings:
   - **Build command:** `curl -sL https://github.com/gohugoio/hugo/releases/download/v0.172.3/hugo_0.172.3_linux-amd64.tar.gz | tar -xzf - hugo && ./hugo --gc --minify`
   - **Build output directory:** `public`
4. Deploy. You get a URL like `https://goog-brief.pages.dev` (yours may differ).

> **Netlify alternative:** import the same repo; `netlify.toml` in this project
> already carries the build command. If you use Netlify, change `baseURL` in
> `hugo.toml` to your Netlify URL first (see Step 3).

The site redeploys automatically on every push to `main` — including articles
published by the daily automation.

## Step 3 — Point the site config at your real URL

In `hugo.toml`, set:

```toml
baseURL = "https://<your-actual-subdomain>/"
```

Commit and push. This fixes canonical links, Open Graph URLs, sitemap and
structured data to your real domain. (The shipped default is
`https://goog-brief.pages.dev/`.)

Also replace the placeholder contact email: search the repo for
`editor@googbrief.in` (in `hugo.toml` and `content/contact.md`) and put your
real inbox there before sharing the site publicly.

## Step 4 — Google Search Console (free, required for search visibility)

1. Go to search.google.com/search-console → Add property → **URL prefix** →
   enter your full site URL (e.g. `https://goog-brief.pages.dev/`).
2. Choose the **HTML tag** verification method and copy the `content` value.
3. In `hugo.toml` set `params.googleVerification = "<that value>"`, commit, push.
4. Back in Search Console, click **Verify**.
5. Left menu **Sitemaps** → submit `sitemap.xml`.
6. **URL Inspection**: inspect the homepage and 2–3 articles → **Request indexing**.
   New pages typically appear in search over days–weeks; the sitemap keeps
   Google updated automatically afterwards.
7. Come back weekly: **Performance** shows what people searched to find you —
   that's your topic roadmap.

## Step 5 — Switch on guarded daily automation (optional but recommended)

The pipeline needs two free-tier keys to publish fully automatically.
Without them it still runs daily but **holds drafts in `automation/inbox/`**
instead of publishing — which is the safe failure mode.

1. **LLM key (for drafting):** sign up for any free tier offering an
   OpenAI-compatible API (e.g. Groq, Google AI Studio/Gemini, OpenRouter free
   models) and copy your API key + the model name you picked.
2. In GitHub: repo **Settings → Secrets and variables → Actions → New repository secret**:
   - `LLM_API_KEY` = your key
   - `LLM_MODEL` = e.g. `llama-3.3-70b-versatile`, `gemini-2.0-flash`, or `gpt-4o-mini`
     (must match your provider)
   - `LLM_BASE_URL` = your provider's base URL (only if not OpenAI:
     Groq `https://api.groq.com/openai/v1`, OpenRouter `https://openrouter.ai/api/v1`)
   - `PEXELS_API_KEY` = free key from pexels.com/api (optional; enables licensed
     photos instead of generated cover art)
3. Repo **Actions** tab → enable workflows if prompted → open
   **Daily trends & guarded drafts** → **Run workflow** to test once.
   Check `automation/last-run.json` after the run: `published` actions will
   appear as new articles on the site within a minute of the commit.
4. Schedule note: GitHub runs the cron at 07:00 IST but may delay it slightly;
   schedules only run from the default branch (`main`).

## Step 6 — Optional polish (free)

- **Analytics:** create a GA4 property (analytics.google.com), put its
  Measurement ID in `hugo.toml` → `params.analyticsID`, commit/push.
- **Newsletter:** the signup box is currently demo-mode (stores emails only in
  the visitor's browser, clearly labelled). Connect a free provider
  (e.g. Buttondown free tier) and update the form handler in
  `assets/js/main.js` to post to it — instructions are in that file's comment.
- **Custom domain (later, when traffic justifies it):** buy a domain, add it
  in Cloudflare Pages → Custom domains, set `baseURL` to it, commit/push,
  then add the domain as a property in Search Console and resubmit the
  sitemap. Article URLs stay identical, so nothing is lost.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Pages show wrong canonical/OG URL | `baseURL` in `hugo.toml` ≠ your live URL — fix and redeploy |
| Search Console can't verify | Confirm `googleVerification` token committed, wait for deploy, retry |
| Daily workflow publishes nothing | Check `automation/last-run.json` → usually `LLM_API_KEY` missing (held drafts in `automation/inbox/`) |
| Workflow schedule stopped | GitHub disables cron on repos inactive 60 days — open the repo once; or the default branch isn't `main` |
| Build fails on Pages | Use the exact build command from Step 2; output dir must be `public` |
