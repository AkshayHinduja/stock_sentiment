"""Leaderboard page: top mentioned tickers with trend sparklines."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from analysis.aggregator import get_mention_counts, get_mention_trend
from storage import get_session, Recommendation


@st.cache_data(ttl=300)
def load_mention_counts(hours: int = 24) -> list[dict]:
    return get_mention_counts(hours=hours)


@st.cache_data(ttl=300)
def load_latest_recs() -> dict:
    """Return most recent recommendation per ticker keyed by ticker symbol."""
    with get_session() as session:
        from sqlalchemy import func
        subq = (
            session.query(
                Recommendation.ticker,
                func.max(Recommendation.generated_at).label("latest")
            )
            .group_by(Recommendation.ticker)
            .subquery()
        )
        rows = (
            session.query(Recommendation)
            .join(subq, (Recommendation.ticker == subq.c.ticker) &
                  (Recommendation.generated_at == subq.c.latest))
            .all()
        )
        return {r.ticker: r for r in rows}


def render():
    st.title("Top Mentioned Tickers")

    time_window = st.selectbox("Time window", ["24 hours", "48 hours", "7 days"], index=0)
    hours_map = {"24 hours": 24, "48 hours": 48, "7 days": 168}
    hours = hours_map[time_window]

    mentions = load_mention_counts(hours=hours)
    recs = load_latest_recs()

    if not mentions:
        st.info("No ticker mentions found yet. Run the collector to start ingesting data.")
        return

    SIGNAL_COLORS = {"BUY": "🟢", "HOLD": "🟡", "SELL": "🔴", None: "⚪"}

    rows = []
    for item in mentions[:50]:
        ticker = item["ticker"]
        rec = recs.get(ticker)
        rows.append({
            "Ticker": ticker,
            "Mentions": item["count"],
            "Signal": SIGNAL_COLORS.get(rec.signal if rec else None, "⚪") + (f" {rec.signal}" if rec else " —"),
            "Score": f"{rec.composite_score:.2f}" if rec else "—",
            "Confidence": f"{rec.confidence * 100:.0f}%" if rec else "—",
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Sparkline section
    st.subheader("7-Day Mention Trends")
    top_5 = [m["ticker"] for m in mentions[:5]]
    cols = st.columns(len(top_5))
    for col, ticker in zip(cols, top_5):
        trend = get_mention_trend(ticker, days=7)
        trend_df = pd.DataFrame(trend)
        fig = go.Figure(go.Scatter(
            x=trend_df["date"], y=trend_df["count"],
            mode="lines+markers", fill="tozeroy",
            line=dict(color="#2196f3", width=2),
        ))
        fig.update_layout(
            title=ticker, height=150,
            margin=dict(l=5, r=5, t=30, b=5),
            xaxis=dict(showticklabels=False),
            template="plotly_dark",
        )
        col.plotly_chart(fig, use_container_width=True)
