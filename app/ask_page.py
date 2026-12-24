# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import logging
import os
import threading
from datetime import date
import streamlit as st
import ask
import ui

try:
    KEY = st.secrets.get("ANTHROPIC_API_KEY")
except Exception:
    KEY = None
KEY = KEY or os.environ.get("ANTHROPIC_API_KEY")
KEEP = 20  # answers kept on the page
LIMIT, DAILY = 15, 200  # Claude calls per visit and per day for everyone, because the app is public
ui.page("Ask the data", "Ask about orders, GMV, margin, on-time, refunds or repeat rate, by city, store, hour, week or test group. "
        "Every answer comes from a query on the cleaned orders, and you can read the query.")
SAMPLES = ["Which city has the worst margin per night order?", "Night orders by week for free delivery vs control", "On-time rate by hour", "Which store has the best margin at night?"]
ss = st.session_state
ss.setdefault("chat", []); ss.setdefault("calls", 0)
asked = None
with st.container():  # inside a container the box stays in the page, so the page opens at the top
    asked = st.chat_input("Ask a question about the orders", max_chars=ask.MAX_CHARS)
with st.container(horizontal=True, gap="small", key="samples"):
    for s in SAMPLES:
        if st.button(s): asked = s


@st.cache_resource
def used():
    return {}, threading.Lock()  # date: Claude calls so far, shared by every visitor


def allowed():
    """One more Claude call? A reload resets the count per visit, so the daily count is the real limit."""
    calls, lock = used()
    today = date.today().isoformat()
    with lock:
        if ss.calls >= LIMIT or calls.get(today, 0) >= DAILY:
            return False
        calls[today] = calls.get(today, 0) + 1
    ss.calls += 1
    return True


def understand(text):
    """(spec or None, unused words or a message, who read it, note on spelling)"""
    no, note = ask.refusal(text), ""
    if no and not (no[1] and KEY):
        return None, no[0], "rules", ""
    spec, unknown = ask.parse_rules(text)
    fixed, note = ask.spell(text, unknown)
    if note:
        no = ask.refusal(fixed)
        if no and not (no[1] and KEY):
            return None, no[0], "rules", note
        spec, unknown = ask.parse_rules(fixed)
    if spec and not unknown:
        return spec, [], "rules", note
    if KEY and allowed():
        try:
            s = ask.parse_claude(text, KEY)
            return s, [], "Claude", ""
        except Exception:
            pass  # fall back to the rules result below
    return spec, no[0] if no else unknown, "rules", note


SORRY = "I could not work that one out. Try one of the examples above, or word it another way."
if not ss.chat and not asked:
    asked = SAMPLES[0]  # open with a worked example
if asked:
    try:
        ss.chat.append((asked, *understand(asked)))
    except Exception:
        logging.getLogger("zippto").exception("Could not read a question")
        ss.chat.append((asked, None, SORRY, "rules", ""))
    del ss.chat[:-KEEP]
FMT = {"int": lambda v: f"{int(v):,}", "inr0": ui.inr, "inr2": lambda v: ui.inr(v, 2), "pct": lambda v: ui.pct(v, 2), "num": lambda v: f"{v:,.2f}" if v < 100 else f"{v:,.0f}", "min": lambda v: f"{v:.1f} minutes"}
nice = lambda d, v: ("No code" if v is None or v != v else ui.GROUPS.get(v, v) if d == "experiment_group" else f"{int(v):02d}:00" if d == "hr" else f"Week {int(v)}" if d == "week" else str(v).capitalize() if d == "daypart" else ("Since launch" if v else "Before launch") if d == "since_launch" else v)


