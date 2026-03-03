"""Streamlit metric card helpers."""

import streamlit as st


SIGNAL_COLORS = {"BUY": "🟢", "HOLD": "🟡", "SELL": "🔴"}


def signal_card(rec: dict):
    """Render a recommendation card for a single ticker."""
    signal = rec.get("signal", "HOLD")
    icon = SIGNAL_COLORS.get(signal, "⚪")
    ticker = rec.get("ticker", "")
    name = rec.get("company_name") or ticker
    confidence = rec.get("confidence", 0.0)
    score = rec.get("composite_score", 0.5)
    rationale = rec.get("rationale", "")
    price = rec.get("current_price")
    pe = rec.get("pe_ratio")
    days_earn = rec.get("days_to_earnings")

    with st.container(border=True):
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"### {icon} {ticker}")
            st.caption(name)
        with col2:
            st.metric("Confidence", f"{confidence * 100:.0f}%")

        cols = st.columns(4)
        cols[0].metric("Score", f"{score:.2f}")
        cols[1].metric("Price", f"${price:.2f}" if price else "N/A")
        cols[2].metric("PE Ratio", f"{pe:.1f}" if pe else "N/A")
        cols[3].metric(
            "Earnings",
            f"{days_earn}d" if days_earn is not None else "N/A"
        )

        if rationale:
            st.caption(rationale)
