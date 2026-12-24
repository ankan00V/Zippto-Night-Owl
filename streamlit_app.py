# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

import logging
import sys
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parent
for p in ("app", "src"):
    if str(ROOT / p) not in sys.path:
        sys.path.insert(0, str(ROOT / p))
import ui

st.set_page_config(page_title="Zippto Night Owl", page_icon=":material/bedtime:", layout="wide")
st.html(ui.CSS)
pages = [
    st.Page("app/overview.py", title="Overview", default=True),
    st.Page("app/experiment_page.py", title="Free delivery test", url_path="experiment"),
    st.Page("app/decision.py", title="Decision", url_path="decision"),
    st.Page("app/forecast_page.py", title="Forecast", url_path="forecast"),
    st.Page("app/ask_page.py", title="Ask the data", url_path="ask"),
    st.Page("app/answers.py", title="12 answers", url_path="answers"),
    st.Page("app/quality.py", title="Data quality", url_path="quality"),
]
page = st.navigation(pages, position="top")
try:
    page.run()
    st.session_state.pop("failed", None)
except Exception:  # a visitor should never see a traceback. Reruns and stops are not Exceptions, so they pass through
    logging.getLogger("zippto").exception("The page %r failed", page.title)
    if not st.session_state.get("failed"):  # first failure: open the data again and try once more
        st.session_state.failed = True
        ui.reset()
        st.rerun()
    with ui.panel("failed", "This page did not load"):
        st.write(f"Every number is also in the [report]({ui.REPORT}). The other pages still work.")
        if st.button("Try again"):
            st.session_state.clear()
            st.rerun()
