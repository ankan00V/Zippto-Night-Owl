# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import streamlit as st
import sky
import ui
from ui import DAY, NIGHT, inr, pct, q, sql_list

top = st.container()  # the sky chart is drawn here once the filters are known
# ---- filters: one row, and everything on the page obeys them ----
a, b, c, d = ui.panel("filters").columns([1.25, 1.7, 1.1, 1.0], gap="medium")
cities = a.multiselect("City", ui.CITIES, placeholder="All cities", key="f_city")
bands = b.multiselect("Hour band", ui.BANDS, placeholder="All hours", key="f_band")
w0, w1 = c.slider("Week (launch is week 9)", 1, 16, (9, 16), key="f_week")
group = d.selectbox("Experiment group", ["Both groups", "Free delivery", "Control"], key="f_group")

where = [f"week BETWEEN {w0} AND {w1}"]
if cities: where.append(f"city IN ({sql_list(cities)})")
if bands: where.append(f"hour_band IN ({sql_list(bands)})")
if group != "Both groups": where.append("experiment_group = '" + ("control" if group == "Control" else "free_delivery") + "'")
W = " AND ".join(where)
AGG = """count(*) AS orders, sum(gmv)::DOUBLE AS gmv, avg(gmv)::DOUBLE AS aov, avg(margin)::DOUBLE AS margin,
         sum(margin)::DOUBLE AS total, 100 * avg(on_time::INT)::DOUBLE AS on_time"""

k = q(f"SELECT coalesce(daypart, 'all') AS part, {AGG} FROM orders WHERE {W} GROUP BY ROLLUP (daypart)").set_index("part")
if "all" not in k.index or k.loc["all"].orders == 0:
    st.info("No orders match these filters. Night orders only exist from week 9, so widen the weeks or clear the hour band.")
    st.stop()
rep = q(f"""SELECT coalesce(daypart, 'all') AS part, 100.0 * count(*) FILTER (k >= 2) / count(*) AS r FROM (
              SELECT daypart, customer_no, count(*) AS k FROM orders WHERE {W} GROUP BY daypart, customer_no) GROUP BY daypart
            UNION ALL SELECT 'all', 100.0 * count(*) FILTER (k >= 2) / count(*) FROM (
              SELECT customer_no, count(*) AS k FROM orders WHERE {W} GROUP BY customer_no)""").set_index("part").r
has = lambda p: p in k.index

# ---- the sky chart ----
hours = q(f"SELECT hr, daypart, count(*) AS orders, avg(margin)::DOUBLE AS margin, sum(margin)::DOUBLE AS total FROM orders WHERE {W} GROUP BY ALL ORDER BY hr")
verb = lambda v: "loses" if v < 0 else "makes"
say = [f"Each {p} order {verb(k.loc[p].margin)} {inr(abs(k.loc[p].margin))}." for p in ("night", "day") if has(p)]
sub = "Contribution margin per order, by hour. Net revenue after discounts, less rider, packaging and night store cost."
if has("night"):
    sub += f" Night orders in this view add up to {inr(k.loc['night'].total)}."
clock = lambda h: f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}"
with top:
    sky.hero(dict(
        who=f"Week{f' {w0}' if w0 == w1 else f's {w0} to {w1}'}", say=say, sub=sub, night=has("night"), day=has("day"),
        nightColor=ui.NIGHT_ON_SKY, dayColor=ui.DAY_ON_SKY,
        alt="Contribution margin per order by hour of day. " + " ".join(f"{p.capitalize()} average {inr(k.loc[p].margin, 2)}." for p in ("night", "day") if has(p)),
        rows=[dict(h=int(r.hr), m=float(r.margin), n=r.daypart == "night",
                   tip=[f"{clock(r.hr)} to {clock(r.hr + 1)}", inr(r.margin, 2) + " per order", f"{r.orders:,} orders, {inr(r.total)} in total"]) for r in hours.itertuples()],
        tags=[dict(n=p.capitalize(), v=inr(k.loc[p].margin, 2), night=p == "night", top=float(hours[hours.daypart == p].margin.max())) for p in ("night", "day") if has(p)]))

# ---- KPIs ----
def tile(label, val, fn):
    subs = "".join(f'<div class="s"><i class="dot" style="background:{col}"></i>{n} <b>{fn(p)}</b></div>'
                   for p, n, col in (("night", "Night", NIGHT), ("day", "Day", DAY)) if has("night") and has("day"))
    return f'<div class="kpi"><div class="l">{label}</div><div class="v">{val}</div>{subs}</div>'
