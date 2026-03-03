"""
Aggregates mention counts and per-ticker metrics for the dashboard
and recommendation engine.
"""

import logging
from datetime import datetime, timezone, timedelta
from sqlalchemy import func

from storage import get_session, Mention

logger = logging.getLogger(__name__)


def get_mention_counts(hours: int = 24) -> list[dict]:
    """
    Returns list of {ticker, count} sorted by mention count descending,
    for all tickers mentioned in the last N hours.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    with get_session() as session:
        rows = (
            session.query(Mention.ticker, func.sum(Mention.mention_count).label("cnt"))
            .filter(Mention.mentioned_at >= cutoff)
            .group_by(Mention.ticker)
            .order_by(func.sum(Mention.mention_count).desc())
            .all()
        )
    return [{"ticker": r[0], "count": int(r[1])} for r in rows]


def get_mention_trend(ticker: str, days: int = 7) -> list[dict]:
    """
    Returns daily mention counts for the last N days (for sparklines).
    """
    rows = []
    now = datetime.now(timezone.utc)
    for i in range(days - 1, -1, -1):
        day_start = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        with get_session() as session:
            count = (
                session.query(func.sum(Mention.mention_count))
                .filter(
                    Mention.ticker == ticker,
                    Mention.mentioned_at >= day_start,
                    Mention.mentioned_at < day_end,
                )
                .scalar()
            ) or 0
        rows.append({"date": day_start.date(), "count": int(count)})
    return rows


def compute_technical_score(indicators: dict | None) -> float:
    """
    Convert raw technical indicators into a 0-1 score.
    """
    if not indicators:
        return 0.5  # neutral if no data

    score = 0.5
    signals = []

    # RSI signal
    rsi = indicators.get("rsi_14")
    if rsi is not None:
        if rsi < 30:
            signals.append(0.9)   # oversold = potential buy
        elif rsi < 45:
            signals.append(0.65)
        elif rsi < 55:
            signals.append(0.5)
        elif rsi < 70:
            signals.append(0.4)
        else:
            signals.append(0.15)  # overbought = caution

    # MACD signal
    macd_hist = indicators.get("macd_histogram")
    if macd_hist is not None:
        if macd_hist > 0:
            signals.append(0.65)  # bullish crossover
        else:
            signals.append(0.35)

    # Price vs SMA-20 signal
    sma_20 = indicators.get("sma_20")
    current_price = indicators.get("current_price")
    if sma_20 and current_price:
        if current_price > sma_20 * 1.02:
            signals.append(0.7)   # above MA = bullish
        elif current_price > sma_20 * 0.98:
            signals.append(0.5)
        else:
            signals.append(0.3)   # below MA = bearish

    # Volume ratio signal
    vol_ratio = indicators.get("volume_ratio")
    if vol_ratio is not None:
        if vol_ratio > 2.0:
            signals.append(0.7)   # high volume confirms move
        elif vol_ratio > 1.2:
            signals.append(0.55)
        else:
            signals.append(0.45)

    # Trend slope
    trend = indicators.get("trend_slope_30d")
    if trend is not None:
        if trend > 0.001:
            signals.append(0.7)
        elif trend > 0:
            signals.append(0.55)
        elif trend > -0.001:
            signals.append(0.45)
        else:
            signals.append(0.3)

    if signals:
        score = sum(signals) / len(signals)

    return max(0.0, min(1.0, score))
