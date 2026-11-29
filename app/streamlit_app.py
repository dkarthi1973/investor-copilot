"""Streamlit entry point: names the pages in the left menu.   Run: streamlit run app/streamlit_app.py"""
from __future__ import annotations

import streamlit as st

# With st.navigation, files in pages/ appear only if listed here.
st.navigation([
    st.Page("dashboard.py", title="Dashboard", icon="📊", default=True),
    st.Page("pages/1_Monthly_review.py", title="Monthly review", icon="🗓️", url_path="Monthly_review"),
    st.Page("pages/2_User_manual.py", title="User manual", icon="📘", url_path="User_manual"),
]).run()
