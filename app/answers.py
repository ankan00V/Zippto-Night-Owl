# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import streamlit as st
import ui

ui.page("The 12 business questions", "Each answer sits with the query that produced it. Night is 00:00 to 04:00 IST. Since launch means orders placed from 28 September 2026.")
box = ui.panel("answers")
for a in ui.results("answers"):
    l, r = box.columns([1.05, 1], gap="large")
    with l:
        ui.html(f'<div class="qa"><span style="color:{ui.MUTED}">Question {a["n"]}</span><br>{a["question"]}</div>')
    with r:
        ans = "<br>".join(a["answer"].split("; "))
        ui.html(f'<div class="qa a">{ans}</div>')
        with st.expander("See the query"):
            st.code(a["sql"], language="sql", wrap_lines=True)
            st.dataframe(a["rows"], hide_index=True)