al = k.loc["all"]
g = lambda col, fmt: (lambda p: fmt(k.loc[p][col]))
ui.html('<div class="kpis">' + "".join([
    tile("Delivered orders", f"{int(al.orders):,}", g("orders", lambda v: f"{int(v):,}")),
    tile("GMV", inr(al.gmv), g("gmv", inr)),
    tile("Average order value", inr(al.aov), g("aov", inr)),
    tile("Margin per order", inr(al.margin, 1), g("margin", lambda v: inr(v, 1))),
    tile("Repeat rate", pct(rep["all"]), lambda p: pct(rep[p])),
    tile("On time", pct(al.on_time), g("on_time", pct)),
]) + '</div><p class="foot">Repeat rate is the share of customers in this view with two or more orders. Night promises 15 minutes and day promises 10, so do not compare their on-time rates directly.</p>')

# ---- trend and drill-down ----
METRIC = {"Orders": ("count(*)", lambda v: f"{int(v):,}"), "GMV": ("sum(gmv)", inr), "Margin per order": ("avg(margin)", lambda v: inr(v, 2)),
          "Average order value": ("avg(gmv)", inr), "On time": ("100*avg(on_time::INT)", pct)}
left, right = st.columns(2, gap="small")
with left, ui.panel("trend", "Week by week"):
    m = st.selectbox("Measure", list(METRIC), key="m", label_visibility="collapsed")
    expr, fmt = METRIC[m]
    t = q(f"SELECT week, daypart, ({expr})::DOUBLE AS v FROM orders WHERE {W} GROUP BY ALL ORDER BY week")
    ui.key(*[x for x in (("Night", NIGHT), ("Day", DAY)) if has(x[0].lower())])
    f = ui.fig(320, hovermode="x unified")
    for part, col in (("night", NIGHT), ("day", DAY)):
        s = t[t.daypart == part]
        f.add_scatter(x=s.week, y=s.v, mode="lines+markers", line=dict(color=col, width=2), marker=dict(size=8, color=col, line=dict(color="#fff", width=2)),
                      customdata=[fmt(v) for v in s.v], hovertemplate="%{customdata}", name=part.capitalize())
    if w0 < 9 <= w1:
        f.add_vline(x=8.5, line=dict(color=ui.MUTED, width=1.5, dash="6px,4px"))
        f.add_annotation(x=8.5, y=1, yref="paper", text="Night launch", showarrow=False, xanchor="right", xshift=-6)
    f.update_xaxes(dtick=1 if w1 - w0 < 9 else 2, title_text="Week")
    if m in ("GMV", "Margin per order", "Average order value"): ui.rupee_axis(f, t.v)
    else: f.update_yaxes(rangemode="tozero", ticksuffix="%" if m == "On time" else "")
    ui.show(f, "trend", alt=f"{m} by week, weeks {w0} to {w1}, split into night and day.")

with right:
    ss = st.session_state
    lvl_city, lvl_store = ss.get("d_city"), ss.get("d_store")
    # Clicks come from the browser, so only names that exist may reach a query
    if lvl_city and lvl_city not in (cities or ui.CITIES) or lvl_store and lvl_store not in set(ui.q("SELECT DISTINCT store_id AS s FROM orders").s):
        lvl_city = lvl_store = ss.d_city = ss.d_store = None
    only = cities[0] if len(cities) == 1 else None  # one city picked in the filter: go straight to its stores
    lvl_city = lvl_city or only

    def go(city=None, store=None):  # runs before the page redraws, so a click costs one redraw
        ss.d_city, ss.d_store = city, store

    def picked(k, chart):
        if chart:
            pts = ss[k].selection.points
            v = pts[0]["y"] if pts else None
        else:
            v = ss[k]
        if v: go(lvl_city or v, v if lvl_city else None)
    where_now = "Margin per order by city" if not lvl_city else f"Margin per order, {lvl_city} stores" if not lvl_store else f"Store {lvl_store}, {lvl_city}"
    side = ui.panel("drill", where_now)
