"""
Financial data ingestion via yfinance.
Fetches OHLCV price history and fundamental data for tracked tickers.
"""

import logging
from datetime import datetime, timezone

import yfinance as yf
import pandas as pd

from storage import get_session, StockPrice, Fundamental

logger = logging.getLogger(__name__)


def get_tracked_tickers(days: int = 7) -> list[str]:
    """Return tickers that have been mentioned within the last N days."""
    from datetime import timedelta
    from storage import Mention
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with get_session() as session:
        rows = (
            session.query(Mention.ticker)
            .filter(Mention.mentioned_at >= cutoff)
            .distinct()
            .all()
        )
    return [r[0] for r in rows]


def fetch_prices(ticker: str, period: str = "90d"):
    """Download OHLCV history for a ticker and persist to stock_prices."""
    try:
        df: pd.DataFrame = yf.download(
            ticker, period=period, auto_adjust=True, progress=False
        )
        if df.empty:
            logger.warning(f"No price data returned for {ticker}")
            return

        # yfinance returns MultiIndex columns when downloading a single ticker
        # with auto_adjust=True; flatten if needed.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        with get_session() as session:
            for dt_index, row in df.iterrows():
                price_date = pd.Timestamp(dt_index).to_pydatetime()
                if price_date.tzinfo is None:
                    price_date = price_date.replace(tzinfo=timezone.utc)

                existing = session.get(StockPrice, {"ticker": ticker, "price_date": price_date})
                if existing:
                    continue

                session.add(StockPrice(
                    ticker=ticker,
                    price_date=price_date,
                    open_price=float(row.get("Open", 0) or 0),
                    high_price=float(row.get("High", 0) or 0),
                    low_price=float(row.get("Low", 0) or 0),
                    close_price=float(row.get("Close", 0) or 0),
                    adj_close=float(row.get("Close", 0) or 0),
                    volume=int(row.get("Volume", 0) or 0),
                ))

        logger.info(f"Prices fetched for {ticker}: {len(df)} rows")

    except Exception as e:
        logger.error(f"Error fetching prices for {ticker}: {e}")


def fetch_fundamentals(ticker: str):
    """Fetch fundamental data (PE, EPS, market cap, etc.) via yfinance."""
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}

        if not info:
            logger.warning(f"No fundamental info returned for {ticker}")
            return

        with get_session() as session:
            existing = session.get(Fundamental, ticker)
            data = dict(
                ticker=ticker,
                company_name=info.get("longName") or info.get("shortName"),
                sector=info.get("sector"),
                industry=info.get("industry"),
                market_cap=info.get("marketCap"),
                pe_ratio=info.get("trailingPE"),
                forward_pe=info.get("forwardPE"),
                eps_ttm=info.get("trailingEps"),
                revenue_ttm=info.get("totalRevenue"),
                profit_margin=info.get("profitMargins"),
                week_52_high=info.get("fiftyTwoWeekHigh"),
                week_52_low=info.get("fiftyTwoWeekLow"),
                shares_outstanding=info.get("sharesOutstanding"),
                current_price=info.get("currentPrice") or info.get("regularMarketPrice"),
                fetched_at=datetime.now(timezone.utc),
            )
            if existing:
                for k, v in data.items():
                    setattr(existing, k, v)
            else:
                session.add(Fundamental(**data))

        logger.info(f"Fundamentals fetched for {ticker}")

    except Exception as e:
        logger.error(f"Error fetching fundamentals for {ticker}: {e}")


def fetch_all_prices(period: str = "90d"):
    """Fetch prices for all recently mentioned tickers."""
    tickers = get_tracked_tickers()
    logger.info(f"Fetching prices for {len(tickers)} tickers")
    for ticker in tickers:
        fetch_prices(ticker, period=period)


def fetch_all_fundamentals():
    """Fetch fundamentals for all recently mentioned tickers."""
    tickers = get_tracked_tickers()
    logger.info(f"Fetching fundamentals for {len(tickers)} tickers")
    for ticker in tickers:
        fetch_fundamentals(ticker)
