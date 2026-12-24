# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""Shared data access, formatting, styling and chart defaults."""
import json
import re
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
INK, MUTED, GRID, WASH = "#0B0B0F", "#5F6472", "#E3E5EA", "#F4F5F8"
LINE, CANVAS, BAR = "#D3D8E4", "#F1F3F9", "#FAFBFD"               # section borders, page background, section header
NAVY, NAVY_TEXT = "#12319E", "#D5DEFF"                          # the statement panel
NIGHT, DAY, NIGHT_ON_SKY, DAY_ON_SKY = "#1B48E8", "#D9730D", "#7390FF", "#E27D1C"
FREE, CONTROL = "#00897B", "#8E3B8A"
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
BANDS = ["00-04 Night", "06-11 Morning", "11-16 Midday", "16-22 Evening", "22-24 Late"]
GROUPS = {"free_delivery": "Free delivery", "control": "Control"}
FONT = "Inter Tight, Helvetica Neue, sans-serif"
SERIF = "Newsreader, 'Iowan Old Style', Georgia, serif"
NO_BAR = {"displayModeBar": False}
REPORT = "https://github.com/ankan00V/Zippto-Night-Owl/blob/main/docs/zippto_night_owl_report.pdf"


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
    try:
        return _q(sql, stamp())
    except duckdb.Error:  # a broken connection stays broken, so open a new one and ask once more
        con.clear()
        return _q(sql, stamp())


def reset():
    """Forget everything cached, so the next run reads the files again."""
    for f in (con, _q, _results):
        f.clear()


