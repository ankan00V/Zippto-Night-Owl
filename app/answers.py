import streamlit as st
import ui

ui.page("The 12 business questions", "Each answer sits with the query that produced it. Night is 00:00 to 04:00 IST. Since launch means orders placed from 28 September 2026.")
box = st.container(key="answers")
for a in ui.results("answers"):
    l, r = box.columns([1.05, 1], gap="large")
    with l:
        ui.html(f'<div class="qa"><span style="color:{ui.MUTED}">Question {a["n"]}</span><br>{a["question"]}</div>')
    with r:
        ans = "<br>".join(a["answer"].split("; "))
        ui.html(f'<div class="qa a">{ans}</div>')
        with st.expander("Query and full result"):
            st.code(a["sql"], language="sql")
            st.dataframe(a["rows"], hide_index=True)
