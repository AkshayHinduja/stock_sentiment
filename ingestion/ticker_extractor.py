"""
Ticker extraction with multi-layer false-positive prevention:
  1. reticker library (handles $TICKER and bare TICKER patterns)
  2. Regex: 1-5 uppercase chars bounded by whitespace / $ / punctuation
  3. Hardcoded blacklist of common false positives
  4. yfinance validation cache (persisted to DB to survive restarts)
"""

import re
import logging
from datetime import datetime, timezone

import reticker
import yfinance as yf

logger = logging.getLogger(__name__)

# --- Blacklist ---
BLACKLIST: set[str] = {
    # Articles / pronouns / common words that are also tickers
    "I", "A", "AN", "OR", "IT", "AM", "IF", "AND", "THE", "BE", "AT",
    "AS", "BY", "DO", "GO", "HE", "IN", "IS", "ME", "MY", "NO", "OF",
    "ON", "SO", "TO", "UP", "US", "WE",
    # WSB slang
    "DD", "YOLO", "FOMO", "FUD", "HODL", "MOON", "BULL", "BEAR",
    "PUMP", "DUMP", "REKT", "PUTS", "CALL", "CALLS", "BUY", "SELL",
    "HOLD", "LONG", "SHORT", "APES", "TENDIES", "THETA", "GAMMA",
    # Financial acronyms
    "CEO", "CFO", "COO", "IPO", "ETF", "GDP", "FED", "SEC", "NYSE",
    "NASDAQ", "EPS", "PE", "ATH", "YTD", "EOD", "IMO", "FYI", "TBH",
    "TLDR", "AMA", "OTC", "NAV", "AUM", "ROI", "EV", "FCF", "DCF",
    "ER", "EOY",
    # Common words that happen to be valid tickers
    "NOW", "ANY", "ALL", "NEW", "ARE", "HAS", "WAS", "NOT", "FOR",
    "CAN", "TOO", "TWO", "OWN", "HIM", "HER", "ITS", "OUT",
}

_TICKER_PATTERN = re.compile(
    r"(?<![A-Z])(?:\$)([A-Z]{1,5})(?![A-Z])|(?<![A-Z\$])([A-Z]{2,5})(?![A-Z])"
)

# In-memory layer (populated from DB on startup, avoids repeated yf calls)
_validation_cache: dict[str, bool] = {}


def load_validation_cache_from_db():
    """Populate in-memory cache from the persisted DB table."""
    try:
        from storage import get_session, TickerValidationCache
        with get_session() as session:
            rows = session.query(TickerValidationCache).all()
            for row in rows:
                _validation_cache[row.ticker] = row.is_valid
        logger.info(f"Loaded {len(_validation_cache)} tickers from validation cache")
    except Exception as e:
        logger.warning(f"Could not load validation cache from DB: {e}")


def _persist_validation(ticker: str, is_valid: bool):
    """Save a validation result to the DB cache."""
    try:
        from storage import get_session, TickerValidationCache
        with get_session() as session:
            existing = session.get(TickerValidationCache, ticker)
            if existing:
                existing.is_valid = is_valid
                existing.checked_at = datetime.now(timezone.utc)
            else:
                session.add(TickerValidationCache(ticker=ticker, is_valid=is_valid))
    except Exception as e:
        logger.debug(f"Could not persist validation for {ticker}: {e}")


def _validate_ticker_yfinance(ticker: str) -> bool:
    """Query yfinance to confirm a symbol is a real, tradeable ticker."""
    try:
        info = yf.Ticker(ticker).fast_info
        return bool(info.market_cap and info.market_cap > 0)
    except Exception:
        return False


def is_valid_ticker(ticker: str) -> bool:
    """Full validation pipeline for a single ticker symbol."""
    if not ticker or len(ticker) > 5:
        return False
    ticker = ticker.upper()
    if ticker in BLACKLIST:
        return False
    if ticker in _validation_cache:
        return _validation_cache[ticker]

    # Unknown ticker — call yfinance (slow path, cached afterwards)
    logger.debug(f"Validating unknown ticker via yfinance: {ticker}")
    result = _validate_ticker_yfinance(ticker)
    _validation_cache[ticker] = result
    _persist_validation(ticker, result)
    return result


def extract_tickers(text: str, validate: bool = True) -> list[str]:
    """
    Extract and optionally validate ticker symbols from free text.

    Args:
        text: Raw post/comment text.
        validate: If True, run yfinance validation (slower but accurate).
                  Set False for high-volume streaming where speed matters,
                  then validate asynchronously later.

    Returns:
        Deduplicated list of valid ticker symbols found in the text.
    """
    if not text:
        return []

    # Pass 1: reticker (handles $TICKER and common patterns)
    try:
        extractor = reticker.TickerExtractor()
        candidates: set[str] = set(extractor.extract(text))
    except Exception:
        candidates = set()

    # Pass 2: regex sweep for anything reticker missed
    for match in _TICKER_PATTERN.finditer(text):
        symbol = match.group(1) or match.group(2)
        if symbol:
            candidates.add(symbol.upper())

    # Pass 3: filter
    valid_tickers = []
    for ticker in candidates:
        ticker = ticker.upper()
        if ticker in BLACKLIST:
            continue
        if validate:
            if is_valid_ticker(ticker):
                valid_tickers.append(ticker)
        else:
            # Skip yf validation — apply blacklist only (fast path)
            if len(ticker) >= 2:
                valid_tickers.append(ticker)

    return list(set(valid_tickers))


def extract_with_context(text: str) -> list[dict]:
    """
    Extract tickers along with a short surrounding context snippet.

    Returns:
        List of dicts: {"ticker": str, "context": str, "count": int}
    """
    tickers = extract_tickers(text)
    results = []
    for ticker in tickers:
        # Find all positions of this ticker in text
        count = len(re.findall(rf"(?<![A-Z])\$?{re.escape(ticker)}(?![A-Z])", text))
        # Grab context around first occurrence
        match = re.search(rf"(?<![A-Z])\$?{re.escape(ticker)}(?![A-Z])", text)
        if match:
            start = max(0, match.start() - 50)
            end = min(len(text), match.end() + 50)
            context = text[start:end].strip()
        else:
            context = ""
        results.append({"ticker": ticker, "context": context, "count": count})
    return results
