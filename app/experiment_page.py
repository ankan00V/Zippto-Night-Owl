# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import numpy as np
import streamlit as st
import ui
from ui import CONTROL, FREE, inr, pct, q, sql_list

E = ui.results("experiment")
eff = {e["key"]: e for e in E["effects"]}
ui.page("Free delivery gave an early burst that faded",
        f"Half the users got night delivery free and half paid ₹25. Across all four cities, over eight weeks, the free group ordered {eff['orders_per_user']['lift']:.1f}% more at night. "
        "The lift shrank over the eight weeks, and by week 16 it was too small to measure.")
cities = ui.panel("filters").columns([1, 2])[0].multiselect("City", ui.CITIES, placeholder="All cities", key="x_city")
cw = f"WHERE city IN ({sql_list(cities)})" if cities else ""
aw = f"AND city IN ({sql_list(cities)})" if cities else ""
users = q(f"SELECT experiment_group AS g, sum(users)::DOUBLE AS n FROM users {cw} GROUP BY 1").set_index("g").n


def lift(d, by):
    """d has per-user sums already collapsed to group totals: s = sum x, s2 = sum x^2. Users with no orders count as zero."""
    out = []
    for w, r in d.groupby(by):
        r = r.set_index("g")
        m = {g: r.s[g] / users[g] for g in users.index}
        v = {g: (r.s2[g] / users[g] - m[g] ** 2) / (users[g] - 1) for g in users.index}
        ratio = m["free_delivery"] / m["control"]
        se = np.sqrt(v["free_delivery"] / m["control"] ** 2 + ratio ** 2 * v["control"] / m["control"] ** 2)
        out.append((w, m["free_delivery"], m["control"], 100 * (ratio - 1), 100 * (ratio - 1 - 1.96 * se), 100 * (ratio - 1 + 1.96 * se)))
    return out


wk = lift(q(f"""SELECT week, g, sum(k)::DOUBLE AS s, sum(k*k)::DOUBLE AS s2 FROM (SELECT week, experiment_group AS g, customer_no, count(*) AS k
        FROM orders WHERE daypart='night' {aw} GROUP BY ALL) GROUP BY ALL"""), "week")
tot = lift(q(f"""SELECT 1 AS x, g, sum(k)::DOUBLE AS s, sum(k*k)::DOUBLE AS s2 FROM (SELECT experiment_group AS g, customer_no, count(*) AS k
        FROM orders WHERE daypart='night' {aw} GROUP BY ALL) GROUP BY ALL"""), "x")[0]

a, b = st.columns([1.35, 1], gap="small")
with a, ui.panel("lift", "Extra night orders from free delivery, by week", f"Lift in night orders per assigned user, with 95% intervals. The dashed line is the 8-week average, {pct(tot[3], 1, True)}."):
    f = ui.fig(350)
    x, y = [w[0] for w in wk], [w[3] for w in wk]
    f.add_scatter(x=x, y=y, mode="lines+markers", line=dict(color=FREE, width=2), marker=dict(size=11, color=FREE, line=dict(color="#fff", width=2)),
                  error_y=dict(type="data", symmetric=False, array=[w[5] - w[3] for w in wk], arrayminus=[w[3] - w[4] for w in wk], color=FREE, thickness=1.5, width=0),
                  customdata=[[pct(w[3], 1, True), pct(w[4], 1, True), pct(w[5], 1, True), w[1], w[2]] for w in wk],
                  hovertemplate="Week %{x}<br><b>%{customdata[0]}</b> lift, 95% interval %{customdata[1]} to %{customdata[2]}<br>Free %{customdata[3]:.4f} and control %{customdata[4]:.4f} orders per user<extra></extra>")
    f.add_hline(y=0, line_color=ui.INK, line_width=1)
    f.add_hline(y=tot[3], line=dict(color=ui.MUTED, width=1.5, dash="6px,4px"))
    for i in (0, -1):
        f.add_annotation(x=x[i], y=y[i], text=f"<b>{pct(y[i], 0, True)}</b>", showarrow=False, xshift=30 if i == 0 else -20, yshift=8 if i == 0 else -15, font=dict(color=ui.INK, size=16))
    f.update_xaxes(dtick=1, title_text="Week", range=[8.6, 16.4]); f.update_yaxes(ticksuffix="%")
    ui.show(f, "lift", alt=f"Lift in night orders from free delivery by week. It starts at {pct(y[0], 0, True)} in week {x[0]} and ends at {pct(y[-1], 0, True)} in week {x[-1]}.")
with b, ui.panel("conv", "Users who have ordered at night", "Cumulative share of assigned users. Free delivery brought people in sooner. The control group caught up."):
    c = q(f"""SELECT g, w AS week, count(*) AS n FROM (SELECT experiment_group AS g, customer_no, min(week) AS w FROM orders
              WHERE daypart='night' {aw} GROUP BY ALL) GROUP BY ALL ORDER BY w""")
    ui.key(("Free delivery", FREE), ("Control", CONTROL))
    f = ui.fig(320, hovermode="x unified")
    for g, col in (("free_delivery", FREE), ("control", CONTROL)):
        s = c[c.g == g]
        f.add_scatter(x=s.week, y=100 * s.n.cumsum() / users[g], mode="lines+markers", name=ui.GROUPS[g], line=dict(color=col, width=2),
                      marker=dict(size=8, color=col, line=dict(color="#fff", width=2)), hovertemplate="%{y:.1f}%")
    f.update_yaxes(ticksuffix="%", rangemode="tozero"); f.update_xaxes(dtick=1, title_text="Week")
    ui.show(f, "conv", alt="Share of users who have ordered at night, by week. Free delivery starts ahead and control nearly catches up by week 16.")

