"""
Finnhub API client — news articles and earnings calendar.
Free tier: 60 API calls/minute, no credit card required.
"""

import logging
import time
from datetime import datetime, timezone, timedelta

import finnhub

from config.settings import settings
from storage import get_session, NewsArticle, EarningsEvent

logger = logging.getLogger(__name__)

_client: finnhub.Client | None = None


def get_client() -> finnhub.Client | None:
    global _client
    if not settings.finnhub_api_key or settings.finnhub_api_key == "your_finnhub_key_here":
        logger.warning("Finnhub API key not configured — skipping Finnhub calls")
        return None
    if _client is None:
        _client = finnhub.Client(api_key=settings.finnhub_api_key)
    return _client


def fetch_company_news(ticker: str, days_back: int = 2):
    """Fetch recent news articles for a ticker and save to DB."""
    client = get_client()
    if not client:
        return

    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days_back)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")

    try:
        articles = client.company_news(ticker, _from=start_str, to=end_str)
        if not articles:
            return

        with get_session() as session:
            saved = 0
            for art in articles:
                article_id = str(art.get("id", ""))
                if not article_id:
                    continue
                if session.get(NewsArticle, article_id):
                    continue  # already stored

                published_at = datetime.fromtimestamp(
                    art.get("datetime", 0), tz=timezone.utc
                )
                session.add(NewsArticle(
                    id=article_id,
                    ticker=ticker,
                    headline=art.get("headline", ""),
                    summary=art.get("summary", ""),
                    source=art.get("source", ""),
                    article_url=art.get("url", ""),
                    published_at=published_at,
                    finbert_processed=False,
                ))
                saved += 1

        logger.info(f"News for {ticker}: {saved} new articles saved")
        time.sleep(0.1)  # be polite within the 60 req/min limit

    except Exception as e:
        logger.error(f"Error fetching news for {ticker}: {e}")


def fetch_earnings_calendar(ticker: str, days_ahead: int = 90):
    """Fetch upcoming earnings events for a ticker."""
    client = get_client()
    if not client:
        return

    start = datetime.now(timezone.utc)
    end = start + timedelta(days=days_ahead)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")

    try:
        data = client.earnings_calendar(
            _from=start_str, to=end_str, symbol=ticker
        )
        events = data.get("earningsCalendar", []) if data else []

        with get_session() as session:
            for event in events:
                report_date_str = event.get("date", "")
                if not report_date_str:
                    continue
                report_date = datetime.strptime(report_date_str, "%Y-%m-%d").replace(
                    tzinfo=timezone.utc
                )

                # Check for existing entry
                existing = (
                    session.query(EarningsEvent)
                    .filter_by(ticker=ticker, report_date=report_date)
                    .first()
                )
                if existing:
                    continue

                session.add(EarningsEvent(
                    ticker=ticker,
                    report_date=report_date,
                    fiscal_quarter=event.get("quarter"),
                    eps_estimate=event.get("epsEstimate"),
                    eps_actual=event.get("epsActual"),
                    report_time=event.get("hour", "TNS"),
                ))

        logger.info(f"Earnings calendar fetched for {ticker}: {len(events)} events")
        time.sleep(0.1)

    except Exception as e:
        logger.error(f"Error fetching earnings for {ticker}: {e}")


def fetch_news_for_top_tickers():
    """Fetch news for the top N most-mentioned tickers."""
    from ingestion.financial_fetcher import get_tracked_tickers
    from storage import Mention
    from sqlalchemy import func

    with get_session() as session:
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        rows = (
            session.query(Mention.ticker, func.count(Mention.id).label("cnt"))
            .filter(Mention.mentioned_at >= cutoff)
            .group_by(Mention.ticker)
            .order_by(func.count(Mention.id).desc())
            .limit(settings.top_tickers_for_news)
            .all()
        )

    for ticker, _ in rows:
        fetch_company_news(ticker)
        fetch_earnings_calendar(ticker)
