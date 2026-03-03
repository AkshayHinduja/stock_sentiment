"""Stock detail page: candlestick, sentiment timeline, indicator table, recommendation."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timezone, timedelta

from analysis.technical import load_prices
from nlp.ensemble_scorer import compute_ticker_sentiment
from analysis.catalyst_detector import compute_catalyst_score
from analysis.fundamentals import compute_fundamental_score
from recommendation.engine import generate_recommendation
from storage import get_session, Recommendation, TechnicalIndicator, SentimentScore
from dashboard.components.candlestick import candlestick_chart
from dashboard.components.metric_cards import signal_card


@st.cache_data(ttl=300)
def get_price_df(ticker: str) -> pd.DataFrame:
    return load_prices(ticker, days=90)


@st.cache_data(ttl=300)
def get_sentiment_timeline(ticker: str, days: int = 30) -> pd.DataFrame:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_session() as session:
        rows = (
            session.query(SentimentScore)
            .filter(
                SentimentScore.ticker == ticker,
                SentimentScore.scored_at >= cutoff,
            )
            .order_by(SentimentScore.scored_at)
            .all()
        )
    if not rows:
        return pd.DataFrame()
    data = [{"date": r.scored_at.date(), "score": r.compound_score, "model": r.model_used} for r in rows]
    df = pd.DataFrame(data)
    return df.groupby(["date", "model"])["score"].mean().reset_index()


@st.cache_data(ttl=300)
def get_latest_indicators(ticker: str) -> dict | None:
    with get_session() as session:
        row = (
            session.query(TechnicalIndicator)
            .filter_by(ticker=ticker)
            .order_by(TechnicalIndicator.computed_at.desc())
            .first()
        )
        if not row:
            return None
        return {k: getattr(row, k) for k in [
            "sma_20", "sma_50", "sma_200", "rsi_14",
            "macd_line", "macd_signal", "macd_histogram",
            "bb_upper", "bb_middle", "bb_lower",
            "volume_ratio", "trend_slope_30d", "price_vs_52w_high"
        ]}


def render(ticker: str):
    st.title(f"{ticker} — Detailed View")

    col1, col2 = st.columns([2, 1])

    with col1:
        # Price chart
        price_df = get_price_df(ticker)
        indicators = get_latest_indicators(ticker)
        if not price_df.empty:
            fig = candlestick_chart(price_df, ticker, indicators)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("No price data available yet.")

        # Sentiment timeline
        st.subheader("Sentiment Timeline")
        sent_df = get_sentiment_timeline(ticker)
        if not sent_df.empty:
            fig2 = go.Figure()
            for model in sent_df["model"].unique():
                subset = sent_df[sent_df["model"] == model]
                fig2.add_trace(go.Scatter(
                    x=subset["date"], y=subset["score"],
                    mode="lines", name=model,
                    fill="tozeroy" if model == "vader" else None,
                ))
            fig2.add_hline(y=0, line_dash="dash", line_color="grey")
            fig2.update_layout(
                height=250, template="plotly_dark",
                yaxis=dict(range=[-1, 1]),
                margin=dict(l=40, r=20, t=10, b=40),
            )
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No sentiment scores yet.")

    with col2:
        # Recommendation card
        st.subheader("Recommendation")
        rec = generate_recommendation(ticker)
        if rec:
            signal_card(rec)

        # Technical indicators table
        st.subheader("Technical Indicators")
        if indicators:
            ind_data = {
                "Indicator": ["RSI (14)", "MACD", "SMA 20", "SMA 50", "Vol Ratio", "Trend Slope"],
                "Value": [
                    f"{indicators.get('rsi_14', 0):.1f}",
                    f"{indicators.get('macd_histogram', 0):.3f}",
                    f"${indicators.get('sma_20', 0):.2f}" if indicators.get('sma_20') else "N/A",
                    f"${indicators.get('sma_50', 0):.2f}" if indicators.get('sma_50') else "N/A",
                    f"{indicators.get('volume_ratio', 1):.2f}x",
                    f"{indicators.get('trend_slope_30d', 0):.4f}",
                ],
            }
            st.dataframe(pd.DataFrame(ind_data), use_container_width=True, hide_index=True)
        else:
            st.info("No technical data yet.")

        # Fundamentals
        st.subheader("Fundamentals")
        fund = compute_fundamental_score(ticker)
        if fund.get("pe_ratio"):
            fund_data = {
                "Metric": ["PE Ratio", "Forward PE", "Profit Margin", "Sector"],
                "Value": [
                    f"{fund['pe_ratio']:.1f}" if fund.get("pe_ratio") else "N/A",
                    f"{fund['forward_pe']:.1f}" if fund.get("forward_pe") else "N/A",
                    f"{fund['profit_margin'] * 100:.1f}%" if fund.get("profit_margin") else "N/A",
                    fund.get("sector") or "N/A",
                ],
            }
            st.dataframe(pd.DataFrame(fund_data), use_container_width=True, hide_index=True)

        # Catalyst info
        catalyst = compute_catalyst_score(ticker)
        days = catalyst.get("days_to_earnings")
        if days is not None:
            st.metric("Days to Earnings", f"{days} days")
