"""Recommendations page: all current BUY/HOLD/SELL signals."""

import streamlit as st
from datetime import datetime, timezone, timedelta

from storage import get_session, Recommendation
from sqlalchemy import func
from dashboard.components.metric_cards import signal_card


@st.cache_data(ttl=300)
def load_recommendations(signal_filter: str = "ALL") -> list[dict]:
    """Load most recent recommendation per ticker."""
    with get_session() as session:
        subq = (
            session.query(
                Recommendation.ticker,
                func.max(Recommendation.generated_at).label("latest")
            )
            .group_by(Recommendation.ticker)
            .subquery()
        )
        query = (
            session.query(Recommendation)
            .join(subq, (Recommendation.ticker == subq.c.ticker) &
                  (Recommendation.generated_at == subq.c.latest))
            .order_by(Recommendation.confidence.desc())
        )
        if signal_filter != "ALL":
            query = query.filter(Recommendation.signal == signal_filter)
        rows = query.all()

    return [
        {
            "ticker": r.ticker,
            "signal": r.signal,
            "confidence": r.confidence,
            "composite_score": r.composite_score,
            "sentiment_score": r.sentiment_score,
            "technical_score": r.technical_score,
            "fundamental_score": r.fundamental_score,
            "catalyst_score": r.catalyst_score,
            "mention_count_24h": r.mention_count_24h,
            "rationale": r.rationale,
            "generated_at": r.generated_at,
        }
        for r in rows
    ]


def render():
    st.title("Recommendations")

    col1, col2 = st.columns([3, 1])
    with col1:
        signal_filter = st.radio(
            "Filter by signal",
            ["ALL", "BUY", "HOLD", "SELL"],
            horizontal=True,
        )
    with col2:
        if st.button("Refresh"):
            st.cache_data.clear()
            st.rerun()

    recs = load_recommendations(signal_filter)

    if not recs:
        st.info("No recommendations generated yet. Configure your API keys and run the scheduler.")
        return

    st.caption(f"Showing {len(recs)} ticker(s) — sorted by confidence")

    # Score breakdown chart
    if len(recs) >= 3:
        import plotly.graph_objects as go
        import pandas as pd
        top = recs[:15]
        df = pd.DataFrame(top)
        fig = go.Figure()
        categories = ["sentiment_score", "technical_score", "fundamental_score", "catalyst_score"]
        labels = ["Sentiment", "Technical", "Fundamental", "Catalyst"]
        colors = ["#2196f3", "#ff9800", "#4caf50", "#9c27b0"]
        for cat, label, color in zip(categories, labels, colors):
            fig.add_trace(go.Bar(
                x=df["ticker"], y=df[cat],
                name=label, marker_color=color,
            ))
        fig.update_layout(
            barmode="stack",
            title="Score Breakdown (top 15)",
            template="plotly_dark",
            height=300,
            margin=dict(l=40, r=20, t=40, b=40),
            yaxis=dict(range=[0, 1]),
        )
        st.plotly_chart(fig, use_container_width=True)

    # Recommendation cards
    cols = st.columns(2)
    for i, rec in enumerate(recs):
        with cols[i % 2]:
            signal_card(rec)
