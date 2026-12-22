"""Shared data access, formatting, styling and chart defaults."""
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, GRID, WASH = "#0B0B0F", "#5F6472", "#E3E5EA", "#F4F5F8"
NAVY, NAVY_TEXT = "#12319E", "#D5DEFF"                          # the statement panel
NIGHT, DAY, NIGHT_ON_SKY, DAY_ON_SKY = "#1B48E8", "#D9730D", "#7390FF", "#E27D1C"
FREE, CONTROL = "#00897B", "#8E3B8A"
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
BANDS = ["00-04 Night", "06-11 Morning", "11-16 Midday", "16-22 Evening", "22-24 Late"]
GROUPS = {"free_delivery": "Free delivery", "control": "Control"}
FONT = "Inter Tight, Helvetica Neue, sans-serif"
SERIF = "Newsreader, 'Iowan Old Style', Georgia, serif"
NO_BAR = {"displayModeBar": False}


def stamp():
    """Changes when any data or result file changes, so an update on a running server never serves old numbers."""
    return max(p.stat().st_mtime_ns for d in ("data/app", "outputs") for p in (ROOT / d).iterdir())


@st.cache_resource(max_entries=2)
def con(version):
    c = duckdb.connect()
    c.execute(f"CREATE TABLE orders AS SELECT * FROM '{ROOT}/data/app/orders.parquet'")
    c.execute(f"CREATE TABLE users AS SELECT * FROM '{ROOT}/data/app/assigned_users.csv'")
    c.execute("SET enable_external_access = false")  # queries can only read the two tables above
    c.execute("SET lock_configuration = true")
    return c


@st.cache_data(show_spinner=False, max_entries=2000)
def _q(sql, version):
    return con(version).cursor().execute(sql).df()


def q(sql: str) -> pd.DataFrame:
    return _q(sql, stamp())


@st.cache_data(show_spinner=False, max_entries=50)
def _results(name, version):
    return json.loads((ROOT / f"outputs/{name}.json").read_text())


def results(name: str):
    return _results(name, stamp())


def inr(v, d=0, sign=False):
    if v is None or pd.isna(v):
        return "n/a"
    v = 0.0 if abs(v) < 0.5 * 10 ** -d else v
    s = "−" if v < 0 else ("+" if sign and v > 0 else "")
    a = abs(v)
    if a >= 1e7: return f"{s}₹{a / 1e7:.2f} crore"
    if a >= 1e5: return f"{s}₹{a / 1e5:.2f} lakh"
    return f"{s}₹{a:,.{d}f}"


def pct(v, d=1, sign=False):
    if v is None or pd.isna(v):
        return "n/a"
    v = 0.0 if abs(v) < 0.5 * 10 ** -d else v
    return ("−" if v < 0 else "+" if sign and v > 0 else "") + f"{abs(v):.{d}f}%"


