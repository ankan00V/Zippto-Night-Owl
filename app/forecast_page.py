# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import pandas as pd
import streamlit as st
import ui
from ui import NIGHT

F = ui.results("forecast")
w = F["as_run"]["weekly"][0]
ui.page("Night demand has settled at about 500 orders a night",
        "What the four weeks after the data ends should look like, 23 November to 20 December 2026. Bands show the range that should hold 80% of nights.")
with ui.panel("chart", "Night orders, actual and forecast"):
    s = st.segmented_control("Scenario", ["No change", "Everyone pays ₹25", "The memo plan"], default="No change", required=True, label_visibility="collapsed")
    r = {"N": F["as_run"], "E": F["fee_all"], "T": F["plan"]}[s[0]]
    if s[0] == "T":
        ui.html('<p class="note">₹25 for everyone, Bengaluru and Mumbai only, three night stores each. The range assumes exactly 90% of demand stays, and nobody has tested that. '
                f'If no order moved to another store it would be about {r["total"]["mean"] / .9 * .75:,.0f} orders, and if all did, {r["total"]["mean"] / .9:,.0f}.</p>')
    h, d = pd.DataFrame(F["history"]), pd.DataFrame(r["daily"])
    f = ui.fig(380, hovermode="x unified")
    f.add_scatter(x=d.day, y=d.hi, line=dict(width=0), hoverinfo="skip"); f.add_scatter(x=d.day, y=d.lo, fill="tonexty", fillcolor="rgba(27,72,232,.13)", line=dict(width=0), hoverinfo="skip")
    f.add_scatter(x=h.day, y=h.n, line=dict(color=NIGHT, width=2), name="Actual", hovertemplate="%{y:,.0f} orders")
    f.add_scatter(x=d.day, y=d["mean"], line=dict(color=NIGHT, width=2, dash="3px,3px"), name="Forecast", customdata=d[["lo", "hi"]], hovertemplate="%{y:,.0f} orders, %{customdata[0]:,.0f} to %{customdata[1]:,.0f}")
    f.add_vline(x="2026-11-22 12:00", line=dict(color=ui.MUTED, width=1.5, dash="6px,4px"))
    f.add_annotation(x="2026-11-23", y=1, yref="paper", text="Forecast", showarrow=False, xanchor="left", xshift=6)
    f.update_yaxes(rangemode="tozero")
    f.update_xaxes(tickformat="%-d %b")
    ui.show(f, "fc", alt=f"Night orders each night, then a four-week forecast of about {r['total']['mean'] / 28:,.0f} a night.")
a, b = st.columns(2, gap="small")
with a, ui.panel("weeks", "By week"):
    ui.table([dict(w=f"Week {x['week']}", m=f"{x['mean']:,.0f}", r=f"{x['lo']:,.0f} to {x['hi']:,.0f}") for x in r["weekly"]] +
             [dict(_sum=True, w="Four weeks", m=f"{r['total']['mean']:,.0f}", r=f"{r['total']['lo']:,.0f} to {r['total']['hi']:,.0f}")],
             dict(w="Week", m="Orders", r="80% range"), num=("m", "r"), stack=False)
    ui.html('<p class="note">' + ("The forecast assumes no price or store changes. " if s[0] == "N" else "") + 'Orders did not react to Dussehra or Diwali, so there is no festival effect to learn. Eight weeks cannot show other seasons.</p>')
with b, ui.panel("models", "Why a simple average", f"Five methods predicted weeks they had not seen, from three starting points. The plain average won. Its error is about what random night-to-night variation alone would give ({F['noise_floor']:.1f}%)."):
    ui.rows_chart([dict(label=x["model"], value=f"{x['mape']:.1f}%", x=x["mape"], color=NIGHT if i == 0 else "#B9BECB", hover=f"{x['mape']:.1f}% average error, {ui.pct(x['bias'], 1, True)} bias")
                   for i, x in enumerate(sorted(F["backtest"], key=lambda x: x["mape"]))], bars=True)
