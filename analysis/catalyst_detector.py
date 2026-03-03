"""
Catalyst detection: identifies upcoming earnings and news volume spikes
that could drive significant price movement.
"""

import logging
from datetime import datetime, timezone, timedelta
from sqlalchemy import func

from storage import get_session, EarningsEvent, NewsArticle, Mention

logger = logging.getLogger(__name__)


def days_to_next_earnings(ticker: str) -> int | None:
    """
    Returns number of days until the next earnings report,
    or None if no upcoming earnings are found.
    """
    now = datetime.now(timezone.utc)
    with get_session() as session:
        event = (
            session.query(EarningsEvent)
            .filter(
                EarningsEvent.ticker == ticker,
                EarningsEvent.report_date >= now,
            )
            .order_by(EarningsEvent.report_date)
            .first()
        )
    if not event:
        return None
    delta = event.report_date - now
    return max(0, delta.days)


def news_volume_spike(ticker: str, window_hours: int = 24, baseline_days: int = 7) -> float:
    """
    Compares recent news volume (last N hours) against the baseline average.
    Returns a ratio: 1.0 = normal, >2.0 = significant spike.
    """
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(hours=window_hours)
    baseline_cutoff = now - timedelta(days=baseline_days)

    with get_session() as session:
        recent_count = (
            session.query(func.count(NewsArticle.id))
            .filter(
                NewsArticle.ticker == ticker,
                NewsArticle.published_at >= recent_cutoff,
            )
            .scalar()
        ) or 0

        baseline_count = (
            session.query(func.count(NewsArticle.id))
            .filter(
                NewsArticle.ticker == ticker,
                NewsArticle.published_at >= baseline_cutoff,
                NewsArticle.published_at < recent_cutoff,
            )
            .scalar()
        ) or 0

    # Daily average from baseline period
    baseline_days_actual = baseline_days - (window_hours / 24)
    daily_avg = baseline_count / baseline_days_actual if baseline_days_actual > 0 else 0
    hourly_avg_per_window = daily_avg * (window_hours / 24)

    if hourly_avg_per_window < 1:
        return 1.0 if recent_count == 0 else float(recent_count)

    return recent_count / hourly_avg_per_window


def mention_velocity(ticker: str) -> float:
    """
    Returns the ratio of mentions in the last 24h vs the prior 24h.
    >3.0 = potential pump signal (triggers hard guard in recommendation engine).
    """
    now = datetime.now(timezone.utc)
    last_24h = now - timedelta(hours=24)
    prev_24h = last_24h - timedelta(hours=24)

    with get_session() as session:
        recent = (
            session.query(func.count(Mention.id))
            .filter(Mention.ticker == ticker, Mention.mentioned_at >= last_24h)
            .scalar()
        ) or 0

        previous = (
            session.query(func.count(Mention.id))
            .filter(
                Mention.ticker == ticker,
                Mention.mentioned_at >= prev_24h,
                Mention.mentioned_at < last_24h,
            )
            .scalar()
        ) or 0

    if previous == 0:
        return float(recent) if recent > 0 else 1.0
    return recent / previous


def score_earnings_proximity(days_to_earnings: int | None) -> float:
    """
    Earnings proximity score (0-1). Closer to earnings = higher score
    because it represents a potential catalyst.
    """
    if days_to_earnings is None:
        return 0.0
    if days_to_earnings <= 3:
        return 1.0    # imminent earnings
    if days_to_earnings <= 7:
        return 0.85
    if days_to_earnings <= 14:
        return 0.65
    if days_to_earnings <= 30:
        return 0.40
    return 0.15


def compute_catalyst_score(ticker: str) -> dict:
    """
    Compute a composite catalyst score (0-1) for the ticker.

    Returns:
        dict with keys: ticker, catalyst_score, days_to_earnings,
                        news_spike_ratio, mention_velocity
    """
    days_to_earnings = days_to_next_earnings(ticker)
    earnings_score = score_earnings_proximity(days_to_earnings)

    news_ratio = news_volume_spike(ticker)
    # Normalize news spike: ratio of 1=normal, 3+=high. Clamp to [0,1].
    news_score = min(1.0, (news_ratio - 1.0) / 2.0) if news_ratio > 1.0 else 0.0

    velocity = mention_velocity(ticker)

    # Blend earnings proximity (70%) and news spike (30%)
    catalyst_score = earnings_score * 0.70 + news_score * 0.30

    return {
        "ticker": ticker,
        "catalyst_score": catalyst_score,
        "days_to_earnings": days_to_earnings,
        "news_spike_ratio": news_ratio,
        "mention_velocity": velocity,
    }
