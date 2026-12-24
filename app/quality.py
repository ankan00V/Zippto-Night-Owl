# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import pandas as pd
import streamlit as st
import ui

log, fall, imp = (pd.read_csv(ui.ROOT / f"outputs/{n}.csv") for n in ("dq_log", "dq_waterfall", "dq_impact"))
ui.page("What was wrong with the raw data", "340,249 raw rows became 316,981 delivered orders. Each fix is counted, and each one moves a headline number if you skip it.")
cells = [("Raw rows", f"{fall.rows_after.iloc[0]:,}")] + [(n, f"−{abs(v):,}") for n, v in zip(("Duplicates", "Test orders", "Refund rows, moved", "Cancelled"), fall.change.iloc[1:])] + [("Delivered orders", f"{fall.rows_after.iloc[-1]:,}")]
ui.html('<div class="kpis">' + "".join(f'<div class="kpi{" end" if n == cells[-1][0] else ""}"><div class="l">{n}</div><div class="v">{v}</div></div>' for n, v in cells) + "</div>")
fm = lambda m, v: ui.inr(v) if "rupees" in m else f"{v:.2f}%" if "%" in m else f"{int(v):,}"
with ui.panel("cost", "What each mistake would have cost"):
    ui.table([dict(a=r.if_left_unfixed, m=r.metric.replace(", rupees", "").replace(", %", ""), g=fm(r.metric, r.correct), b=fm(r.metric, r.wrong)) for r in imp.itertuples()],
             dict(a="If you had", m="This number", b="Would read", g="Instead of"), num=("g", "b"))
with ui.panel("issues", "Every issue and its fix"):
    ui.table([dict(i=r.issue, n=f"{r.rows_affected:,}", f=r.fix) for r in log.itertuples()], dict(i="Issue", n="Raw rows", f="Fix"), num=("n",))
