# Gen Z Voice — comment-listening findings

_Source: public YouTube comments retrieved with yt-dlp (the Agent-Reach YouTube
engine) on 2026-12-15. Bluesky public API and Reddit both returned 403 from the
collection VM that day, so this sample is YouTube-only. No usernames stored;
analysis is aggregate. This file tells the drafting pipeline how Indian Gen Z
audiences actually write in comments, so articles sound native instead of
corporate._

## Sample

595 comments retrieved across 4 public videos:

| Video (topic) | Comments stored |
|---|---|
| IPL winners react to cricket memes | 400 (of 1,544 retrievable; first 400 stored) |
| Bollywood meme clips compilation | 74 |
| Decoding Gen Z/Gen Alpha slang (Palki) | 67 |
| Ananya Panday & Vijay Deverakonda Gen-Z slang quiz (The Quint) | 54 |

Caveat: yt-dlp comment retrieval order is not a random sample; treat figures
as directional patterns, not population statistics.

## How they actually write

- **Short and emoji-first:** 47.7% of comments are ≤6 words; 22.5% are ≤3 words.
  43% contain emoji; 19.5% contain 😂/🤣 specifically. Repeated same-emoji
  strings appear in 18%.
- **Typed laughter is rare:** only 2.0% contain haha/lol/lmao — the laugh is
  carried by emoji, not spelled out.
- **Roman Hinglish is the register:** "bhai" appears in 8.9% of all comments
  (12% on the cricket-memes video, 9% on the Bollywood-memes compilation, 0% on
  the two English-medium slang videos). Top tokens overall: hai, bhai, bhi,
  tha, nhi, aur, kar, kya. Hinglish markers (yaar/bhai/arre/kya/matlab…) appear
  in 17.6% of comments.
- **English brainrot slang is rare in replies:** aura 2 comments (0.3%),
  skibidi 1, lowkey 1. These terms live in titles, edits and captions — the
  comment section itself is relational: requests ("Rohit Sharma ko bulao
  yaar"), shipping/adoration, and meme-source attribution ("80% meme from
  Phir Hera Pheri" style counting jokes).
- **Spam/noise is real:** 3.9% of sampled comments contain links (promo spam,
  timestamp links). Never treat comment volume alone as sentiment.

## Humour formats that recur

1. **Meme-source attribution** — work out which film/scene a template came from, competitively ("X are from Phir Hera Pheri" counting comments).
2. **Emoji as punctuation** — 💀/😂/🤣 replace tone; repeated emoji = intensity.
3. **Hinglish banter + direct address** — bhai/yaar + a demand or dare aimed at creators/players.
4. **Parasocial shipping/adoration** — "so cute together", rewatch-marathon confessions on quiz/interview clips.
5. **Self-aware slang talk** — even on a video decoding slang, replies stay plain/Hinglish; the slang is the topic, not the medium.

## Voice rules for Goog Brief Gen Z content

- Write headlines/captions in light internet voice; keep body text clean and readable.
- Hinglish sprinkles (bhai, yaar, matlab) are fine in moderation — forced brainrot word-salad reads corporate immediately.
- Never manufacture slang statistics. If a claim about usage is made, it needs a source or a transparent sample like the one above.
- Wild theories stay labelled speculation (see Claims Examined rules).

## Perchance image generation — status (2026-12-15)

The unofficial `perchance-api` PyPI package (0.2.1) calls Perchance's public
image endpoint, which now returns `failed_verification: token_required` —
automated generation is blocked by Perchance's browser verification, and we
do not bypass bot checks. Working workflow: a human generates an image on
perchance.org in their browser, downloads it, attaches it here, and
`scripts/optimize_image.py` imports it optimized (1200×675, SEO filename) with
an "AI-generated via Perchance" credit. Site imagery otherwise: licensed
photos (Wikimedia Commons/Pexels-with-key) or original generated SVG covers.
