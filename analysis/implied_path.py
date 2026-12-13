"""Forward rates implied by the collected government curves: what the curve prices for short rates ahead.

For every curve and every date, the curve is turned into discount factors, then into 3-month forward rates
starting today, in 3 months, ..., in 24 months (simple annualised rate, money-market style):

    F(a, b) = (DF(a) / DF(b) - 1) / (b - a)          a = start, b = a + 0.25 year

From discount factors:
  - ECB curves (spot, continuously compounded): DF(t) = exp(-z(t) t).
  - US Treasury par curve: maturities up to 6 months are bills, read as simple yields, DF = 1 / (1 + y t);
    beyond, par yields are interpolated on a semi-annual grid and bootstrapped (a par bond pays y/2 every
    six months and prices at 100). The zero rates found at the nodes are then interpolated.
Zero rates are interpolated with a monotone cubic (Fritsch-Carlson), which keeps the shape of the data and
does not overshoot between nodes; before the first node the rate is held flat.

The implied change in the policy rate at horizon h is read as F(h) - F(0): the gap between a government
curve and the policy rate (bills, collateral, scarcity) is assumed stable over two years, so it cancels out.
It still contains the term premium. See the "Method and limits" section of docs/policy.html.

Writes docs/data/policy/forwards.json. Curves that are missing are skipped.
"""
import json
import math
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collectors"))
from common import DATA, load_curve  # noqa: E402

STARTS = [0, 3, 6, 9, 12, 15, 18, 21, 24]  # months
LENGTH = 0.25  # forward period, years
CURVES = [  # curve id -> central bank whose rate it prices, basis of the published yields
    {"curve": "us", "bank": "fed", "basis": "par_bey"},
    {"curve": "ea_aaa", "bank": "ecb", "basis": "spot_cc"},
]  # the all-issuer euro curve is left out: its forwards carry the sovereign credit premium of weaker issuers
DAILY_DAYS = 400  # full daily history over the last ~13 months, one point a week (last close of the week) before
OUT = DATA / "policy" / "forwards.json"


def pchip(xs, ys):
    """Monotone cubic interpolant (Fritsch-Carlson) through (xs, ys), xs increasing; flat outside the range."""
    n = len(xs)
    if n == 1:
        return lambda x: ys[0]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    if n > 2:  # end slopes: keep them from pushing the curve past the data
        for k, j in ((0, 0), (n - 1, n - 2)):
            if m[k] * d[j] <= 0:
                m[k] = 0.0
            elif abs(m[k]) > 3 * abs(d[j]):
                m[k] = 3 * d[j]

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        t = (x - xs[lo]) / h[lo]
        h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
        return h00 * ys[lo] + h10 * h[lo] * m[lo] + h01 * ys[lo + 1] + h11 * h[lo] * m[lo + 1]
    return f


def zero_nodes_spot(years, rates):
    """ECB spot rates (%, continuous) -> [(t, z decimal)]."""
    return [(t, r / 100) for t, r in zip(years, rates) if r is not None]


def zero_nodes_par(years, rates, horizon=5.0):
    """US par yields (%, bond-equivalent) -> zero rates (decimal, continuous) at bill tenors and a semi-annual grid."""
    pts = [(t, r / 100) for t, r in zip(years, rates) if r is not None]
    if len(pts) < 3:
        return []
    nodes = [(t, -math.log(1 / (1 + y * t)) / t) for t, y in pts if t <= 0.5 + 1e-9]
    par = pchip([t for t, _ in pts], [y for _, y in pts])
    dfs = {}
    k = 1
    while k * 0.5 <= horizon + 1e-9:
        t = k * 0.5
        c = par(t)
        if t <= 0.5 + 1e-9:
            dfs[t] = 1 / (1 + c * t)
        else:
            annuity = sum(dfs[j * 0.5] for j in range(1, k))
            dfs[t] = (1 - c / 2 * annuity) / (1 + c / 2)
        if dfs[t] <= 0:
            break
        if t > 0.5 + 1e-9:
            nodes.append((t, -math.log(dfs[t]) / t))
        k += 1
    return sorted(nodes)


def discount(nodes):
    z = pchip([t for t, _ in nodes], [v for _, v in nodes])
    return lambda t: 1.0 if t <= 0 else math.exp(-z(t) * t)


def forwards(df, starts=STARTS, length=LENGTH):
    """3-month simple forwards (%) starting at each month in starts."""
    out = []
    for s in starts:
        a = s / 12
        out.append(round((df(a) / df(a + length) - 1) / length * 100, 2))
    return out


def curve_forwards(curve, basis):
    nodes_of = zero_nodes_par if basis == "par_bey" else zero_nodes_spot
    dates, rows = [], []
    for d, vals in zip(curve["dates"], curve["values"]):
        nodes = nodes_of(curve["years"], vals)
        if len(nodes) < 3 or nodes[0][0] > 0.5 or nodes[-1][0] < 2.5:
            continue
        dates.append(d)
        rows.append(forwards(discount(nodes)))
    return dates, rows


def thin(dates, rows, daily_days=DAILY_DAYS):
    """Keep every date in the last daily_days days, and only the last date of each ISO week before."""
    if not dates:
        return dates, rows
    cutoff = date.fromisoformat(dates[-1]) - timedelta(days=daily_days)
    keep = []
    for i, d in enumerate(dates):
        day = date.fromisoformat(d)
        nxt = date.fromisoformat(dates[i + 1]) if i + 1 < len(dates) else None
        if day > cutoff or nxt is None or nxt.isocalendar()[:2] != day.isocalendar()[:2]:
            keep.append(i)
    return [dates[i] for i in keep], [rows[i] for i in keep]


def build(curves=None):
    out = {"starts_months": STARTS, "length_years": LENGTH,
           "definition": "3-month simple forward rate starting in N months, % (from the government curve, not OIS)",
           "curves": {}, "updated_at": datetime.now(UTC).isoformat(timespec="seconds")}
    for spec in CURVES:
        curve = (curves or {}).get(spec["curve"]) if curves is not None else load_curve(spec["curve"])
        if not curve or not curve.get("dates"):
            continue
        dates, rows = thin(*curve_forwards(curve, spec["basis"]))
        out["curves"][spec["curve"]] = {"bank": spec["bank"], "name": curve["name"], "basis": curve["basis"],
                                        "source": curve["source"], "dates": dates, "values": rows}
    return out


def main():
    out = build()
    if not out["curves"]:
        print("[forwards] no curve available", file=sys.stderr)
        sys.exit(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    for cid, c in out["curves"].items():
        last = c["values"][-1]
        print(f"[forwards] {cid}: {len(c['dates'])} days, {c['dates'][-1]}: spot 3M {last[0]:.2f}%, in 12M {last[4]:.2f}%, in 24M {last[8]:.2f}%")


if __name__ == "__main__":
    main()
