"""Optional Streamlit host for the same self-contained dashboard."""
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="潮汐 · 早高峰调度", layout="wide", initial_sidebar_state="collapsed")
st.markdown('<style>.block-container{padding:0!important;max-width:100%!important}header,footer{display:none!important}</style>', unsafe_allow_html=True)
components.html((Path(__file__).parent/'results/index.html').read_text(encoding='utf8'),height=1080,scrolling=True)
