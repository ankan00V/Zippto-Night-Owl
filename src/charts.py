# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Small SVG charts for the PDF report. Plain vector output, same colours as the dashboard."""
INK, MUTED, GRID, NIGHT, DAY, FREE, CONTROL = "#0B0B0F", "#5F6472", "#E3E5EA", "#1B48E8", "#D9730D", "#00897B", "#8E3B8A"
NIGHT_D, DAY_D = "#7390FF", "#E27D1C"


def svg(w, h, body, label):
    return f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{label}" font-family="Inter Tight, sans-serif">{body}</svg>'


def text(x, y, s, size=11, fill=MUTED, anchor="start", weight=400):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def line(x1, y1, x2, y2, c=GRID, w=1, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"{d}/>'


def rupee(v, d=0):
    return ("−" if v < 0 else "") + f"₹{abs(v):,.{d}f}"


def tag(x, y, a, b, w):
    """White label box, as on the dashboard."""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="22" fill="#fff"/>' + f'<text x="{x+8:.1f}" y="{y+15.5:.1f}" font-size="12.5" fill="{INK}">{a} <tspan font-weight="600">{b}</tspan></text>'


def hours(rows, night, day, w=700, h=208):
    """Drawn over docs/assets/sky_chart.jpg, whose tear sits at 25% of the width: 4 to 6 AM, when there are no orders."""
    x0, zero, scale = 42, 146, 1.2
    step = (w - x0 - 14) / 24
    b = "".join(f'<line x1="{x0}" y1="{zero-v*scale:.1f}" x2="{w-14}" y2="{zero-v*scale:.1f}" stroke="#fff" stroke-opacity="{.3 if v else 1}" stroke-width="{.8 if v else 1.3}"/>' + text(x0 - 6, zero - v * scale + 4, f"₹{v}", 11, "#fff", "end") for v in (50, 0))
    for r in rows:
        x, v = x0 + r["hr"] * step + step * .14, r["margin"]
        b += f'<rect x="{x:.1f}" y="{zero - max(v, 0) * scale:.1f}" width="{step*.72:.1f}" height="{abs(v)*scale:.1f}" fill="{DAY_D if v > 0 else NIGHT_D}"/>'
    b += tag(x0 + step * .14, zero - 28, "Night", rupee(night, 2), 92) + tag(x0 + 15 * step - 42, zero - 100 * scale - 24, "Day", rupee(day, 2), 80)
    b += f'<rect x="0" y="{h-24}" width="{w}" height="24" fill="#fff"/>'
    b += "".join(text(x0 + i * step, h - 8, lab, 11, MUTED, "start" if i == 0 else "end" if i == 24 else "middle") for i, lab in ((0, "Midnight"), (4, "4 AM"), (8, "8 AM"), (12, "Noon"), (16, "4 PM"), (20, "8 PM"), (24, "Midnight")))
    return svg(w, h, b, "Contribution margin per order by hour of day")


def breakeven(rows, w=330, h=150):
    x0, mx = 70, 52
    k = (w - x0 - 30) / mx
    b = ""
    for i, r in enumerate(rows):
        y = 24 + i * 31
        v, e = r["orders_per_store_night"], r["breakeven_orders"]
        b += text(x0 - 8, y + 11, r["city"], 12, INK, "end")
        L = v * k
        b += f'<rect x="{x0}" y="{y}" width="{L:.1f}" height="15" fill="{NIGHT}"/>'
        near = abs(v - e) * k < 34
        b += text(max(x0 + L, x0 + e * k if near else 0) + 6, y + 12, f"{v:.1f}", 12, INK, weight=600)
        b += line(x0 + e * k, y - 5, x0 + e * k, y + 20, INK, 2)
    b += text(x0 + rows[0]["breakeven_orders"] * k, 13, "Break-even, about 37", 11, INK, "middle")
    return svg(w, h, b, "Night orders per store against the break-even volume, by city")


def lift(rows, avg, w=330, h=158, labels=True):
    x0, top, bot, lo, hi = 34, 8, h - 32, -12, 48
    Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
    X = lambda i: x0 + 16 + i * (w - x0 - 34) / 7
    b = "".join(line(x0, Y(v), w, Y(v)) + text(x0 - 5, Y(v) + 4, f"{v}%", 10.5, MUTED, "end") for v in (0, 20, 40))
    b += line(x0, Y(0), w, Y(0), INK, 1) + line(x0, Y(avg), w, Y(avg), MUTED, 1.2, "5 4")
    b += text(X(4) + 12, Y(avg) - 17, f"Average +{avg:.1f}%", 10.5, MUTED)
    for i, r in enumerate(rows):
        b += line(X(i), Y(r["lift_lo"]), X(i), Y(r["lift_hi"]), FREE, 1.4) + text(X(i), h - 17, r["week"], 10.5, MUTED, "middle")
    b += f'<polyline points="{" ".join(f"{X(i):.1f},{Y(r["lift"]):.1f}" for i, r in enumerate(rows))}" fill="none" stroke="{FREE}" stroke-width="2" stroke-linejoin="round"/>'
    b += "".join(f'<circle cx="{X(i):.1f}" cy="{Y(r["lift"]):.1f}" r="4" fill="{FREE}" stroke="#fff" stroke-width="1.6"/>' for i, r in enumerate(rows))
    b += text(X(0) + 9, Y(rows[0]["lift"]) - 4, f"+{rows[0]['lift']:.0f}%", 13, INK, weight=650) + text(X(7) - 7, Y(0) + 15, "0%", 13, INK, "end", 650)
    b += text((X(0) + X(7)) / 2, h - 3, "Week (launch was week 9)", 10.5, MUTED, "middle")
    return svg(w, h, b, "Lift in night orders from free delivery, week 9 to 16")


def walk(rows, title, w=330, h=190, lo=-40, hi=150):
    """Margin build-up. rows: (label, value) steps; the last bar is the result."""
    top, bot = 22, h - 32
    Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
    n = len(rows) + 1
    step = w / n
    b, run = line(0, Y(0), w, Y(0), INK, 1), 0
    c = NIGHT if title == "Night" else DAY
    for i, (lab, v) in enumerate(rows + [("Margin", None)]):
        a, z = (0, run) if v is None else (run, run + v)
        x = i * step + step * .16
        t, bt = max(a, z), min(a, z)
        b += f'<rect x="{x:.1f}" y="{Y(t):.1f}" width="{step*.68:.1f}" height="{max(Y(bt)-Y(t), .8):.1f}" fill="{c}" opacity="{1 if v is None else .42 if v > 0 else .75}"/>'
        val = run if v is None else v
        b += text(x + step * .34, (Y(t) - 5) if val >= 0 or v is not None else Y(bt) + 13, f"{'−' if val < 0 else ''}{abs(val):.0f}", 11.5, INK, "middle", 650 if v is None else 400)
        if v is not None:
            run = z
            b += line(x + step * .68, Y(run), x + step * 1.0, Y(run), MUTED, .8)
        for j, part in enumerate(lab.split("|")):
            b += text(x + step * .34, bot + 13 + j * 11, part, 10, MUTED, "middle")
    return svg(w, h, b + text(0, 11, title, 13, INK, weight=650), f"{title} margin build-up per order")


def conversion(free, ctrl, w=330, h=158):
    x0, top, bot = 34, 8, h - 32
    Y = lambda v: bot - v / 24 * (bot - top)
    X = lambda i: x0 + 12 + i * (w - x0 - 74) / 7
    b = "".join(line(x0, Y(v), w, Y(v)) + text(x0 - 5, Y(v) + 4, f"{v}%", 10.5, MUTED, "end") for v in (0, 10, 20))
    for s, c in ((free, FREE), (ctrl, CONTROL)):
        b += f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s))}" fill="none" stroke="{c}" stroke-width="2"/>'
        b += "".join(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="3.2" fill="{c}" stroke="#fff" stroke-width="1.2"/>' for i, v in enumerate(s))
    b += text(X(1) + 6, Y(free[1]) - 14, "Free delivery", 11.5, INK, "end") + text(X(1) + 12, Y(ctrl[1]) + 13, "Control", 11.5, INK)
    b += "".join(text(X(i), h - 17, 9 + i, 10.5, MUTED, "middle") for i in range(8)) + text((X(0) + X(7)) / 2, h - 3, "Week (launch was week 9)", 10.5, MUTED, "middle")
    b += text(X(7) + 8, Y(free[7]) - 1, f"{free[7]:.1f}%", 11.5, INK, weight=600) + text(X(7) + 8, Y(ctrl[7]) + 13, f"{ctrl[7]:.1f}%", 11.5, INK, weight=600)
    return svg(w, h, b, "Cumulative share of users who have ordered at night")


def ladder(rows, w=700, h=128):
    """Result of each plan in lakh rupees, bars either side of zero."""
    x0, lo, hi = 175, -7.9, 4
    X = lambda v: x0 + (v - lo) / (hi - lo) * (w - x0 - 10)
    b = ""
    for i, (lab, v) in enumerate(rows):
        y, k = 4 + i * 31, v / 1e5
        a, z = min(X(0), X(k)), max(X(0), X(k))
        b += text(0, y + 14, lab, 12, INK, weight=650 if i == len(rows) - 1 else 400)
        b += f'<rect x="{a:.1f}" y="{y}" width="{z-a:.1f}" height="19" fill="{NIGHT if k < 0 else FREE}"/>'
        b += text(a - 6 if k < 0 else z + 6, y + 14, ("−" if k < 0 else "+") + f"₹{abs(k):.2f} lakh", 12, INK, "end" if k < 0 else "start", 600)
    return svg(w, h, b + line(X(0), 0, X(0), h - 4, INK, 1.2), "Eight-week night result under each step of the plan")


def forecast(hist, run, plan, w=700, h=205):
    x0, top, bot, hi = 34, 10, h - 24, 700
    n = len(hist) + len(run)
    X = lambda i: x0 + 6 + i * (w - x0 - 130) / (n - 1)
    Y = lambda v: bot - v / hi * (bot - top)
    P = lambda pts: " ".join(f"{a:.1f},{c:.1f}" for a, c in pts)
    b = "".join(line(x0, Y(v), w - 118, Y(v)) + text(x0 - 5, Y(v) + 4, v, 10.5, MUTED, "end") for v in (0, 200, 400, 600))
    k = len(hist)
    b += line(X(k - .5), top, X(k - .5), bot, MUTED, 1, "3 3") + text(X(k - .5) + 5, bot - 6, "Forecast", 10.5, MUTED)
    for s, c, lab in ((run, NIGHT, "As they are"), (plan, FREE, "This plan")):
        b += f'<polygon points="{P([(X(k+i), Y(r["lo"])) for i, r in enumerate(s)] + [(X(k+i), Y(r["hi"])) for i, r in reversed(list(enumerate(s)))])}" fill="{c}" opacity=".16"/>'
        b += f'<polyline points="{P([(X(k+i), Y(r["mean"])) for i, r in enumerate(s)])}" fill="none" stroke="{c}" stroke-width="2.2"/>'
        b += text(X(n - 1) + 8, Y(s[-1]["mean"]) + 4, f"{lab}, {s[-1]['mean']:.0f}", 12, INK, weight=600)
    b += f'<polyline points="{P([(X(i), Y(r["n"])) for i, r in enumerate(hist)])}" fill="none" stroke="{INK}" stroke-width="1.4" stroke-linejoin="round"/>'
    for i, lab in ((0, "28 Sep"), (22, "20 Oct, Dussehra"), (41, "8 Nov, Diwali"), (k, "23 Nov"), (n - 1, "20 Dec")):
        b += line(X(i), bot, X(i), bot + 4, MUTED) + text(X(i), h - 6, lab, 10.5, MUTED, "middle")
    return svg(w, h, b, "Night orders per night since launch, with a four-week forecast")
