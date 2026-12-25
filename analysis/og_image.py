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
# The dark opening of the site (docs/assets/site.css) and its warm scale.
BG, TEXT, TEXT2, GRID = (18, 11, 14), (246, 239, 233), (203, 189, 184), (58, 44, 49)
COLORS = {"us": (245, 150, 69), "de": (246, 239, 233), "uk": (226, 84, 52), "jp": (158, 142, 150), "ea_aaa": (203, 189, 184), "ea_all": (138, 106, 58)}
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


def as_of(dates):
    """One date when every curve closed the same day, the range otherwise: publishers do not update on the same days."""
    first, last = min(dates), max(dates)
    return f"As of {last}" if first == last else f"Closes {first} to {last}"


def xpos(years, x0, x1):
    """Square-root maturity axis, as on the site: the short end stays readable next to 30 years."""
    return x0 + (x1 - x0) * math.sqrt(years) / math.sqrt(30)


def draw(summary):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    title, body, small = font("bricolage-grotesque-latin.woff2", 68, 400), font("ibm-plex-sans-latin.woff2", 26, 450), font("ibm-plex-sans-latin.woff2", 20, 450)
    d.text((62, 34), "Sovereign Rates", font=title, fill=TEXT)
    d.text((66, 124), "Daily government yield curves from free official data", font=body, fill=TEXT2)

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
        d.text((842, y + 36), f"10Y  {ten:.2f}%" if ten is not None else "10Y  n/a", font=font("bricolage-grotesque-latin.woff2", 32, 400), fill=TEXT)
        y += 88
    d.text((820, 572), as_of([c["date"] for c in curves]), font=small, fill=TEXT2)
    return img


def main():
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    draw(summary).save(OUT, optimize=True)
    print(f"[og] {OUT.relative_to(ROOT)} written")


if __name__ == "__main__":
    main()
