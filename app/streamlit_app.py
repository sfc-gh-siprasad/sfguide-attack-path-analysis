import streamlit as st

st.set_page_config(page_title="Attack Path Analysis", page_icon="app/assets/icon.svg", layout="wide")

with st.sidebar:
    st.caption("Synthetic data. Illustrative logic, not production, security, or compliance advice. "
               "Not an official Snowflake product.")

st.navigation([
    st.Page("app_pages/overview.py", title="Exposure overview", icon=":material/hub:", default=True),
    st.Page("app_pages/explorer.py", title="Path explorer", icon=":material/route:"),
    st.Page("app_pages/planner.py", title="Fix planner", icon=":material/construction:"),
]).run()
