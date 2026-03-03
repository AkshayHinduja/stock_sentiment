"""
Streamlit entry point.
Run with: streamlit run dashboard/app.py
(from the stock_sentiment project root with .venv activated)
"""

import sys
import os

# Ensure project root is on sys.path when launched from dashboard/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from storage.database import init_db

st.set_page_config(
    page_title="Stock Sentiment Analyzer",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize DB tables on first run
init_db()


def main():
    st.sidebar.title("📈 Stock Sentiment")
    st.sidebar.markdown("---")

    page = st.sidebar.radio(
        "Navigate",
        ["Leaderboard", "Stock Detail", "Recommendations"],
    )

    # Scheduler status indicator
    st.sidebar.markdown("---")
    st.sidebar.caption("Scheduler runs automatically when started via main.py")

    if page == "Leaderboard":
        from dashboard.pages.leaderboard import render
        render()

    elif page == "Stock Detail":
        from analysis.aggregator import get_mention_counts
        mentions = get_mention_counts(hours=168)
        tickers = [m["ticker"] for m in mentions] if mentions else []

        ticker_input = st.sidebar.text_input("Enter ticker symbol", "").upper().strip()
        if ticker_input:
            selected = ticker_input
        elif tickers:
            selected = st.sidebar.selectbox("Or pick from recent mentions", tickers)
        else:
            selected = None

        if selected:
            from dashboard.pages.stock_detail import render as detail_render
            detail_render(selected)
        else:
            st.info("Enter a ticker symbol or run the collector to see recent mentions.")

    elif page == "Recommendations":
        from dashboard.pages.recommendations import render
        render()


if __name__ == "__main__":
    main()
