"""Shared theme injection for the NSQAssessment Streamlit app.

Loads the worksheet-world stylesheet once and injects it into every page so the
app shares the landing page's visual system.
"""
from pathlib import Path

import streamlit as st

_CSS_PATH = Path(__file__).resolve().parent / "app_theme.css"


@st.cache_resource
def _load_theme_css() -> str:
    return _CSS_PATH.read_text(encoding="utf-8")


def inject_theme() -> None:
    st.markdown(f"<style>{_load_theme_css()}</style>", unsafe_allow_html=True)
