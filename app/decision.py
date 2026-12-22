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

L, R = st.columns([1, 1.9], gap="large")
with L:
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
        f = ui.fig(90 + 62 * len(r))
        r = r.iloc[::-1]
        top = max(r.per_night.max(), r.breakeven[np.isfinite(r.breakeven)].max() if np.isfinite(r.breakeven).any() else 0) * 1.2
        f.add_bar(y=r.city, x=r.per_night, orientation="h", marker_color=NIGHT, width=.36, text=[f"{v:.1f}" for v in r.per_night], textposition="outside", textfont=dict(color=ui.INK, size=15),
                  customdata=list(zip([inr(v, 2) for v in r.before], [f"{b:.1f}" if np.isfinite(b) else "no volume" for b in r.breakeven], [inr(t) for t in r.total])),
                  hovertemplate="<b>%{y}</b><br>%{x:.1f} orders per store per night<br>Break-even at %{customdata[1]}<br>%{customdata[0]} per order before store cost<br>%{customdata[2]} over 8 weeks<extra></extra>")
        for i, b in enumerate(r.breakeven):
            if np.isfinite(b):
                f.add_shape(type="line", x0=b, x1=b, y0=i - .38, y1=i + .38, line=dict(color=ui.INK, width=2.5))
        if np.isfinite(r.breakeven.iloc[-1]):
            f.add_annotation(x=r.breakeven.iloc[-1], y=len(r) - 1 + .42, text=f"Break-even {r.breakeven.iloc[-1]:.1f}", showarrow=False, yshift=10, font=dict(color=ui.INK))
        f.update_xaxes(range=[0, top], showgrid=False, showticklabels=False)
        f.update_yaxes(tickfont=dict(color=ui.INK, size=15), showgrid=False, range=[-.6, len(r) - .2])
        ui.show(f, "be")
        r = r.iloc[::-1]
        ui.table([dict(c=x.city, s=x.stores, o=f"{x.orders:,.0f}", b=inr(x.before, 2), t=inr(x.total)) for x in r.itertuples()],
                 dict(c="City", s="Night stores", o="Orders, 8 weeks", b="Margin per order before store cost", t="Result, 8 weeks"), num=("s", "o", "b", "t"))
        load = {x["city"]: x for x in X["max_orders_store_night"]}
        for x in r.itertuples():
            if x.per_night > load[x.city]["p95"]:
                st.warning(f"{x.city} would average {x.per_night:.0f} orders per store every night. Only 1 night in 20 has passed {load[x.city]['p95']:.0f} there, and the busiest reached {load[x.city]['mx']}. "
                           "Nobody knows if stores can hold that.", icon=":material/warning:")
        if fee > 25 and k is None:
            ui.html('<p class="note">The test compared ₹0 with ₹25. Above ₹25 this carries the same response forward, which nobody has tested.</p>')

ui.h2("How sure are we?", "Totals over the 8 weeks. Intervals come from resampling control-group users 2,000 times. They do not cover the demand assumption, so it is shown as separate rows.")
rows = [dict(n=x["name"].replace("Rs ", "₹"), m=inr(x["margin"]), i=f"{inr(x['lo'])} to {inr(x['hi'])}" if "lo" in x else "Observed") for x in s]
name = {1.0: "all demand kept", .9: "90% of demand kept", .75: "no displaced order moves to another store"}
rows += [dict(n=f"₹25 fee, Bengaluru and Mumbai on three stores each, {name[x['keep']]}", m=inr(x["margin"]), i=f"{inr(x['lo'])} to {inr(x['hi'])}") for x in P3["by_keep"]]
ui.table(rows, dict(n="Plan", m="Result", i="95% interval"), num=("m", "i"))
ui.h2("How many night stores should stay open?", f"Three beat four as long as at least {P3['beats_four_above']:.0f}% of orders stay. Two could earn more, but each would have to carry more orders every night "
      "than almost any store has managed so far. If three hold up, two is the next test.")
ui.table([dict(c=" and ".join(o["cities"]), n=o["stores"], a=inr(o["none_move"]), k=inr(o["keep90"]) if o["keep90"] is not None else "", z=inr(o["all_move"]) if o["stores"] < 4 else "",
               l=" and ".join(f"{v:.0f}" for v in o["load90"].values()) if o["load90"] else "") for o in X["options"]],
         dict(c="Cities", n="Stores in each", a="If no order moves", k="If 90% stay", z="If all move", l="Orders per store at 90%"), num=("n", "a", "k", "z", "l"))
ui.h2("The answer depends on how you count", "The cost sheet is the kindest of four reasonable ways to count. All figures are for Bengaluru and Mumbai.")
ui.table([dict(b=x["basis"], a=inr(x["actual_bm"]), f=inr(x["four"]), n=inr(x["three75"]), t=inr(x["three90"]), e=f"{x['breakeven']:.0f}") for x in X["bases"]],
         dict(b="Accounting", a="As they ran, half free", f="Four stores each", n="Three, no order moves", t="Three, 90% stay", e="Break-even orders per store"), num=("a", "f", "n", "t", "e"))
