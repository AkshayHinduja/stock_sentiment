"""
One-time 90-day historical price backfill for a list of tickers.
Run this after seed_tickers.py to pre-populate price history so the
recommendation engine has enough data for technical indicators.

Usage:
    python scripts/backfill_prices.py                     # uses KNOWN_VALID list
    python scripts/backfill_prices.py NVDA TSLA AAPL      # specific tickers
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage.database import init_db
from ingestion.financial_fetcher import fetch_prices, fetch_fundamentals
from analysis.technical import compute_and_save_indicators
from scripts.seed_tickers import KNOWN_VALID


def backfill(tickers: list[str]):
    init_db()
    print(f"Backfilling {len(tickers)} tickers...")
    for i, ticker in enumerate(tickers, 1):
        print(f"  [{i}/{len(tickers)}] {ticker}...", end=" ", flush=True)
        try:
            fetch_prices(ticker, period="90d")
            fetch_fundamentals(ticker)
            compute_and_save_indicators(ticker)
            print("OK")
        except Exception as e:
            print(f"ERROR: {e}")
    print("Backfill complete.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        backfill(sys.argv[1:])
    else:
        # Default: top 20 most commonly discussed tickers
        default_tickers = [
            "NVDA", "TSLA", "AAPL", "MSFT", "AMZN", "META", "GOOGL",
            "AMD", "PLTR", "GME", "AMC", "SPY", "QQQ", "COIN", "HOOD",
            "RIVN", "NIO", "ARKK", "SOFI", "MARA",
        ]
        backfill(default_tickers)
