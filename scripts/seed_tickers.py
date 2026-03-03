"""
Seed the ticker validation cache with commonly discussed stocks.
Run once before the first collection pass so the extractor doesn't
need to call yfinance for every popular ticker from scratch.

Usage:
    python scripts/seed_tickers.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from storage.database import init_db
from ingestion.ticker_extractor import _persist_validation, _validation_cache

KNOWN_VALID = [
    "AAPL", "MSFT", "GOOGL", "GOOG", "AMZN", "META", "TSLA", "NVDA",
    "AMD", "INTC", "NFLX", "BABA", "TSM", "ORCL", "CRM", "ADBE",
    "PYPL", "SQ", "SHOP", "UBER", "LYFT", "SNAP", "TWTR", "PINS",
    "RBLX", "COIN", "HOOD", "PLTR", "ARKK", "GME", "AMC", "BB",
    "NOK", "BBBY", "SPCE", "RIVN", "LCID", "NIO", "XPEV", "LI",
    "JPM", "BAC", "GS", "MS", "WFC", "C", "USB", "PNC",
    "SPY", "QQQ", "DIA", "IWM", "VTI", "VOO", "SQQQ", "TQQQ",
    "BRK", "BRK.A", "BRK.B", "JNJ", "PFE", "MRK", "ABBV", "BMY",
    "XOM", "CVX", "COP", "BP", "SHEL",
    "BA", "CAT", "DE", "GE", "MMM", "HON",
    "WMT", "TGT", "COST", "AMZN", "HD", "LOW",
    "DIS", "CMCSA", "T", "VZ",
    "V", "MA", "AXP",
    "GOLD", "NEM", "SLV", "GLD",
]

KNOWN_INVALID = [
    "I", "A", "AN", "OR", "IT", "AM", "IF", "AND", "THE",
    "DD", "YOLO", "FOMO", "FUD", "HODL", "MOON", "BULL", "BEAR",
    "CEO", "CFO", "IPO", "ETF", "FED", "SEC",
]


def main():
    print("Initializing database...")
    init_db()

    print(f"Seeding {len(KNOWN_VALID)} valid tickers...")
    for ticker in KNOWN_VALID:
        _validation_cache[ticker] = True
        _persist_validation(ticker, True)

    print(f"Seeding {len(KNOWN_INVALID)} invalid blacklist entries...")
    for ticker in KNOWN_INVALID:
        _validation_cache[ticker] = False
        _persist_validation(ticker, False)

    print("Done. Ticker validation cache seeded.")


if __name__ == "__main__":
    main()