CSS = f"""<style>
.block-container {{max-width: 1360px; padding: 4.3rem 1.5rem 4rem}}
.stApp {{letter-spacing: -.01em}}
h1 {{font-weight: 320 !important; letter-spacing: -.042em; line-height: 1 !important; font-size: clamp(2.3rem, 4.3vw, 3.7rem) !important; max-width: 21ch; text-wrap: balance; padding: 0 !important}}
h2 {{font-weight: 360 !important; letter-spacing: -.03em; font-size: 1.85rem !important; line-height: 1.12 !important; padding: 2.1rem 0 .45rem !important; text-wrap: balance}}
.st-key-head {{padding: 1.8rem 0 1.7rem; border-bottom: 1px solid {GRID}; margin-bottom: .4rem}}
.lede {{color: #33363F; max-width: 50ch; font-size: 1.12rem; line-height: 1.5; margin: 0}}
.note {{color: {MUTED}; font-size: .94rem; line-height: 1.5; max-width: 72ch; margin: .1rem 0 .4rem}}
.st-key-statement {{background: {NAVY}; padding: 2rem 2rem 1.9rem}}
.st-key-statement .say {{color: #fff; font-family: {SERIF}; font-weight: 320; font-size: clamp(2.1rem, 4vw, 3.5rem); line-height: 1; letter-spacing: -.042em; max-width: 22ch; text-wrap: balance; margin: 0 0 .9rem}}
.st-key-statement .sub {{color: {NAVY_TEXT}; font-size: 1.05rem; line-height: 1.5; max-width: 66ch; margin: 0}}
.kpis {{display: grid; grid-template-columns: repeat(6, 1fr); border: solid {GRID}; border-width: 1px 0; margin: .2rem 0 .6rem}}
.kpi {{padding: 1.15rem .4rem 1.1rem 1.1rem}} .kpi:first-child {{padding-left: 0}} .kpi + .kpi {{border-left: 1px solid {GRID}}}
.kpi .l {{color: {MUTED}; font-size: .94rem}} .kpi .v {{font-family: {SERIF}; font-size: clamp(1.7rem, 2.5vw, 2.35rem); font-weight: 340; letter-spacing: -.035em; line-height: 1.25; margin: .1rem 0 .35rem; color: {INK}; white-space: nowrap; font-variant-numeric: lining-nums}}
.kpi .s {{font-size: .9rem; color: {MUTED}; line-height: 1.55; font-variant-numeric: tabular-nums; white-space: nowrap}}
.dot {{display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px}}
.key {{color: {MUTED}; font-size: .94rem; margin: 0 0 .2rem}} .key span {{margin-right: 1.1rem}}
table.t {{border-collapse: collapse; width: 100%; font-size: .98rem; margin: .4rem 0 1rem}}
table.t th {{text-align: left; font-weight: 500; color: {MUTED}; border-bottom: 1px solid {INK}; padding: .5rem .8rem .5rem 0; vertical-align: bottom}}
table.t td {{border-bottom: 1px solid {GRID}; padding: .6rem .8rem .6rem 0; vertical-align: top; color: {INK}}} table.t tbody tr:hover td {{background: {WASH}}}
table.t .n {{text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding-left: .8rem}}
table.t .n + td:not(.n), table.t .n + th:not(.n) {{padding-left: 1.4rem}}
.scroll {{overflow-x: auto}}
.verdict {{font-family: {SERIF}; font-weight: 360; letter-spacing: -.02em; font-size: 1.55rem; line-height: 1.25; max-width: 44em; border-left: 3px solid {NIGHT}; padding: .1rem 0 .1rem 1.2rem; margin: 1rem 0}}
.qa {{border-top: 1px solid {GRID}; padding-top: 1rem; line-height: 1.45}} .qa.a {{font-family: {SERIF}; font-weight: 360; font-size: 1.6rem; letter-spacing: -.03em; line-height: 1.22; font-variant-numeric: lining-nums}}
[data-testid="stButtonGroup"] > div {{gap: 1.5rem; width: fit-content; max-width: 100%}}
[data-testid="stButtonGroup"] button {{border: 0 !important; background: none !important; color: {MUTED}; min-height: 40px; padding: 0; box-shadow: inset 0 -1px {GRID}}} [data-testid="stButtonGroup"] button p {{color: inherit; font-weight: 500; font-size: 1rem}}
[data-testid="stButtonGroup"] button:hover {{color: {INK}}}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[kind$="Active"] {{color: {INK} !important; box-shadow: inset 0 -2px {NIGHT}}}
[data-testid="stExpander"] details {{border: 0; border-top: 1px solid {GRID}; background: none}} [data-testid="stExpander"] summary {{padding: .75rem 0; color: {MUTED}; background: none !important}} [data-testid="stExpander"] summary:hover {{color: {NIGHT}}}
[data-testid="stExpanderDetails"] {{padding: 0 0 1rem}}
.st-key-answers [data-testid="stExpander"] details {{border: 0}} .st-key-answers > div:first-child .qa {{border-top-color: transparent; padding-top: 0}} .st-key-answers [data-testid="stExpander"] summary {{padding: .1rem 0 .5rem; min-height: 0}} .st-key-answers [data-testid="stVerticalBlock"] {{gap: .35rem}}
.st-key-plan h2 {{padding-top: 0 !important}} .st-key-sim {{padding-top: 1.1rem}} .st-key-strip .kpis {{border-top: 0; margin-top: 0}}
@media (min-width: 1000px) {{[data-testid="stToolbar"] > div > div:first-child:not([data-testid])::before {{content: "Zippto Night Owl"; font-family: {SERIF}; font-size: 1.22rem; letter-spacing: -.03em; color: {INK}; white-space: nowrap; padding: 0 1.4rem 0 1.5rem}}}}
[data-testid="stTopNavLink"] {{background: none !important}} [data-testid="stTopNavLink"][aria-current="page"] {{box-shadow: inset 0 -2px {NIGHT}}}
:is(a, button, summary, [role=radio], [role=slider]):focus-visible {{outline: 2px solid {NIGHT} !important; outline-offset: 2px}}
[data-testid="stMain"], [data-testid="stMain"]:focus-visible {{outline: none !important; box-shadow: none}}
@media (max-width: 900px) {{.block-container {{padding: 4rem .8rem 3rem}} .kpis {{grid-template-columns: repeat(2, 1fr)}} .kpi, .kpi:first-child {{padding: .8rem .8rem}} .kpi:nth-child(odd) {{border-left: 0; padding-left: 0}} .kpi:nth-child(n+3) {{border-top: 1px solid {GRID}}}
  .st-key-statement {{padding: 1.3rem 1.1rem}} .st-key-head {{padding: .8rem 0 1.1rem}} .verdict {{font-size: 1.3rem}} .kpi .v {{font-size: 1.75rem}}}}
@media (min-width: 641px) and (max-width: 900px) {{.kpis {{grid-template-columns: repeat(3, 1fr)}} .kpi:nth-child(odd) {{border-left: 1px solid {GRID}; padding-left: .8rem}} .kpi:nth-child(3n+1) {{border-left: 0; padding-left: 0}} .kpi:nth-child(3) {{border-top: 0}}}}
@media (max-width: 640px) {{[data-testid="stButtonGroup"] > div {{gap: 1rem}} table.stack thead {{display: none}} table.stack tr {{display: block; border-bottom: 1px solid {GRID}; padding: .7rem 0}} table.stack td, table.stack .n, table.stack .n + td:not(.n) {{display: flex; justify-content: space-between; gap: 1.2rem; border: 0; padding: .16rem 0; text-align: right; white-space: normal}}
  table.stack td::before {{content: attr(data-l); color: {MUTED}; text-align: left; flex: none}} table.stack td:first-child {{font-weight: 600; text-align: left}} table.stack td:first-child::before {{display: none}}
  .st-key-head [data-testid="stHorizontalBlock"] {{gap: 1.9rem}} .st-key-answers [data-testid="stHorizontalBlock"] {{gap: .5rem}} .qa.a {{border-top: 0; padding-top: 0}}}}
</style>"""