with side:
    both = [p for p in ("Night", "Day") if has(p.lower())]
    part = both[0] if len(both) == 1 else st.segmented_control("Orders", both, key="d_part_" + "".join(both), label_visibility="collapsed", required=True, default=both[0])
    P = f"{W} AND daypart = '{part.lower()}'" + (f" AND city = '{lvl_city}'" if lvl_city else "") + (f" AND store_id = '{lvl_store}'" if lvl_store else "")
    if lvl_store or lvl_city and not only:
        with st.container(horizontal=True, gap="medium"):
            if not only: st.button("All cities", icon=":material/arrow_back:", type="tertiary", on_click=go)
            if lvl_store: st.button(f"All {lvl_city} stores", icon=":material/arrow_back:", type="tertiary", on_click=go, args=(lvl_city,))
    col = NIGHT if part == "Night" else DAY
    if not lvl_store:
        dim = "store_id" if lvl_city else "city"
        r = q(f"""SELECT {dim} AS x, count(*) AS orders, avg(margin)::DOUBLE AS margin, sum(margin)::DOUBLE AS total,
                  count(*) * 1.0 / count(DISTINCT (store_id, order_date)) AS per_day FROM orders WHERE {P} GROUP BY 1 ORDER BY margin""")
        if r.empty:
            st.info(f"No {part.lower()} orders match these filters.")
        else:
            f = ui.fig(300)
            f.add_bar(y=r.x, x=r.margin, orientation="h", marker_color=col, width=.5, text=[inr(v, 1) for v in r.margin], textposition="outside",
                      textfont=dict(color=ui.INK, size=14), cliponaxis=False,
                      customdata=list(zip(r.orders, r.per_day, [inr(t) for t in r.total])),
                      hovertemplate="<b>%{y}</b><br>%{text} per order<br>%{customdata[0]:,} orders, %{customdata[1]:.1f} per store per " + part.lower() + " in this view<br>%{customdata[2]} in total<extra></extra>")
            f.add_vline(x=0, line_color=ui.INK, line_width=1)
            span = max(abs(r.margin.min()), abs(r.margin.max()), 1)
            f.update_xaxes(showgrid=False, showticklabels=False, range=[min(0, r.margin.min()) - .4 * span, max(0, r.margin.max()) + .22 * span])
            f.update_yaxes(showgrid=False, tickfont=dict(color=ui.INK, size=14), type="category")
            kc, kp = f"drill_{lvl_city}_{part}", f"pick_{lvl_city}_{part}"
            ui.show(f, kc, on_select=lambda: picked(kc, True), selection_mode="points",
                    alt=f"Margin per {part.lower()} order by {'store' if lvl_city else 'city'}. " + " ".join(f"{n} {inr(v, 1)}." for n, v in zip(r.x, r.margin)))
            st.selectbox("Open", sorted(r.x), index=None, placeholder="Select a bar, or choose a " + ("store" if lvl_city else "city") + " here", label_visibility="collapsed", key=kp, on_change=picked, args=(kp, False))
    else:
        r = q(f"SELECT order_date AS d, count(*) AS n, avg(margin)::DOUBLE AS margin, sum(margin)::DOUBLE AS total FROM orders WHERE {P} GROUP BY 1 ORDER BY 1")
        if r.empty:
            st.info(f"This store has no {part.lower()} orders in this view.")
        else:
            f = ui.fig(270)
            f.add_bar(x=r.d, y=r.total, marker_color=col, customdata=list(zip(r.n, [inr(v) for v in r.total])),
                      hovertemplate="%{x|%a %d %b}<br><b>%{customdata[1]}</b> margin<br>%{customdata[0]} orders<extra></extra>")
            f.add_hline(y=0, line_color=ui.INK, line_width=1)
            ui.rupee_axis(f, r.total)
            ui.show(f, "store_days", alt=f"Margin earned each {part.lower()} at store {lvl_store}.")
            note = f"Margin earned each {part.lower()}."
            if group == "Both groups" and not bands:
                note += f" This store covered its costs on {int((r.total > 0).sum())} of {len(r)} {part.lower()}s."
            elif part == "Night":
                note += " The store cost is shared across every order that night, so this view carries only its part of it."
            ui.html(f'<p class="note">{note}</p>')
            with st.expander("Orders at this store"):
                o = q(f"""SELECT 'O' || lpad(order_no::VARCHAR, 7, '0') AS "Order", ts_ist AS "Placed (IST)", gmv::DOUBLE AS "GMV", discount::DOUBLE AS "Discount",
                          delivery_fee::DOUBLE AS "Fee", margin::DOUBLE AS "Margin", refund_gmv::DOUBLE AS "Refunded", delivered_minutes AS "Minutes" FROM orders WHERE {P} ORDER BY ts_ist""")
                rup = st.column_config.NumberColumn(format="₹%.2f")
                st.dataframe(o, hide_index=True, height=280, column_config={x: rup for x in ("GMV", "Discount", "Fee", "Margin", "Refunded")})

with st.expander("Margin table by hour band and city"):
    r = q(f"""SELECT coalesce(hour_band, 'All hours') AS band, coalesce(city, 'All cities') AS city, avg(margin)::DOUBLE AS m, count(*) AS n
              FROM orders WHERE {W} GROUP BY CUBE (hour_band, city)""")
    pv = r.pivot(index="band", columns="city", values="m")
    cols = [x for x in ui.CITIES + ["All cities"] if x in pv]
    order = [x for x in ui.BANDS + ["All hours"] if x in pv.index]
    ui.table([dict(band=i, **{x: inr(pv.loc[i, x], 2) for x in cols}) for i in order], {"band": "Hour band", **{x: x for x in cols}}, num=cols)
    st.download_button("Download as CSV", r.rename(columns={"m": "margin_per_order", "n": "orders"}).to_csv(index=False), "margin_by_band_and_city.csv", "text/csv")
