#!/usr/bin/env python3
"""Render raster (JPG) cover art for articles whose hero is still SVG.

Social/Pinterest crawlers often drop SVG og:image files, so these articles
get a 1200x675 JPG rendered with PIL in the same muted editorial palette as
scripts/generate_covers.py, then referenced as featured_image.

Usage: python3 scripts/render_covers.py   (regenerates all listed covers)
"""
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

PALETTES = {
    "entertainment": ((63, 42, 46), (154, 52, 18), (231, 201, 169), "B"),
    "sports": ((23, 53, 43), (22, 101, 52), (185, 214, 197), "S"),
    "claims-examined": ((30, 41, 59), (71, 85, 105), (203, 213, 225), "?"),
    "gen-z": ((46, 26, 51), (109, 40, 217), (221, 214, 254), "Z"),
}

# slug, category, kicker, headline, sub
COVERS = [
    ("finsta-rinsta-alt-accounts", "gen-z", "GEN Z", "One Phone, Three Personalities", "Finstas, rin-stas and alt accounts"),
    ("fan-edits-bollywood-marketing", "gen-z", "GEN Z", "Fan Edits: Bollywood's Free Marketing", "Alight Motion to release day"),
    ("concert-travel-genz-live-music", "gen-z", "GEN Z", "Concerts Are the New Festivals", "Travelling for live music"),
    ("movie-poster-minimalism", "entertainment", "ENTERTAINMENT", "Movie Posters Grow Up", "The one-sheet minimalism comeback"),
    ("drs-debate-cricket", "sports", "SPORTS", "DRS and the Trust Problem", "Technology, temperament and trust"),
    ("bollywood-dialogue-memes", "gen-z", "GEN Z", "17-Second Dialogue, 17 Thousand Memes", "Bollywood's teaser economy"),
    ("wild-fan-theories", "claims-examined", "CLAIM CHECK", "Wild Fan Theory or Real Leak?", "Headcanons, decoded honestly"),
    ("ball-by-ball-data-commentary", "sports", "SPORTS", "Ball-by-Ball Data Changed Commentary", "Every ball arrives with a chart"),
    ("fake-celebrity-ads-deepfake", "claims-examined", "CLAIM CHECK", "That Celebrity Ad Is Fake", "Scam endorsements, decoded"),
]


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def render(slug, category, kicker, headline, sub):
    c1, c2, light, ghost = PALETTES[category]
    W, H = 1200, 675
    small = Image.new("RGB", (240, 135))
    px = small.load()
    sw, sh = small.size
    for y in range(sh):
        for x in range(sw):
            px[x, y] = lerp(c1, c2, (x + y) / (sw + sh))
    img = small.resize((W, H), Image.BICUBIC).convert("RGBA")
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    # Ghost letter, bottom-right, very faint
    gf = ImageFont.truetype(SERIF_B, 380)
    d.text((830, 300), ghost, font=gf, fill=(255, 255, 255, 26))
    # Kicker pill
    kf = ImageFont.truetype(SANS_B, 23)
    kw = d.textlength(kicker, font=kf)
    d.rounded_rectangle([70, 108, 70 + kw + 36, 158], radius=25, fill=(255, 255, 255, 44), outline=(255, 255, 255, 110), width=1)
    d.text((88, 120), kicker, font=kf, fill=(255, 255, 255, 235))
    # Headline
    hf = ImageFont.truetype(SERIF_B, 58)
    lines = textwrap.wrap(headline, width=24)[:3]
    y = 250
    for line in lines:
        d.text((70, y), line, font=hf, fill=(255, 255, 255, 255))
        y += 70
    if sub:
        sf = ImageFont.truetype(SANS, 29)
        d.text((72, y + 14), sub, font=sf, fill=light + (255,))
        y += 66
    d.rectangle([70, y + 36, 370, y + 39], fill=light + (190,))
    bf = ImageFont.truetype(SANS_B, 25)
    d.text((70, 612), "GOOG BRIEF", font=bf, fill=(255, 255, 255, 220))
    out = Image.alpha_composite(img, overlay).convert("RGB")
    out_dir = os.path.join(ROOT, "static", "images", "og")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, slug + ".jpg")
    out.save(out_path, "JPEG", quality=86, optimize=True)
    print(out_path, os.path.getsize(out_path) // 1024, "KB")


def main():
    for slug, cat, kicker, headline, sub in COVERS:
        render(slug, cat, kicker, headline, sub)


if __name__ == "__main__":
    main()
