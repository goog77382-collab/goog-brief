#!/usr/bin/env python3
"""Import a user-supplied image (e.g. generated on Perchance) into the site.

Center-crops to 16:9, resizes to 1200x675, re-encodes as optimized JPEG with
an SEO-friendly kebab-case filename, and writes it to static/images/photos/.
Use the printed path as the article's featured_image, with image_credit like
"AI-generated illustration (via Perchance), optimized by Goog Brief" and a
descriptive image_alt for SEO/accessibility.

Usage:
    python3 scripts/optimize_image.py ~/Downloads/perchance-image.png bollywood-dialogue-memes-cover
"""
import os
import re
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slugify(name):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", name.lower())).strip("-")


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    src, out_slug = argv[1], slugify(argv[2])
    if not os.path.isfile(src):
        print(f"FAIL: input not found: {src}")
        return 1
    im = Image.open(src).convert("RGB")
    w, h = im.size
    target = 16 / 9
    if w / h > target:
        nw = int(h * target)
        x = (w - nw) // 2
        im = im.crop((x, 0, x + nw, h))
    else:
        nh = int(w / target)
        y = (h - nh) // 2
        im = im.crop((0, y, w, y + nh))
    im = im.resize((1200, 675), Image.LANCZOS)
    out_dir = os.path.join(ROOT, "static", "images", "photos")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, out_slug + ".jpg")
    im.save(out_path, "JPEG", quality=82, optimize=True)
    print(f"Saved {out_path} ({os.path.getsize(out_path) // 1024} KB)")
    print(f"Use in frontmatter: featured_image: \"/images/photos/{out_slug}.jpg\"")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
