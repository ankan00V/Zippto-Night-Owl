import numpy as np
import streamlit as st
import ui
from ui import NIGHT, inr, pct

X = ui.results("economics")
s = X["scenarios"]
P3 = X["plan3"]
ui.page("The night pays its way in two cities, with fewer stores open",
        "Running a night store costs ₹2,300 a night, whether or not anyone orders. With everyone paying ₹25 for delivery, it needs about 37 orders a night to cover that. "
        "The plan below is the one in the memo. Move the controls to test another.")

L, R = st.container(key="sim").columns([1, 1.9], gap="large")
with L.container(key="plan"):
    ui.h2("The plan")
    fee = st.slider("Night delivery fee, everyone pays", 0, 100, 25, 5, format="₹%d")
    st.markdown("Night stores open")
    c = [*st.columns(2), *st.columns(2)]  # two rows, so the order holds on a phone
    default = {"Bengaluru": 3, "Mumbai": 3, "Gurugram": 0, "Hyderabad": 0}
    stores = {x: c[i].number_input(x, 0, 4, default[x], key=f"n_{x}") for i, x in enumerate(ui.CITIES)}
    keep = st.slider("Demand kept in a city that closes some stores", 40, 100, 90, 5, format="%d%%",
                     help="An assumption. Nobody has tried running fewer night stores. If no order moves, a city keeps 75% with three stores, 50% with two and 25% with one. The hint that orders do move: a customer's next night order goes to the same store 25% of the time, which is what chance gives with four stores.") / 100
    react = st.selectbox("How customers react to the fee", ["As the 8-week test measured", "No reaction, as in week 16"])
    with st.expander("Stricter accounting"):
        fd = st.checkbox("Zippto pays promo discounts in full", help="The cost sheet charges only 22% of each discount.")
        rf = st.checkbox("Refunded orders lose their full value", help="The cost sheet leaves refunds out of margin.")
        promo = not st.checkbox("Stop the NIGHT15 promo", help="Assumes order volume does not change.")
k = None if react.startswith("As") else 0.0
r = ui.simulate(fee, stores, keep, k, fd, rf, promo)
total = r.total.sum() if len(r) else 0.0
# Nights as they ran, counted the same way as the plan
ran = ui.q(f"SELECT sum(margin - {0.78 if fd else 0} * discount - {1 if rf else 0} * refund_gmv)::DOUBLE AS m FROM orders WHERE daypart = 'night'").m[0]
with R:
    with st.container(key="statement"):
        head = f"This plan {'makes' if total >= 0 else 'loses'} {inr(abs(total)).replace(" ", "&nbsp;")} over 8&nbsp;weeks." if len(r) else "Nights are closed everywhere."
        ui.html(f'<p class="say">{head}</p><p class="sub">Nights as they ran lost {inr(-ran)} in the same period, so this plan is {inr(abs(total - ran))} '
                f'{"better" if total >= ran else "worse"}. Demand comes from the control group, scaled to all 42,000 users.</p>')
    if len(r):
        ui.h2("Orders per store per night, against break-even")
        f = ui.fig(74 * len(r) + 26, margin=dict(l=0, r=0, t=2, b=4))
        fin = r.breakeven[np.isfinite(r.breakeven)]
        top = max(r.per_night.max(), fin.max() if len(fin) else 0) * 1.12
        for i, x in enumerate(r.itertuples()):
            y = len(r) - 1 - i
            f.add_shape(type="rect", x0=0, x1=top, y0=y - .3, y1=y - .04, fillcolor=ui.WASH, line_width=0)
            f.add_shape(type="rect", x0=0, x1=x.per_night, y0=y - .3, y1=y - .04, fillcolor=NIGHT, line_width=0)
            if np.isfinite(x.breakeven):
                f.add_shape(type="line", x0=x.breakeven, x1=x.breakeven, y0=y - .38, y1=y + .04, line=dict(color=ui.INK, width=2.5))
        if len(fin):
            f.add_annotation(x=r.breakeven.iloc[-1], y=-.38, yanchor="top", text=f"Break-even {r.breakeven.iloc[-1]:.0f}", showarrow=False, font=dict(color=ui.INK))
        f.add_scatter(x=r.per_night, y=[len(r) - 1.17 - i for i in range(len(r))], mode="markers", marker=dict(size=20, opacity=0),
                      customdata=list(zip([inr(v, 2) for v in r.before], [f"{b:.1f}" if np.isfinite(b) else "no volume" for b in r.breakeven], [inr(t) for t in r.total], r.city)),
                      hovertemplate="<b>%{customdata[3]}</b><br>%{x:.1f} orders per store per night<br>Break-even at %{customdata[1]}<br>%{customdata[0]} per order before store cost<br>%{customdata[2]} over 8 weeks<extra></extra>")
        f.update_xaxes(range=[0, top], showgrid=False, showticklabels=False, showline=False)
        f.update_yaxes(showticklabels=False, showgrid=False, showline=False, range=[-.75, len(r) - .5])
        ui.side_labels(f, [len(r) - .76 - i for i in range(len(r))], [f"{x.city}, {x.stores} store{'s' * (x.stores > 1)}, <b>{x.per_night:.1f}</b> orders" for x in r.itertuples()],
                       [f"<b>{inr(x.total, sign=True)}</b>" for x in r.itertuples()])
        ui.show(f, "be")
        with st.expander("Numbers by city"):
            ui.table([dict(c=x.city, s=x.stores, o=f"{x.orders:,.0f}", b=inr(x.before, 2), t=inr(x.total)) for x in r.itertuples()],
                     dict(c="City", s="Night stores", o="Orders, 8 weeks", b="Margin per order before store cost", t="Result, 8 weeks"), num=("s", "o", "b", "t"))
        load = {x["city"]: x for x in X["max_orders_store_night"]}
        for x in r.itertuples():
            if x.per_night > load[x.city]["p95"]:
                st.warning(f"{x.city} would average {x.per_night:.0f} orders per store every night. Only 1 night in 20 has passed {load[x.city]['p95']:.0f} there, and the busiest reached {load[x.city]['mx']}. "
                           "Nobody knows if stores can hold that.", icon=":material/warning:")
        if fee > 25 and k is None:
            ui.html('<p class="note">The test compared ₹0 with ₹25. Above ₹25 this carries the same response forward, which nobody has tested.</p>')