def plain(text):
    """Text typed by a visitor, shown as typed: no Markdown, links, pictures or icons."""
    return re.sub(r"([^\w\s])", lambda m: "\\" + m[1] if m[1].isascii() else m[1], " ".join(str(text).split()))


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
.stApp, [data-testid="stMain"] {{background: {CANVAS}; letter-spacing: -.01em}}
[data-testid="stHeader"] {{background: #fff; border-bottom: 1px solid {LINE}}}
.block-container {{max-width: 1360px; padding: 4.9rem 1.5rem 4rem}}
h1 {{font-weight: 320 !important; letter-spacing: -.042em; line-height: 1 !important; font-size: clamp(2.3rem, 4.3vw, 3.7rem) !important; max-width: 21ch; text-wrap: balance; padding: 0 !important}}
h2 {{font-weight: 380 !important; letter-spacing: -.03em; font-size: 1.6rem !important; line-height: 1.15 !important; padding: 0 !important; text-wrap: balance}}
.st-key-head {{padding: 1.5rem 0 1.1rem}}
.lede {{color: #33363F; max-width: 50ch; font-size: 1.12rem; line-height: 1.5; margin: 0}}
.note {{color: {MUTED}; font-size: .94rem; line-height: 1.5; max-width: 72ch; margin: 0}}

/* A section: white, bordered, with its own header bar */
[class*="st-key-panel_"] {{background: #fff; border: 1px solid {LINE}; padding: 1.25rem 1.4rem 1.3rem}}
[class*="st-key-head_"] {{width: calc(100% + 2.8rem) !important; max-width: none !important; margin: -1.25rem -1.4rem .15rem; padding: 1.05rem 1.4rem 1rem; background: {BAR}; border-bottom: 1px solid {LINE}; gap: .35rem}} [class*="st-key-head_"] [data-testid="stMarkdownContainer"] {{margin-bottom: 0}}
.st-key-panel_filters {{padding: .95rem 1.4rem 1.15rem}}
[class*="st-key-statement"] {{background: {NAVY}; border: 1px solid {NAVY}; padding: 1.9rem 1.8rem 1.8rem; justify-content: center}}
[class*="st-key-statement"] .say {{color: #fff; font-family: {SERIF}; font-weight: 320; font-size: clamp(2.1rem, 4vw, 3.5rem); line-height: 1; letter-spacing: -.042em; max-width: 22ch; text-wrap: balance; margin: 0 0 .9rem}}
[class*="st-key-statement"] .say.mid {{font-size: clamp(1.8rem, 2.6vw, 2.3rem); line-height: 1.08; letter-spacing: -.035em}}
[class*="st-key-statement"] .sub {{color: {NAVY_TEXT}; font-size: 1.05rem; line-height: 1.5; max-width: 66ch; margin: 0}}

/* Number strip. The gaps between cells are the borders, so they hold at any column count */
.kpis {{display: grid; grid-template-columns: repeat(6, 1fr); gap: 1px; background: {LINE}; border: 1px solid {LINE}}}
.kpi {{background: #fff; padding: 1.1rem 1.15rem 1.05rem; min-width: 0}} .kpi.end {{background: {NAVY}}} .kpi.end .l {{color: {NAVY_TEXT}}} .kpi.end .v {{color: #fff}}
.kpi .l {{color: {MUTED}; font-size: .94rem}} .kpi .v {{font-family: {SERIF}; font-size: clamp(1.7rem, 2.4vw, 2.25rem); font-weight: 340; letter-spacing: -.035em; line-height: 1.25; margin: .1rem 0 .1rem; color: {INK}; white-space: nowrap; font-variant-numeric: lining-nums}}
.kpi .s {{display: flex; align-items: center; font-size: .9rem; color: {MUTED}; line-height: 1.3; padding: .32rem 0; border-top: 1px solid {GRID}; font-variant-numeric: tabular-nums; white-space: nowrap}} .kpi .v + .s {{margin-top: .5rem}} .kpi .s b {{margin-left: auto; font-weight: 500; color: {INK}}}
.kpis + .foot {{background: #fff; border: 1px solid {LINE}; border-top: 0; color: {MUTED}; font-size: .9rem; line-height: 1.5; margin: 0; padding: .7rem 1.15rem}}
.dot {{display: inline-block; flex: none; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px}}
.key {{color: {MUTED}; font-size: .94rem; margin: 0}} .key span {{margin-right: 1.1rem}}

/* Rows: name, mark, value on one line. In a narrow section the mark drops below */
.rows {{container-type: inline-size; margin: -.35rem 0 -.5rem}}
.row {{display: grid; grid-template-columns: minmax(0, 15.2rem) minmax(0, 1fr) 5.4rem; column-gap: 1rem; align-items: center; min-height: 3.05rem; border-top: 1px solid {GRID}; color: {INK}; font-size: .98rem; line-height: 1.3}} .row:first-child, .row.cap + .row {{border-top: 0}}
.row > b {{text-align: right; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap}}
.tr {{position: relative; align-self: stretch}} .tr i {{position: absolute; top: 50%}}
.tr .z {{top: 0; bottom: 0; width: 1px; background: #A9AFBE}} .tr .bg {{left: 0; right: 0; height: 16px; margin-top: -8px; background: {WASH}}} .tr .br {{height: 16px; margin-top: -8px}} .tr .iv {{height: 4px; margin-top: -2px; opacity: .6}}
.tr .pt {{width: 13px; height: 13px; margin: -6.5px 0 0 -6.5px; border-radius: 50%; border: 2px solid #fff}} .tr .mk {{width: 2px; height: 28px; margin: -14px 0 0 -1px; background: {INK}}}
.row.cap {{min-height: 1.7rem; font-size: .86rem; color: {MUTED}}} .row.cap span {{position: absolute; bottom: .1rem; transform: translateX(-50%); white-space: nowrap}}
.tr[data-tip]:hover::after {{content: attr(data-tip); position: absolute; z-index: 5; left: 50%; bottom: calc(100% - .5rem); transform: translateX(-50%); width: max-content; max-width: 17rem; background: #fff; border: 1px solid {LINE}; padding: .45rem .65rem; font-size: .88rem; line-height: 1.4; box-shadow: 0 4px 14px rgba(18,30,80,.12)}}
@container (max-width: 520px) {{.row {{grid-template-columns: minmax(0, 1fr) auto; padding: .7rem 0 .55rem; row-gap: .1rem}} .row .tr {{grid-column: 1 / -1; grid-row: 2; height: 1.75rem}} .row.cap {{padding: 0; min-height: 0}} .row.cap .tr {{height: 1.5rem}} .row.cap > :not(.tr) {{display: none}}}}

table.t {{border-collapse: collapse; width: 100%; font-size: .98rem; margin: 0}}
table.t th {{text-align: left; font-weight: 500; color: {MUTED}; border-bottom: 1px solid {LINE}; padding: .1rem .8rem .6rem 0; vertical-align: bottom}}
table.t td {{border-bottom: 1px solid {GRID}; padding: .62rem .8rem .62rem 0; vertical-align: top; color: {INK}}} table.t tbody tr:last-child td {{border-bottom: 0}} table.t tbody tr:hover td {{background: {WASH}}} table.t tbody tr.sum td {{font-weight: 600}}
table.t .n {{text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; padding-left: .8rem}} table.t :is(th, td):last-child {{padding-right: 0}}
table.t .n + td:not(.n), table.t .n + th:not(.n) {{padding-left: 1.4rem}}
.scroll {{overflow-x: auto}}
.verdict {{font-family: {SERIF}; font-weight: 360; letter-spacing: -.02em; font-size: 1.5rem; line-height: 1.28; max-width: 44em; margin: 0}}
.qa {{line-height: 1.45}} .qa.a {{font-family: {SERIF}; font-weight: 360; font-size: 1.6rem; letter-spacing: -.03em; line-height: 1.22; font-variant-numeric: lining-nums}}

[data-testid="stButtonGroup"] > div {{gap: 1.5rem; width: fit-content; max-width: 100%}}
[data-testid="stButtonGroup"] button {{border: 0 !important; background: none !important; color: {MUTED}; min-height: 40px; padding: 0; box-shadow: inset 0 -1px {GRID}}} [data-testid="stButtonGroup"] button p {{color: inherit; font-weight: 500; font-size: 1rem}}
[data-testid="stButtonGroup"] button:hover {{color: {INK}}}
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[kind$="Active"] {{color: {INK} !important; box-shadow: inset 0 -2px {NIGHT}}}
[data-testid="stExpander"] details {{border: 1px solid {LINE}; background: #fff}} [data-testid="stExpander"] summary {{padding: .85rem 1.4rem; color: {MUTED}; background: none !important}} [data-testid="stExpander"] summary:hover {{color: {NIGHT}}}
[data-testid="stExpanderDetails"] {{padding: .2rem 1.4rem 1.2rem}}
[class*="st-key-panel_"] [data-testid="stExpander"] details {{border: 0; border-top: 1px solid {GRID}}} [class*="st-key-panel_"] [data-testid="stExpander"] summary {{padding: .75rem 0 .1rem}} [class*="st-key-panel_"] [data-testid="stExpanderDetails"] {{padding: .6rem 0 0}}
.st-key-samples button {{background: #fff; border-color: {LINE}}}
[class*="st-key-panel_ask"] [data-testid="stChatMessage"] {{background: none; padding: 0}} [data-testid="stChatInput"] > div {{background: #fff; border-color: {LINE}}}
.st-key-panel_answers {{padding: 0}} .st-key-panel_answers, .st-key-panel_answers [data-testid="stVerticalBlock"] {{gap: 0}} .st-key-panel_answers [data-testid="stHorizontalBlock"] {{gap: 0; border-top: 1px solid {GRID}}} .st-key-panel_answers > :first-child [data-testid="stHorizontalBlock"], .st-key-panel_answers > [data-testid="stHorizontalBlock"]:first-child {{border-top: 0}}
.st-key-panel_answers [data-testid="stColumn"] {{padding: 1.05rem 1.4rem .75rem}} .st-key-panel_answers [data-testid="stColumn"]:first-child {{background: {BAR}; border-right: 1px solid {GRID}}} .st-key-panel_answers [data-testid="stExpander"] details {{border: 0 !important}} .st-key-panel_answers [data-testid="stExpander"] summary {{padding: .35rem 0 .2rem; min-height: 0}}
@media (min-width: 1000px) {{[data-testid="stToolbar"] > div > div:first-child:not([data-testid])::before {{content: "Zippto Night Owl"; font-family: {SERIF}; font-size: 1.22rem; letter-spacing: -.03em; color: {INK}; white-space: nowrap; padding: 0 1.4rem 0 1.5rem}}}}
[data-testid="stTopNavLink"] {{background: none !important}} [data-testid="stTopNavLink"][aria-current="page"] {{box-shadow: inset 0 -2px {NIGHT}}}
:is(a, button, summary, [role=radio], [role=slider]):focus-visible {{outline: 2px solid {NIGHT} !important; outline-offset: 2px}}
[data-testid="stMain"], [data-testid="stMain"]:focus-visible {{outline: none !important; box-shadow: none}}
@media (max-width: 1100px) {{.kpis {{grid-template-columns: repeat(3, 1fr)}}}}
@media (max-width: 1000px) {{.st-key-panel_filters [data-testid="stHorizontalBlock"] {{flex-wrap: wrap}} .st-key-panel_filters [data-testid="stColumn"] {{flex: 1 1 40%; min-width: 40%}}}}
@media (max-width: 900px) {{.block-container {{padding: 4.4rem .8rem 3rem}} .st-key-head {{padding: .8rem 0 .7rem}} .kpi .v {{font-size: 1.75rem}} .verdict {{font-size: 1.3rem}}}}
@media (max-width: 640px) {{.st-key-panel_filters [data-testid="stColumn"] {{min-width: 100%}} .kpis {{grid-template-columns: repeat(2, 1fr)}} .kpi {{padding: .85rem .8rem .7rem}} .kpi .v {{font-size: 1.6rem}} .kpis + .foot {{padding: .7rem .8rem}}
  [class*="st-key-panel_"] {{padding: 1rem}} [class*="st-key-head_"] {{width: calc(100% + 2rem) !important; margin: -1rem -1rem .1rem; padding: .9rem 1rem .85rem}} [class*="st-key-statement"] {{padding: 1.3rem 1.1rem}} [data-testid="stExpander"] summary {{padding: .8rem 1rem}} [data-testid="stExpanderDetails"] {{padding: .2rem 1rem 1rem}}
  .st-key-panel_answers {{padding: 0}} .st-key-panel_answers [data-testid="stColumn"] {{padding: .8rem 1rem .7rem}} .st-key-panel_answers [data-testid="stColumn"]:first-child {{border-right: 0}}
  [data-testid="stButtonGroup"] > div {{gap: 1rem}} table.stack thead {{display: none}} table.stack tr {{display: block; border-bottom: 1px solid {GRID}; padding: .7rem 0}} table.stack tbody tr:last-child {{border-bottom: 0}} table.stack td, table.stack .n, table.stack .n + td:not(.n) {{display: flex; justify-content: space-between; gap: 1.2rem; border: 0; padding: .16rem 0; text-align: right; white-space: normal}}
  table.stack td::before {{content: attr(data-l); color: {MUTED}; text-align: left; flex: none}} table.stack td:first-child {{font-weight: 600; text-align: left}} table.stack td:first-child::before, table.stack td:empty {{display: none}}
  .st-key-head [data-testid="stHorizontalBlock"] {{gap: 1.9rem}}}}
</style>"""


def html(s):
    st.html(s)


def page(title, lede=None):
    with st.container(key="head"):
        l, r = st.columns([1.25, 1], gap="large", vertical_alignment="bottom")
        l.title(title, anchor=False)
        if lede:
            r.html(f'<p class="lede">{lede}</p>')


def panel(k, title=None, note=None, height="stretch"):
    """A bordered section with its own header bar. Use as `with ui.panel(...)`. Two side by side end at the same height."""
    box = st.container(key=f"panel_{k}", height=height)
    if title:
        with box.container(key=f"head_{k}"):
            st.header(title, anchor=False)
            if note:
                html(f'<p class="note">{note}</p>')
    return box


def key(*items):
    html('<p class="key">' + "".join(f'<span><i class="dot" style="background:{c}"></i>{n}</span>' for n, c in items) + "</p>")


def table(rows, cols, num=(), stack=True):
    """rows: list of dicts. cols: {field: header}. num: fields to right-align. stack: on a phone, show each row as a short list. Turn it off only when every column fits."""
    cls = lambda c: ' class="n"' if c in num else ""
    head = "".join(f"<th{cls(c)}>{h}</th>" for c, h in cols.items())
    body = "".join(f"<tr{' class=\"sum\"' if r.get('_sum') else ''}>" + "".join(f'<td{cls(c)} data-l="{cols[c]}">{r[c]}</td>' for c in cols) + "</tr>" for r in rows)
    html(f'<div class="scroll"><table class="t{' stack' if stack else ''}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def rows_chart(rows, bars=False, caption=None):
    """One line per item: name, mark, value. A dot with its interval, or a bar.

    rows: dicts with label, value (text), x, and optionally lo, hi, color, mark (a tick on the bar), hollow (a ring, not a dot), hover.
    caption: (x, text) printed above the marks, to name the zero line or the tick.
    """
    xs = [v for r in rows for v in (r["x"], r.get("lo"), r.get("hi"), r.get("mark"), 0) if v is not None]
    lo, hi = min(xs), max(xs)
    pad = .04 * ((hi - lo) or 1)
    lo, hi = lo - pad if lo < 0 or not bars else 0, hi + pad
    at = lambda v: 100 * (v - lo) / (hi - lo)
    bar = lambda c, a, b, col: f'<i class="{c}" style="left:{at(min(a, b)):.2f}%;width:{abs(at(b) - at(a)):.2f}%;background:{col}"></i>'
    out = ""
    if caption:
        out += f'<div class="row cap"><div></div><div class="tr"><span style="left:{at(caption[0]):.2f}%">{caption[1]}</span></div><div></div></div>'
    for r in rows:
        col, marks = r.get("color", NIGHT), ""
        if bars:
            marks += ('<i class="bg"></i>' if lo == 0 else "") + bar("br", 0, r["x"], col)
        if lo < 0:
            marks += f'<i class="z" style="left:{at(0):.2f}%"></i>'
        if not bars:
            if r.get("lo") is not None:
                marks += bar("iv", r["lo"], r["hi"], col)
            fill = f"background:#fff;box-shadow:inset 0 0 0 2.5px {col}" if r.get("hollow") else f"background:{col}"
            marks += f'<i class="pt" style="left:{at(r["x"]):.2f}%;{fill}"></i>'
        if r.get("mark") is not None:
            marks += f'<i class="mk" style="left:{at(r["mark"]):.2f}%"></i>'
        out += f'<div class="row"><div>{r["label"]}</div><div class="tr" data-tip="{r.get("hover", r["value"])}">{marks}</div><b>{r["value"]}</b></div>'
    html(f'<div class="rows">{out}</div>')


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
