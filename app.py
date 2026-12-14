"""Streamlit chat interface.  Run:  streamlit run app.py"""
import pandas as pd
import streamlit as st

import config
from chatbot import answer

st.set_page_config(page_title="IPL Data-Query Chatbot", page_icon="🏏", layout="wide")

EXAMPLES = [
    "Who has scored the most runs in IPL history?",
    "Virat Kohli runs in 2016",
    "Who won IPL 2016?",
    "CSK vs MI head to head",
    "Kohli vs Bumrah",
    "Fastest century",
    "Most sixes in 2024",
    "Who is the best player?",
]

if "history" not in st.session_state:
    st.session_state.history = []

with st.sidebar:
    st.subheader("Try asking")
    for ex in EXAMPLES:
        st.markdown(f"- {ex}")
    show_sql = st.toggle("Show generated SQL", value=True)
    st.caption(f"Question engine: {config.LLM_PROVIDER}")
    if st.button("Clear chat"):
        st.session_state.history = []
        st.rerun()

st.title("🏏 IPL Data-Query Chatbot")
st.caption(f"Ask about IPL seasons {config.FIRST_SEASON}–{config.LAST_SEASON} in plain English. "
           "Answers come only from the database.")

for r in st.session_state.history:
    with st.chat_message("user"):
        st.write(r.question)
    with st.chat_message("assistant"):
        st.markdown(r.message)
        if len(r.rows) > 1:
            st.dataframe(pd.DataFrame(r.rows, columns=r.columns), hide_index=True,
                         use_container_width=True)
        if show_sql and r.sql:
            st.code(r.sql, language="sql")
        st.caption(f"status: {r.status} · {r.elapsed:.3f}s")

if q := st.chat_input("Ask an IPL question..."):
    with st.spinner("Querying the IPL database..."):
        st.session_state.history.append(answer(q))
    st.rerun()