def html(s):
    st.html(s)


def page(title, lede=None):
    with st.container(key="head"):
        l, r = st.columns([1.25, 1], gap="large", vertical_alignment="bottom")
        l.title(title, anchor=False)
        if lede:
            r.html(f'<p class="lede">{lede}</p>')


def h2(t, note=None):
    st.header(t, anchor=False)
    if note:
        html(f'<p class="note">{note}</p>')


def key(*items):
    html('<p class="key">' + "".join(f'<span><i class="dot" style="background:{c}"></i>{n}</span>' for n, c in items) + "</p>")


def table(rows, cols, num=(), stack=False):
    """rows: list of dicts. cols: {field: header}. num: fields to right-align. stack: on a phone, show each row as a short list."""
    cls = lambda c: ' class="n"' if c in num else ""
    head = "".join(f"<th{cls(c)}>{h}</th>" for c, h in cols.items())
    body = "".join("<tr>" + "".join(f'<td{cls(c)} data-l="{cols[c]}">{r[c]}</td>' for c in cols) + "</tr>" for r in rows)
    html(f'<div class="scroll"><table class="t{' stack' if stack else ''}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def side_labels(f, y, left, right):
    """Text at the two edges of the chart, on its own axis so it lines up with the page at any width."""
    for x, side, texts in ((0, "right", left), (1, "left", right)):
        f.add_scatter(x=[x] * len(y), y=y, text=texts, mode="text", textposition=f"middle {side}", textfont=dict(color=INK, size=15), xaxis="x2", hoverinfo="skip", cliponaxis=False)
    f.update_layout(xaxis2=dict(overlaying="x", range=[0, 1], visible=False, fixedrange=True))


def rows_chart(rows, k, bars=False, pad=.03):
    """One line per item: name on the left, value on the right, and the mark below them. Reads the same on a phone.

    rows: dicts with label, value (text), x, and optionally lo, hi, color, hover.
    """
    n = len(rows)
    f = fig(62 * n + 6, margin=dict(l=0, r=0, t=2, b=4))
    xs = [v for r in rows for v in (r["x"], r.get("lo"), r.get("hi"), 0) if v is not None]
    lo, hi = min(xs), max(xs); span = (hi - lo) or 1
    for i, r in enumerate(rows):
        y, col = n - 1 - i, r.get("color", NIGHT)
        if lo < 0: f.add_shape(type="line", x0=0, x1=0, y0=y - .4, y1=y, line=dict(color=INK, width=1), layer="below")
        if bars:
            f.add_shape(type="rect", x0=0, x1=r["x"], y0=y - .32, y1=y - .08, fillcolor=col, line_width=0)
        elif r.get("lo") is not None:
            f.add_shape(type="line", x0=r["lo"], x1=r["hi"], y0=y - .2, y1=y - .2, line=dict(color=col, width=3), opacity=.4)
    f.add_scatter(x=[r["x"] for r in rows], y=[n - 1.2 - i for i in range(n)], mode="markers", customdata=[r.get("hover", r["value"]) for r in rows],
                  marker=dict(size=12, color=[r.get("color", NIGHT) for r in rows], line=dict(color="#fff", width=2), opacity=0 if bars else 1),
                  hovertemplate="%{customdata}<extra></extra>")
    f.update_layout(hovermode="closest", hoverdistance=40)
    f.update_xaxes(range=[lo - pad * span if lo < 0 else 0, hi + pad * span], showticklabels=False, showline=False); f.update_yaxes(range=[-.55, n - .5], showgrid=False, showticklabels=False, showline=False)
    side_labels(f, [n - .76 - i for i in range(n)], [r["label"] for r in rows], [f"<b>{r['value']}</b>" for r in rows])
    show(f, k)


def fig(height=320, **layout):
    f = go.Figure()
    txt, grid = MUTED, GRID
    axis = dict(gridcolor=grid, zeroline=False, tickfont=dict(color=txt, size=13), title_font=dict(color=txt, size=13),
                linecolor=grid, fixedrange=True, automargin=True)
    f.update_layout(height=height, margin=dict(l=8, r=8, t=16, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(family=FONT, color=txt, size=14), showlegend=False, bargap=.35, barcornerradius=0,
                    hoverlabel=dict(bgcolor="#fff", bordercolor=GRID, font=dict(family=FONT, color=INK, size=14)),
                    separators=".,")
    f.update_xaxes(**{**axis, "showgrid": False}); f.update_yaxes(**axis, separatethousands=True, exponentformat="none")
    f.update_layout(**layout)
    return f


def rupee_axis(f, values):
    """Rupee ticks with the minus sign in front of the symbol, always including zero."""
    lo, hi = min(0, float(min(values))), max(0, float(max(values)))
    raw = (hi - lo or 1) / 5
    p = 10 ** np.floor(np.log10(raw))
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw)
    ticks = np.arange(np.floor(lo / step), np.ceil(hi / step) + 1) * step
    lab = lambda v: f"{v / 1e7:g} crore" if v >= 1e7 else f"{v / 1e5:g} lakh" if v >= 1e5 else f"{v:,.10g}"
    f.update_yaxes(tickvals=ticks, ticktext=[("−" if t < 0 else "") + "₹" + lab(abs(t)) for t in ticks], range=[ticks[0] if lo < 0 else 0, ticks[-1]])


def show(f, k, **kw):
    return st.plotly_chart(f, width="stretch", config=NO_BAR, key=k, theme=None, **kw)


def sql_list(xs):
    return ", ".join("'" + str(x).replace("'", "''") + "'" for x in xs)


def night_scale():
    """Demand response measured in the experiment: Rs 25 fee vs free, as a constant rate per rupee."""
    e = next(x for x in results("experiment")["effects"] if x["key"] == "orders_per_user")
    return np.log(e["free"] / e["control"]) / 25


def simulate(fee, stores, keep=1.0, response=None, full_discount=False, refunds=False, promo=True):
    """8-week night result if every user paid `fee`. stores: {city: open night stores}. keep: demand kept when a city closes some."""
    k = night_scale() if response is None else response
    base = q("""SELECT o.city, count(*) * max(u.all_users) / max(u.ctl) AS orders,
                  avg(0.22 * gmv)::DOUBLE AS goods, avg(discount)::DOUBLE AS discount, avg(refund_gmv)::DOUBLE AS refund
                FROM orders o JOIN (SELECT city, sum(users) AS all_users, sum(users) FILTER (experiment_group='control') AS ctl FROM users GROUP BY city) u USING (city)
                WHERE daypart='night' AND experiment_group='control' GROUP BY o.city""").set_index("city")
    out = []
    for c in CITIES:
        n = stores.get(c, 0)
        if not n:
            continue
        b = base.loc[c]
        orders = b.orders * np.exp(-k * (fee - 25)) * (keep if n < 4 else 1)
        disc = (1.0 if full_discount else 0.22) * b.discount if promo else 0
        per = b.goods - disc + fee - 58 - 7 - (b.refund if refunds else 0)
        cost = n * 56 * 2300
        out.append(dict(city=c, stores=n, orders=orders, per_night=orders / (n * 56), before=per,
                        breakeven=2300 / per if per > 0 else np.inf, total=orders * per - cost))
    return pd.DataFrame(out, columns=["city", "stores", "orders", "per_night", "before", "breakeven", "total"])
