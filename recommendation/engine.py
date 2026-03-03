"""
Recommendation engine.
Combines sentiment, technical, fundamental, and catalyst scores
into a final BUY / HOLD / SELL signal with a confidence rating.
"""

import logging
from datetime import datetime, timezone

from storage import get_session, Recommendation, TechnicalIndicator
from nlp.ensemble_scorer import compute_ticker_sentiment
from analysis.fundamentals import compute_fundamental_score
from analysis.catalyst_detector import compute_catalyst_score
from analysis.aggregator import get_mention_counts, compute_technical_score
from recommendation.weights import (
    WEIGHT_SENTIMENT, WEIGHT_TECHNICAL, WEIGHT_FUNDAMENTAL, WEIGHT_CATALYST,
    BUY_THRESHOLD, SELL_THRESHOLD,
    PE_EXTREME_GUARD, PE_EXTREME_PENALTY,
    MENTION_VELOCITY_GUARD, MENTION_VELOCITY_CAP,
    RSI_OVERBOUGHT_GUARD, RSI_OVERBOUGHT_PENALTY,
)

logger = logging.getLogger(__name__)


def _get_latest_indicators(ticker: str) -> dict | None:
    """Fetch the most recently computed technical indicators for a ticker."""
    with get_session() as session:
        row = (
            session.query(TechnicalIndicator)
            .filter_by(ticker=ticker)
            .order_by(TechnicalIndicator.computed_at.desc())
            .first()
        )
        if not row:
            return None
        return {
            "rsi_14": row.rsi_14,
            "macd_histogram": row.macd_histogram,
            "sma_20": row.sma_20,
            "volume_ratio": row.volume_ratio,
            "trend_slope_30d": row.trend_slope_30d,
        }


def _build_rationale(
    signal: str,
    sentiment: dict,
    technicals: dict | None,
    fundamentals: dict,
    catalyst: dict,
    guards_applied: list[str],
) -> str:
    parts = [f"Signal: {signal}."]

    if sentiment["reddit_post_count"] > 0:
        direction = "positive" if sentiment["vader_score"] > 0 else "negative"
        parts.append(
            f"Reddit sentiment is {direction} ({sentiment['reddit_post_count']} posts scored)."
        )

    if technicals:
        rsi = technicals.get("rsi_14")
        if rsi:
            if rsi < 30:
                parts.append(f"RSI {rsi:.0f} — oversold territory.")
            elif rsi > 70:
                parts.append(f"RSI {rsi:.0f} — overbought, proceed with caution.")

    pe = fundamentals.get("pe_ratio")
    if pe:
        if pe < 15:
            parts.append(f"PE {pe:.1f} — attractively valued.")
        elif pe > 50:
            parts.append(f"PE {pe:.1f} — expensive valuation.")

    days = catalyst.get("days_to_earnings")
    if days is not None and days <= 14:
        parts.append(f"Earnings in {days} day(s) — potential catalyst.")

    if guards_applied:
        parts.append(f"Guards applied: {', '.join(guards_applied)}.")

    return " ".join(parts)


def generate_recommendation(ticker: str) -> dict | None:
    """
    Full pipeline: gather all sub-scores, apply weights + hard guards,
    produce and persist a BUY/HOLD/SELL recommendation.

    Returns the recommendation dict, or None if insufficient data.
    """
    # Gather sub-scores
    sentiment = compute_ticker_sentiment(ticker)
    fundamentals = compute_fundamental_score(ticker)
    catalyst = compute_catalyst_score(ticker)
    indicators = _get_latest_indicators(ticker)
    technical_score = compute_technical_score(indicators)

    # Mention count for context
    mention_data = {m["ticker"]: m["count"] for m in get_mention_counts(hours=24)}
    mention_count_24h = mention_data.get(ticker, 0)

    # Composite weighted score
    score = (
        sentiment["sentiment_score"] * WEIGHT_SENTIMENT
        + technical_score * WEIGHT_TECHNICAL
        + fundamentals["fundamental_score"] * WEIGHT_FUNDAMENTAL
        + catalyst["catalyst_score"] * WEIGHT_CATALYST
    )

    # Hard guards
    guards_applied = []

    pe = fundamentals.get("pe_ratio")
    if pe and pe > PE_EXTREME_GUARD:
        score *= PE_EXTREME_PENALTY
        guards_applied.append(f"extreme PE ({pe:.0f})")

    velocity = catalyst.get("mention_velocity", 1.0)
    if velocity >= MENTION_VELOCITY_GUARD:
        score = min(score, MENTION_VELOCITY_CAP)
        guards_applied.append(f"mention velocity {velocity:.1f}x (pump risk)")

    rsi = (indicators or {}).get("rsi_14")
    if rsi and rsi > RSI_OVERBOUGHT_GUARD:
        score *= RSI_OVERBOUGHT_PENALTY
        guards_applied.append(f"RSI {rsi:.0f} overbought")

    score = max(0.0, min(1.0, score))

    # Signal
    if score >= BUY_THRESHOLD:
        signal = "BUY"
    elif score <= SELL_THRESHOLD:
        signal = "SELL"
    else:
        signal = "HOLD"

    # Confidence: how far from the nearest threshold
    confidence = abs(score - 0.50) * 2.0

    rationale = _build_rationale(signal, sentiment, indicators, fundamentals, catalyst, guards_applied)

    rec = Recommendation(
        ticker=ticker,
        generated_at=datetime.now(timezone.utc),
        signal=signal,
        confidence=confidence,
        composite_score=score,
        sentiment_score=sentiment["sentiment_score"],
        technical_score=technical_score,
        fundamental_score=fundamentals["fundamental_score"],
        catalyst_score=catalyst["catalyst_score"],
        mention_count_24h=mention_count_24h,
        rationale=rationale,
    )

    with get_session() as session:
        session.add(rec)

    logger.info(f"Recommendation for {ticker}: {signal} (score={score:.3f}, confidence={confidence:.2f})")

    return {
        "ticker": ticker,
        "signal": signal,
        "confidence": confidence,
        "composite_score": score,
        "sentiment_score": sentiment["sentiment_score"],
        "technical_score": technical_score,
        "fundamental_score": fundamentals["fundamental_score"],
        "catalyst_score": catalyst["catalyst_score"],
        "mention_count_24h": mention_count_24h,
        "rationale": rationale,
        "company_name": fundamentals.get("company_name"),
        "sector": fundamentals.get("sector"),
        "pe_ratio": fundamentals.get("pe_ratio"),
        "current_price": fundamentals.get("current_price"),
        "days_to_earnings": catalyst.get("days_to_earnings"),
    }


def run_all_recommendations():
    """Generate recommendations for all recently mentioned tickers."""
    from ingestion.financial_fetcher import get_tracked_tickers
    tickers = get_tracked_tickers(days=7)
    logger.info(f"Generating recommendations for {len(tickers)} tickers")
    for ticker in tickers:
        try:
            generate_recommendation(ticker)
        except Exception as e:
            logger.error(f"Recommendation failed for {ticker}: {e}")
