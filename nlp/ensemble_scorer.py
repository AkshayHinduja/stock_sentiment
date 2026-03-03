"""
Ensemble sentiment scorer: combines VADER (Reddit) and FinBERT (news)
into a single per-ticker aggregate score.
"""

import logging
from datetime import datetime, timezone, timedelta
from sqlalchemy import func

from storage import get_session, SentimentScore
from config.settings import settings

logger = logging.getLogger(__name__)

# Weight of each model in the ensemble
VADER_WEIGHT = 0.40
FINBERT_WEIGHT = 0.60


def compute_ticker_sentiment(ticker: str, days: int = None) -> dict:
    """
    Aggregate all sentiment scores for a ticker into a single ensemble score.

    Weighting:
      - Reddit posts with more upvotes count more (score-weighted average)
      - VADER and FinBERT scores are blended with VADER_WEIGHT/FINBERT_WEIGHT

    Returns:
        dict with keys: ticker, vader_score, finbert_score, ensemble_score,
                        reddit_post_count, news_article_count
    """
    if days is None:
        days = settings.sentiment_lookback_days

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    with get_session() as session:
        vader_rows = (
            session.query(SentimentScore)
            .filter(
                SentimentScore.ticker == ticker,
                SentimentScore.model_used == "vader",
                SentimentScore.scored_at >= cutoff,
            )
            .all()
        )

        finbert_rows = (
            session.query(SentimentScore)
            .filter(
                SentimentScore.ticker == ticker,
                SentimentScore.model_used == "finbert",
                SentimentScore.scored_at >= cutoff,
            )
            .all()
        )

    # Score-weighted VADER average (upvoted posts count more)
    vader_score = 0.0
    if vader_rows:
        total_weight = sum(max(1, r.post_score or 1) for r in vader_rows)
        vader_score = sum(
            r.compound_score * max(1, r.post_score or 1) for r in vader_rows
        ) / total_weight

    # Simple average for FinBERT (news articles don't have an equivalent "score")
    finbert_score = 0.0
    if finbert_rows:
        finbert_score = sum(r.compound_score for r in finbert_rows) / len(finbert_rows)

    # Blend
    if vader_rows and finbert_rows:
        ensemble = vader_score * VADER_WEIGHT + finbert_score * FINBERT_WEIGHT
    elif vader_rows:
        ensemble = vader_score
    elif finbert_rows:
        ensemble = finbert_score
    else:
        ensemble = 0.0

    # Normalize from [-1, 1] to [0, 1] for the recommendation engine
    normalized = (ensemble + 1.0) / 2.0

    return {
        "ticker": ticker,
        "vader_score": vader_score,
        "finbert_score": finbert_score,
        "ensemble_score": ensemble,       # raw: -1 to +1
        "sentiment_score": normalized,    # normalized: 0 to 1
        "reddit_post_count": len(vader_rows),
        "news_article_count": len(finbert_rows),
    }
