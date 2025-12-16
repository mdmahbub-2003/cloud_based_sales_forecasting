import streamlit as st
import streamlit.components.v1 as components
import os

st.set_page_config(page_title="Sales Forecaster", layout="wide")

st.title("Sales Forecaster - React UI (Static Build)")

# Path to built React app
react_build_path = os.path.join("frontend_static", "index.html")

# Load index.html content
with open(react_build_path, "r", encoding="utf-8") as f:
    react_page = f.read()

components.html(react_page, height=900, scrolling=True)
