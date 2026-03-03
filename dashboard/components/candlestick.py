"""Reusable Plotly candlestick chart with SMA overlays."""

import plotly.graph_objects as go
import pandas as pd


def candlestick_chart(df: pd.DataFrame, ticker: str, indicators: dict | None = None) -> go.Figure:
    """
    Build a candlestick chart for a ticker.

    Args:
        df: DataFrame with columns: date (index), open, high, low, close, volume
        ticker: Symbol string for the title
        indicators: Optional dict with sma_20, sma_50, sma_200 keys
    """
    fig = go.Figure()

    fig.add_trace(go.Candlestick(
        x=df.index,
        open=df["open"],
        high=df["high"],
        low=df["low"],
        close=df["close"],
        name=ticker,
        increasing_line_color="#26a69a",
        decreasing_line_color="#ef5350",
    ))

    if indicators:
        if indicators.get("sma_20"):
            close = df["close"]
            sma20 = close.rolling(20).mean()
            fig.add_trace(go.Scatter(
                x=df.index, y=sma20,
                mode="lines", name="SMA 20",
                line=dict(color="#ff9800", width=1),
            ))
        if indicators.get("sma_50"):
            sma50 = df["close"].rolling(50).mean()
            fig.add_trace(go.Scatter(
                x=df.index, y=sma50,
                mode="lines", name="SMA 50",
                line=dict(color="#2196f3", width=1),
            ))

    fig.update_layout(
        title=f"{ticker} — Price History",
        xaxis_title="Date",
        yaxis_title="Price (USD)",
        xaxis_rangeslider_visible=False,
        template="plotly_dark",
        height=400,
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig
