"""Social preview card (docs/og.png, 1200x630) drawn from the latest curves in docs/data/summary.json.

Shows the latest US, German, UK and Japanese curves on one maturity axis and the 10-year level of each, so a link shared on
LinkedIn carries the current picture. Falls back to the default font if the web fonts cannot be read.
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = ROOT / "docs" / "data" / "summary.json"
OUT = ROOT / "docs" / "og.png"
FONTS = ROOT / "docs" / "assets" / "fonts"
W, H = 1200, 630
BG, TEXT, TEXT2, GRID, RULE = (255, 255, 255), (18, 20, 23), (79, 86, 97), (236, 238, 241), (18, 20, 23)
# Same series colours as docs/assets/site.css.
COLORS = {"us": (31, 78, 121), "de": (18, 20, 23), "uk": (123, 63, 115), "jp": (143, 98, 6), "ea_aaa": (91, 97, 107), "ea_all": (138, 106, 58)}
SHOWN = ["us", "de", "uk", "jp"]


def font(name, size, weight=None):
    try:
        f = ImageFont.truetype(str(FONTS / name), size)
        if weight:
            try:
                axes = f.get_variation_axes()
                f.set_variation_by_axes([weight if a.get("name") in (b"Weight", "Weight") else a["default"] for a in axes])
            except Exception:
                pass
        return f
    except Exception:
        return ImageFont.load_default(size)


def xpos(years, x0, x1):
    """Square-root maturity axis, as on the site: the short end stays readable next to 30 years."""
    return x0 + (x1 - x0) * math.sqrt(years) / math.sqrt(30)


def draw(summary):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title, body, small = font("ibm-plex-sans-latin.woff2", 54, 620), font("ibm-plex-sans-latin.woff2", 26, 450), font("ibm-plex-sans-latin.woff2", 20, 450)
    d.text((64, 50), "Sovereign Rates", font=title, fill=TEXT)
    d.text((66, 124), "Daily government yield curves from free official data", font=body, fill=TEXT2)
    d.line((64, 176, W - 64, 176), fill=RULE, width=3)

    curves = [c for c in summary["curves"] if c["id"] in SHOWN] or summary["curves"][:4]
    vals = [v for c in curves for v in c["latest"] if v is not None]
    lo, hi = math.floor(min(vals) - 0.25), math.ceil(max(vals) + 0.25)
    x0, x1, y0, y1 = 96, 760, 540, 210
    ypos = lambda v: y0 - (v - lo) / (hi - lo) * (y0 - y1)
    for g in range(lo, hi + 1):
        d.line([(x0, ypos(g)), (x1, ypos(g))], fill=GRID, width=1)
        d.text((x0 - 40, ypos(g) - 11), f"{g}%", font=small, fill=TEXT2)
    for t, yr in (("3M", 0.25), ("2Y", 2), ("5Y", 5), ("10Y", 10), ("30Y", 30)):
        d.text((xpos(yr, x0, x1) - 14, y0 + 14), t, font=small, fill=TEXT2)
    for c in curves:
        pts = [(xpos(y, x0, x1), ypos(v)) for y, v in zip(c["years"], c["latest"]) if v is not None and y <= 30]
        d.line(pts, fill=COLORS.get(c["id"], TEXT), width=4, joint="curve")

    y = 214
    for c in curves:
        col = COLORS.get(c["id"], TEXT)
        d.line((820, y, 1136, y), fill=GRID, width=2)
        d.line((842, y + 23, 860, y + 23), fill=col, width=4)
        d.text((870, y + 10), c["name"], font=small, fill=TEXT2)
        ten = c["ten_year"]["value"]
        d.text((842, y + 36), f"10Y  {ten:.2f}%" if ten is not None else "10Y  n/a", font=font("ibm-plex-sans-latin.woff2", 30, 600), fill=TEXT)
        y += 88
    d.text((820, 572), f"As of {max(c['date'] for c in curves)}", font=small, fill=TEXT2)
    return img


def main():
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    draw(summary).save(OUT, optimize=True)
    print(f"[og] {OUT.relative_to(ROOT)} written")


if __name__ == "__main__":
    main()
