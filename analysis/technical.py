"""
Technical indicator computation using pandas on stored OHLCV data.
Computes SMA, RSI, MACD, Bollinger Bands, and trend slope.
"""

import logging
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta

from storage import get_session, StockPrice, TechnicalIndicator

logger = logging.getLogger(__name__)


def load_prices(ticker: str, days: int = 200) -> pd.DataFrame:
    """Load stored price history into a DataFrame sorted by date."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_session() as session:
        rows = (
            session.query(StockPrice)
            .filter(StockPrice.ticker == ticker, StockPrice.price_date >= cutoff)
            .order_by(StockPrice.price_date)
            .all()
        )
    if not rows:
        return pd.DataFrame()

    data = {
        "date": [r.price_date for r in rows],
        "open": [r.open_price for r in rows],
        "high": [r.high_price for r in rows],
        "low": [r.low_price for r in rows],
        "close": [r.close_price for r in rows],
        "volume": [r.volume for r in rows],
    }
    df = pd.DataFrame(data).set_index("date").sort_index()
    return df


def compute_rsi(series: pd.Series, period: int = 14) -> float:
    """Compute RSI for the most recent data point."""
    if len(series) < period + 1:
        return 50.0  # neutral default

    delta = series.diff().dropna()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, float("inf"))
    rsi = 100 - (100 / (1 + rs))
    return float(rsi.iloc[-1]) if not rsi.empty else 50.0


def compute_macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """Returns (macd_line, signal_line, histogram) for most recent point."""
    if len(series) < slow:
        return 0.0, 0.0, 0.0

    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line

    return (
        float(macd_line.iloc[-1]),
        float(signal_line.iloc[-1]),
        float(histogram.iloc[-1]),
    )


def compute_bollinger_bands(series: pd.Series, period: int = 20, std_dev: float = 2.0) -> tuple:
    """Returns (upper, middle, lower) Bollinger Bands for most recent point."""
    if len(series) < period:
        price = float(series.iloc[-1]) if not series.empty else 0.0
        return price, price, price

    sma = series.rolling(window=period).mean()
    std = series.rolling(window=period).std()
    upper = sma + std_dev * std
    lower = sma - std_dev * std

    return (
        float(upper.iloc[-1]),
        float(sma.iloc[-1]),
        float(lower.iloc[-1]),
    )


def compute_trend_slope(series: pd.Series, period: int = 30) -> float:
    """
    Linear regression slope of closing prices over the last N days.
    Normalized by mean price so it's comparable across tickers.
    """
    if len(series) < 5:
        return 0.0

    recent = series.iloc[-period:].dropna()
    if len(recent) < 5:
        return 0.0

    x = np.arange(len(recent))
    slope = float(np.polyfit(x, recent.values, 1)[0])
    mean_price = float(recent.mean())
    return slope / mean_price if mean_price != 0 else 0.0


def compute_and_save_indicators(ticker: str) -> dict | None:
    """
    Compute all technical indicators for a ticker and persist them.

    Returns the computed indicator dict, or None if insufficient data.
    """
    df = load_prices(ticker)
    if df.empty or len(df) < 20:
        logger.warning(f"Insufficient price data for {ticker} ({len(df)} rows)")
        return None

    close = df["close"]
    volume = df["volume"]
    current_close = float(close.iloc[-1])

    sma_20 = float(close.rolling(20).mean().iloc[-1]) if len(close) >= 20 else None
    sma_50 = float(close.rolling(50).mean().iloc[-1]) if len(close) >= 50 else None
    sma_200 = float(close.rolling(200).mean().iloc[-1]) if len(close) >= 200 else None

    rsi = compute_rsi(close)
    macd_line, macd_signal, macd_hist = compute_macd(close)
    bb_upper, bb_middle, bb_lower = compute_bollinger_bands(close)

    vol_sma_20 = float(volume.rolling(20).mean().iloc[-1]) if len(volume) >= 20 else None
    current_vol = float(volume.iloc[-1])
    volume_ratio = current_vol / vol_sma_20 if vol_sma_20 and vol_sma_20 > 0 else 1.0

    trend_slope = compute_trend_slope(close)

    # Price vs 52-week high (need ~252 trading days ≈ 365 calendar days)
    df_year = load_prices(ticker, days=365)
    if not df_year.empty:
        high_52w = float(df_year["high"].max())
        price_vs_52w = ((current_close - high_52w) / high_52w * 100) if high_52w > 0 else 0.0
    else:
        price_vs_52w = 0.0

    indicators = dict(
        ticker=ticker,
        sma_20=sma_20,
        sma_50=sma_50,
        sma_200=sma_200,
        rsi_14=rsi,
        macd_line=macd_line,
        macd_signal=macd_signal,
        macd_histogram=macd_hist,
        bb_upper=bb_upper,
        bb_lower=bb_lower,
        bb_middle=bb_middle,
        volume_sma_20=vol_sma_20,
        volume_ratio=volume_ratio,
        price_vs_52w_high=price_vs_52w,
        trend_slope_30d=trend_slope,
    )

    with get_session() as session:
        session.add(TechnicalIndicator(**indicators))

    logger.debug(f"Technical indicators computed for {ticker}")
    return indicators