def answer(i, spec, unknown, how, note):
    if note: st.caption(note)
    if spec is None:
        why = unknown if isinstance(unknown, str) else ask.hint(unknown)
        st.write(why)
        if not isinstance(unknown, str) and not why.startswith("Which"):
            st.write("Name a measure such as orders, GMV, margin, on-time, refund rate or repeat rate, then a city, week or hour if you want one.")
        return
    sql = ask.to_sql(spec)
    d = ui.q(sql)
    name, _, kind = ask.METRICS[spec.metric]
    if spec.per_date: name += " per night" if spec.daypart == "night" else " per day"
    fmt, dims = (lambda v: f"{v:,.1f}") if spec.per_date and kind == "int" else FMT[kind], list(dict.fromkeys(spec.group_by))[:2]
    if unknown:
        st.warning(f"I could not use this part: {ui.plain(ask.parts(unknown))}. So this may not be what you asked. It shows only {ask.describe(spec)}.", icon=":material/help:")
    else:
        st.caption(f"Showing {ask.describe(spec)}.")
    if d.empty or d.value.isna().all() or not d.value.any():
        shut = spec.hours and set(spec.hours) <= {4, 5}
        st.write("No orders are placed between 4 AM and 6 AM." if shut else "No orders match that. Night orders only exist from week 9.")
        return
    drawn, t = False, None
    if not dims:
        st.markdown(fmt(d.value[0]) if unknown else f"### {fmt(d.value[0])}")
    else:
        # Day against night, or free against control: name the highest and lowest inside each side
        side = next((x for x in reversed(dims) if x in ("daypart", "experiment_group")), None) if len(dims) == 2 else None
        lab = lambda r: ", ".join(str(nice(x, r[x])) for x in dims if x != side)
        for g, s in d.groupby(side) if side else [(None, d)]:
            s = s[s.value.notna()]
            if s.empty: continue
            hi, lo = s.loc[s.value.idxmax()], s.loc[s.value.idxmin()]
            st.markdown((f"{nice(side, g)}. " if side else "") + f"Highest: **{lab(hi)}** at {fmt(hi.value)}. Lowest: **{lab(lo)}** at {fmt(lo.value)}.")
        x, ordered = dims[0], dims[0] in ("week", "hr")
        second = dims[1] if len(dims) == 2 else None
        pal = {"night": ui.NIGHT, "day": ui.DAY, "free_delivery": ui.FREE, "control": ui.CONTROL}
        if second is None or d[second].isin(pal).all():
            f = ui.fig(300)
            parts = [(None, d)] if second is None else list(d.groupby(second))
            if second: ui.key(*[(nice(second, g), pal[g]) for g, _ in parts])
            for g, s in parts:
                col = pal.get(g, ui.NIGHT)
                kw = dict(x=[nice(x, v) for v in s[x]], y=s.value, customdata=[fmt(v) for v in s.value], hovertemplate="%{x}<br><b>%{customdata}</b><extra></extra>")
                if ordered:
                    f.add_scatter(mode="lines+markers", line=dict(color=col, width=2), marker=dict(size=8, color=col), **kw)
                    f.update_yaxes(rangemode="tozero")
                else:
                    f.add_bar(marker_color=col, width=.3 if second is None else None, **kw)
            f.update_yaxes(ticksuffix="%" if kind == "pct" else "")
            if kind.startswith("inr"): ui.rupee_axis(f, d.value)
            ui.show(f, f"ask{i}", alt=f"{name}: {ask.describe(spec)}.")
            drawn = True
        t = d.copy()
        for x in dims: t[x] = [nice(x, v) for v in t[x]]
        t["value"] = [fmt(v) for v in d.value]
        if "orders" in t: t["orders"] = [f"{int(v):,}" for v in t.orders]
        heads = {c: {**ask.DIMS, "value": name, "orders": "Orders"}.get(c, c) for c in t.columns if not (c == "orders" and name == "Orders")}
        t = (t.to_dict("records"), heads, [c for c in heads if c not in dims])
        if not drawn:
            with st.container(height=360 if len(d) > 8 else "content", border=False): ui.table(*t)
    with st.expander(("Numbers and query" if drawn else "Query") + (" (question read by Claude)" if how == "Claude" else "")):
        if drawn: ui.table(*t)
        st.code(sql, language="sql", wrap_lines=True)


for i, (text, spec, unknown, how, note) in reversed(list(enumerate(ss.chat))):
    with ui.panel(f"ask{i}"):
        with st.container(key=f"head_ask{i}"), st.chat_message("user", avatar=":material/person:"):
            st.write(ui.plain(text))
        with st.chat_message("assistant", avatar=":material/bedtime:"):
            try:
                answer(i, spec, unknown, how, note)
            except Exception:  # one answer that fails must not take the others down with it
                logging.getLogger("zippto").exception("Could not show an answer")
                st.write(SORRY)
ui.html('<p class="note">The language step can only choose from a fixed list of measures and filters. It cannot write its own SQL or make up a figure. The line above each answer says exactly what was counted.</p>')