l, r = st.columns([1.35, 1], gap="small")
with l, ui.panel("effects", "What changed and what did not", "Change in the free group against control, all four cities, with 95% intervals. A hollow grey dot means it could be chance after correcting for seven tests."):
    pv = lambda e: e.get("p_holm", e["p"])
    ui.rows_chart([dict(label=e["metric"].replace("Conversion: placed any night order", "Conversion").replace("Frequency: night orders per night customer", "Frequency").replace(", before store cost", "").replace(", day and night", ""),
                        value=pct(e["lift"], 1, True), x=e["lift"], lo=e["lift_lo"], hi=e["lift_hi"], color=FREE if pv(e) < .05 else "#6F7587", hollow=pv(e) >= .05,
                        hover=f"95% interval {pct(e['lift_lo'], 1, True)} to {pct(e['lift_hi'], 1, True)}") for e in E["effects"]], caption=(0, "No change"))
with r:
    m = eff["night_margin_user"]
    with st.container(key="statement", height="stretch"):
        ui.html(f'<p class="say mid">The waiver costs more than it brings in</p><p class="sub">The free group earned {inr(-m["diff"], 2)} less night margin per assigned user, before store costs. '
                f'Lift would have to reach {E["breakeven_lift"]:.0f}% to pay for itself. Even launch week reached only {E["weekly"][0]["lift"]:.0f}%.</p>')
    bal = {x["metric"]: x for x in E["balance"]}
    days, had = bal["Days since sign-up"], bal["Share who ordered at all before launch"]
    with ui.panel("fair", "Was it a fair test?"):
        ui.html(f'<p class="lede">Mostly. The groups match on size, city, past orders, GMV and margin. Two small gaps are more than chance should allow: the free group signed up {-days["diff"]:.0f} days later on average, '
                f'and {100 * had["free"]:.0f}% of it had ordered before, against {100 * had["control"]:.0f}%. Adjusting for sign-up date and past orders leaves the lift at {pct(E["adjusted"]["lift"], 1, True)}.</p>')

F = {"orders_per_user": lambda v: f"{v:.3f}", "conversion": lambda v: pct(100 * v), "frequency": lambda v: f"{v:.2f}", "day_orders": lambda v: f"{v:.3f}"}
def p(v): return "n/a" if v is None else "<0.001" if v < .001 else f"{v:.3f}"
with st.expander("All measures with intervals and p-values"):
    ui.table([dict(m=e["metric"], f=F.get(e["key"], lambda v: inr(v, 2))(e["free"]), c=F.get(e["key"], lambda v: inr(v, 2))(e["control"]),
                   l=pct(e["lift"], 1, True), i=f"{pct(e['lift_lo'], 1, True)} to {pct(e['lift_hi'], 1, True)}", p=p(e.get("p_holm", e["p"])))
              for e in E["effects"]],
             dict(m="Measure", f="Free delivery", c="Control", l="Change", i="95% interval", p="p-value"), num=("f", "c", "l", "i", "p"))
    ui.html('<p class="note">Intervals treat each user as one unit, because one user\'s orders are not independent. The p-values correct for testing seven secondary measures at once. The intervals are not adjusted, so total margin can have an interval below zero and still count as possible chance.</p>')
with st.expander("Lift by week, in numbers"):
    ui.table([dict(w=f"Week {w[0]}", f=f"{w[1]:.3f}", c=f"{w[2]:.3f}", l=pct(w[3], 1, True), i=f"{pct(w[4], 1, True)} to {pct(w[5], 1, True)}") for w in wk],
             dict(w="Week", f="Free delivery, orders per user", c="Control, orders per user", l="Lift", i="95% interval"), num=("f", "c", "l", "i"))
with st.expander("Every fairness check"):
    s = E["novelty_slope"]
    rows = [dict(c="Group sizes match a 50/50 split", r=f"{E['users']['free']:,} and {E['users']['control']:,}, p = {E['srm_p']:.2f}", v="Pass"),
            dict(c="Same city mix", r=f"p = {E['city_p']:.2f}", v="Pass")]
    rows += [dict(c=x["metric"], r=f"{x['free']:,.{3 if x['free'] < 1 else 1}f} and {x['control']:,.{3 if x['control'] < 1 else 1}f}, p = {x['p']:.3f}, standardised gap {x['smd']:+.3f}".replace("-", "−"),
                  v="Pass" if x["p"] > .05 else "Small gap") for x in E["balance"]]
    rows += [dict(c="Lift after adjusting for sign-up date, city and past orders", r=f"{pct(E['adjusted']['lift'], 1, True)}, against {pct(eff['orders_per_user']['lift'], 1, True)} unadjusted", v="No change"),
             dict(c="Lift shrinks over time (one test on each user's trend)", r=f"{s['diff']:.4f} orders per user per week, p {p(s['p'])}".replace("-", "−").replace("p <", "p < "), v="Confirmed")]
    ui.table(rows, dict(c="Check", r="Free delivery and control", v="Result"))
