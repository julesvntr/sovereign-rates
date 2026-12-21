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
BG, TEXT, TEXT2, GRID = (11, 16, 26), (236, 241, 247), (150, 163, 180), (34, 44, 60)
COLORS = {"us": (96, 165, 250), "de": (229, 231, 235), "uk": (192, 132, 252), "jp": (244, 114, 182), "ea_aaa": (52, 211, 153), "ea_all": (251, 191, 36)}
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
    title, body, small = font("ibm-plex-serif-latin-600.woff2", 58), font("ibm-plex-sans-latin.woff2", 26, 500), font("ibm-plex-sans-latin.woff2", 20, 500)
    d.text((64, 52), "Sovereign Rates", font=title, fill=TEXT)
    d.text((66, 128), "Daily government yield curves from free official data", font=body, fill=TEXT2)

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
        d.line(pts, fill=COLORS.get(c["id"], TEXT), width=5, joint="curve")

    y = 214
    for c in curves:
        col = COLORS.get(c["id"], TEXT)
        d.line((820, y, 1136, y), fill=GRID, width=2)
        d.ellipse((842, y + 16, 856, y + 30), fill=col)
        d.text((868, y + 10), c["name"], font=small, fill=TEXT2)
        ten = c["ten_year"]["value"]
        d.text((842, y + 36), f"10Y  {ten:.2f}%" if ten is not None else "10Y  n/a", font=font("ibm-plex-sans-latin.woff2", 30, 680), fill=TEXT)
        y += 88
    d.text((820, 572), f"As of {max(c['date'] for c in curves)}", font=small, fill=TEXT2)
    return img


def main():
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    draw(summary).save(OUT, optimize=True)
    print(f"[og] {OUT.relative_to(ROOT)} written")


if __name__ == "__main__":
    main()
