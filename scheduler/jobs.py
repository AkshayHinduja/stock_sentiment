"""
Scheduled job definitions.
Each function is a discrete, independently-schedulable unit of work.
"""

import logging

logger = logging.getLogger(__name__)


def job_collect_reddit():
    """Fetch hot + new Reddit posts, extract tickers, score VADER."""
    logger.info("Job: collecting Reddit posts")
    try:
        from ingestion.reddit_collector import fetch_all_listings
        fetch_all_listings()
    except Exception as e:
        logger.error(f"Reddit collection failed: {e}")


def job_fetch_prices():
    """Download OHLCV price history for all tracked tickers."""
    logger.info("Job: fetching stock prices")
    try:
        from ingestion.financial_fetcher import fetch_all_prices
        fetch_all_prices()
    except Exception as e:
        logger.error(f"Price fetch failed: {e}")


def job_fetch_fundamentals():
    """Fetch fundamental data (PE, EPS, etc.) for tracked tickers."""
    logger.info("Job: fetching fundamentals")
    try:
        from ingestion.financial_fetcher import fetch_all_fundamentals
        fetch_all_fundamentals()
    except Exception as e:
        logger.error(f"Fundamentals fetch failed: {e}")


def job_fetch_news():
    """Fetch news articles and earnings calendar via Finnhub."""
    logger.info("Job: fetching news and earnings")
    try:
        from ingestion.finnhub_client import fetch_news_for_top_tickers
        fetch_news_for_top_tickers()
    except Exception as e:
        logger.error(f"News fetch failed: {e}")


def job_run_finbert():
    """Run FinBERT on unprocessed news articles."""
    logger.info("Job: running FinBERT on news articles")
    try:
        from nlp.finbert_analyzer import process_unscored_articles
        process_unscored_articles()
    except Exception as e:
        logger.error(f"FinBERT job failed: {e}")


def job_compute_technicals():
    """Compute and persist technical indicators for tracked tickers."""
    logger.info("Job: computing technical indicators")
    try:
        from ingestion.financial_fetcher import get_tracked_tickers
        from analysis.technical import compute_and_save_indicators
        tickers = get_tracked_tickers(days=7)
        for ticker in tickers:
            try:
                compute_and_save_indicators(ticker)
            except Exception as e:
                logger.warning(f"Technical indicators failed for {ticker}: {e}")
    except Exception as e:
        logger.error(f"Technical computation job failed: {e}")


def job_generate_recommendations():
    """Run the full recommendation engine for all tracked tickers."""
    logger.info("Job: generating recommendations")
    try:
        from recommendation.engine import run_all_recommendations
        run_all_recommendations()
    except Exception as e:
        logger.error(f"Recommendation job failed: {e}")