GREY, by, o = "#8A90A0", P3["by_keep"], X["options"]
hue = lambda v: NIGHT if v >= 0 else GREY
a, b = st.columns(2, gap="large")
with a:
    ui.h2("How sure are we?", "Result over 8 weeks with a 95% interval. The last three rows are the memo plan at different levels of demand kept.")
    plans = [("Nights as they ran", s[0]), ("Four cities, everyone pays ₹25", s[1]), ("Two cities, four stores each", s[2]), ("Two cities, three stores, all kept", by[0]),
             ("Two cities, three stores, 90% kept", by[1]), ("Two cities, three stores, 75% kept", by[2])]
    ui.rows_chart([dict(label=n, value=inr(x["margin"]), x=x["margin"], lo=x.get("lo"), hi=x.get("hi"), color=hue(x["margin"]),
                        hover=f"<b>{inr(x['margin'])}</b><br>" + (f"95% interval {inr(x['lo'])} to {inr(x['hi'])}" if "lo" in x else "Observed")) for n, x in plans], "sure")
with b:
    ui.h2("How many night stores?", f"The dot is 90% of orders staying. The line runs from none of the displaced orders moving to all. Three beat four if {P3['beats_four_above']:.0f}% stay.")
    pick = [x for x in o if x["keep90"] is None or x["load90"][x["cities"][0]] < 80 and not (x["cities"][0] == "Gurugram" and x["stores"] == 3)]
    at = lambda x: x["none_move"] if x["keep90"] is None else x["keep90"]
    ui.rows_chart([dict(label=f"{' and '.join(x['cities'])}, {x['stores']} each", value=inr(at(x)), x=at(x), lo=x["none_move"], hi=x["all_move"], color=hue(at(x)),
                        hover=f"<b>{inr(at(x))}</b><br>{inr(x['none_move'])} if no order moves, {inr(x['all_move'])} if all do") for x in pick], "stores")
    ui.html('<p class="note">Two each could earn more, but every store would have to carry more orders a night than almost any has managed. If three hold up, two is the next test.</p>')

a, b = st.columns(2, gap="large")
worst = X["bases"][-1]
with a:
    ui.h2("The answer depends on how you count", "The memo plan, 90% of demand kept, under four ways of counting cost.")
    ui.rows_chart([dict(label=x["basis"].replace(", refunded goods lose their margin", ", refunds lose margin").replace("Zippto pays promo discounts in full", "Promo discounts in full"), value=inr(x["three90"]), x=x["three90"], color=hue(x["three90"])) for x in X["bases"]], "bases", bars=True)
with b:
    ui.h2("It beats today on every count")
    ui.html(f'<p class="verdict">Counted the strictest way, the plan loses {inr(-worst["three90"])}. The same two cities lost {inr(-worst["actual_bm"])} as they ran, '
            f'so it is still {inr(worst["three90"] - worst["actual_bm"])} better.</p>')
with st.expander("All the numbers behind these charts"):
    rows = [dict(n=x["name"].replace("Rs ", "₹"), m=inr(x["margin"]), i=f"{inr(x['lo'])} to {inr(x['hi'])}" if "lo" in x else "Observed") for x in s]
    name = {1.0: "all demand kept", .9: "90% of demand kept", .75: "no displaced order moves to another store"}
    rows += [dict(n=f"₹25 fee, Bengaluru and Mumbai on three stores each, {name[x['keep']]}", m=inr(x["margin"]), i=f"{inr(x['lo'])} to {inr(x['hi'])}") for x in by]
    ui.table(rows, dict(n="Plan", m="Result", i="95% interval"), num=("m", "i"))
    ui.html('<p class="note">Intervals come from resampling control-group users 2,000 times. They do not cover the demand assumption, so it is shown as separate rows.</p>')
    ui.table([dict(c=" and ".join(x["cities"]), n=x["stores"], a=inr(x["none_move"]), k=inr(x["keep90"]) if x["keep90"] is not None else "", z=inr(x["all_move"]) if x["stores"] < 4 else "",
                   l=" and ".join(f"{v:.0f}" for v in x["load90"].values()) if x["load90"] else "") for x in o],
             dict(c="Cities", n="Stores in each", a="If no order moves", k="If 90% stay", z="If all move", l="Orders per store at 90%"), num=("n", "a", "k", "z", "l"))
    ui.table([dict(b=x["basis"], a=inr(x["actual_bm"]), f=inr(x["four"]), n=inr(x["three75"]), t=inr(x["three90"]), e=f"{x['breakeven']:.0f}") for x in X["bases"]],
             dict(b="Accounting, Bengaluru and Mumbai", a="As they ran, half free", f="Four stores each", n="Three, no order moves", t="Three, 90% stay", e="Break-even orders per store"), num=("a", "f", "n", "t", "e"))
