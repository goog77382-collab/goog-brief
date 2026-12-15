#!/usr/bin/env python3
"""Generate branded SVG cover art for Goog Brief articles.

No external images, no downloads, no licences to worry about: every cover is
original vector art drawn here. The automation pipeline imports `make_cover`
as a fallback whenever a licensed photo (Pexels) is unavailable.

Usage (regenerate all seed covers):
    python3 scripts/generate_covers.py
Usage (single cover):
    python3 scripts/generate_covers.py --slug my-post --category sports \
        --kicker SPORTS --headline "My Headline" --sub "Optional subline"
"""
import argparse
import html
import os
import textwrap

PALETTES = {
    "entertainment": ("#3b1055", "#e8590c", "#ffd166", "B", ["NO CAP", "VIRAL"]),
    "sports": ("#063a34", "#0e7c7b", "#7bf1a8", "S", ["AURA +1000", "CLUTCH"]),
    "claims-examined": ("#12264f", "#e8590c", "#f2a007", "?", ["CAP OR FACT?", "CHECK IT"]),
    "gen-z": ("#4c0519", "#db2777", "#fbcfe8", "Z", ["BRAINROT", "DELULU", "NO CAP"]),
}
DEFAULT = ("#12264f", "#e8590c", "#ffd9b8", "G", ["GOOG BRIEF", "NO CAP"])

SEED_COVERS = [
    ("bollywood-ott-era", "entertainment", "ENTERTAINMENT", "Bollywood in the OTT Era", "The big release is no longer the only big moment"),
    ("south-cinema-pan-india", "entertainment", "ENTERTAINMENT", "South Cinema Goes Pan-India", "What the shift means for Bollywood"),
    ("ott-release-dates-explained", "entertainment", "EXPLAINER", "Why Films Drop at Midnight", "Friday rushes vs the streaming drop"),
    ("trailer-marketing-bollywood", "entertainment", "ENTERTAINMENT", "The Trailer Is the New First Day", "Selling a film in 90 seconds"),
    ("ipl-auction-economics", "sports", "SPORTS · CRICKET", "IPL Auction Economics, Explained", "Why teams pay crores for futures"),
    ("drs-debate-cricket", "sports", "SPORTS · CRICKET", "The DRS Trust Problem", "Technology, temperament and trust"),
    ("wpl-growth-explained", "sports", "SPORTS · CRICKET", "The WPL Effect", "New fans, bigger crowds, bigger questions"),
    ("ai-video-face-claims-check", "claims-examined", "CLAIM CHECK", "That AI Face Video? Check It.", "A familiar face proves less than you think"),
    ("cricket-match-fixing-claims-how-to-read", "claims-examined", "CLAIM CHECK", "Does a Clip Prove Fixing?", "Usually no. Here is the checklist"),
    ("viral-nostalgia-song-claims-check", "claims-examined", "CLAIM CHECK", "An Old Song 'Predicted' This?", "Nostalgia is not evidence"),
]


def _wrap(text, width):
    lines = textwrap.wrap(text, width=width)
    return lines[:3] if lines else [text]


def _sticker(x, y, rotate, text, fill):
    w = len(text) * 19 + 44
    return (
        f'  <g transform="rotate({rotate} {x + w // 2} {y + 26})">\n'
        f'    <rect x="{x}" y="{y}" width="{w}" height="52" rx="26" fill="{fill}" stroke="#141a26" stroke-width="4"/>\n'
        f'    <text x="{x + w // 2}" y="{y + 36}" font-family="Arial, Helvetica, sans-serif" font-size="25" font-weight="bold" fill="#141a26" text-anchor="middle">{html.escape(text)}</text>\n'
        f'  </g>'
    )


def make_cover(path, slug, category, kicker, headline, sub=""):
    c1, accent, light, ghost, stickers = PALETTES.get(category, DEFAULT)
    # Halftone dot field (top-right) + two rotated Gen-Z sticker pills.
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="5" fill="#ffffff" opacity="0.16"/>'
        for y in range(48, 240, 34) for x in range(760, 1160, 34)
    )
    sticker_svg = ""
    if stickers:
        sticker_svg += _sticker(1200 - (len(stickers[0]) * 19 + 44) - 56, 64, -7, stickers[0], "#fef08a") + "\n"
    if len(stickers) > 1:
        sticker_svg += _sticker(56, 452, 5, stickers[1], "#ffffff") + "\n"
    gid = "g" + slug.replace("-", "")[:14]
    headline_lines = _wrap(headline, 24)
    y0 = 330 - (len(headline_lines) - 1) * 34
    title_svg = "\n".join(
        f'    <text x="70" y="{y0 + i * 68}" font-family="Georgia, serif" font-size="62" font-weight="bold" fill="#ffffff">{html.escape(line)}</text>'
        for i, line in enumerate(headline_lines)
    )
    sub_svg = (
        f'    <text x="72" y="{y0 + len(headline_lines) * 68}" font-family="Arial, Helvetica, sans-serif" font-size="30" fill="{light}">{html.escape(sub)}</text>'
        if sub else ""
    )
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="1200" height="675" role="img" aria-label="{html.escape(headline)}">
  <defs>
    <linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{c1}"/>
      <stop offset="1" stop-color="{accent}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="675" fill="url(#{gid})"/>
  <circle cx="1020" cy="130" r="260" fill="#ffffff" opacity="0.07"/>
  <circle cx="1080" cy="560" r="190" fill="#ffffff" opacity="0.06"/>
  <circle cx="180" cy="90" r="120" fill="#ffffff" opacity="0.05"/>
  <text x="880" y="470" font-family="Georgia, serif" font-size="430" font-weight="bold" fill="#ffffff" opacity="0.10">{ghost}</text>
  {dots}
  <rect x="18" y="18" width="1164" height="639" rx="18" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="3"/>
{sticker_svg.rstrip()}
  <g opacity="0.22" fill="#ffffff">
    <rect x="0" y="612" width="1200" height="10"/>
    <rect x="0" y="634" width="1200" height="4"/>
  </g>
  <rect x="70" y="120" width="340" height="46" rx="23" fill="#ffffff" opacity="0.16"/>
  <text x="90" y="152" font-family="Arial, Helvetica, sans-serif" font-size="24" font-weight="bold" letter-spacing="3" fill="#ffffff">{html.escape(kicker)}</text>
{title_svg}
{sub_svg}
  <text x="70" y="625" font-family="Arial, Helvetica, sans-serif" font-size="26" font-weight="bold" fill="#ffffff" opacity="0.85">GOOG BRIEF</text>
</svg>
"""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug")
    ap.add_argument("--category", default="entertainment")
    ap.add_argument("--kicker", default="GOOG BRIEF")
    ap.add_argument("--headline", default="Goog Brief")
    ap.add_argument("--sub", default="")
    ap.add_argument("--outdir", default="static/images/covers")
    args = ap.parse_args()

    if args.slug:
        out = os.path.join(args.outdir, args.slug + ".svg")
        make_cover(out, args.slug, args.category, args.kicker, args.headline, args.sub)
        print(out)
        return

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    outdir = os.path.join(root, "static", "images", "covers")
    for slug, cat, kicker, headline, sub in SEED_COVERS:
        out = os.path.join(outdir, slug + ".svg")
        make_cover(out, slug, cat, kicker, headline, sub)
        print(out)
    print(f"Done: {len(SEED_COVERS)} covers in {outdir}")


if __name__ == "__main__":
    main()
