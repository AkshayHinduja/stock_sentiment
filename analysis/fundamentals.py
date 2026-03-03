"""
Fundamental scoring: converts raw financial metrics into a 0-1 score.
Handles missing data gracefully by falling back to neutral scores.
"""

import logging
from storage import get_session, Fundamental

logger = logging.getLogger(__name__)

# PE ratio thresholds for scoring (sector-agnostic, general market)
PE_EXCELLENT = 15.0    # → score 1.0
PE_FAIR = 25.0         # → score 0.5
PE_EXPENSIVE = 50.0    # → score 0.2
PE_EXTREME = 200.0     # → score 0.0 (also triggers hard guard in engine)

# Profit margin thresholds
MARGIN_EXCELLENT = 0.20  # 20%+
MARGIN_FAIR = 0.08        # 8%
MARGIN_POOR = 0.00        # 0% or below


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def score_pe(pe: float | None) -> float:
    """Lower PE = better score. Returns 0-1."""
    if pe is None or pe <= 0:
        return 0.5  # unknown → neutral
    if pe <= PE_EXCELLENT:
        return 1.0
    if pe <= PE_FAIR:
        return 0.5 + 0.5 * (PE_FAIR - pe) / (PE_FAIR - PE_EXCELLENT)
    if pe <= PE_EXPENSIVE:
        return 0.2 + 0.3 * (PE_EXPENSIVE - pe) / (PE_EXPENSIVE - PE_FAIR)
    if pe <= PE_EXTREME:
        return _clamp(0.2 * (PE_EXTREME - pe) / (PE_EXTREME - PE_EXPENSIVE))
    return 0.0


def score_profit_margin(margin: float | None) -> float:
    """Higher margin = better score. Returns 0-1."""
    if margin is None:
        return 0.5
    if margin >= MARGIN_EXCELLENT:
        return 1.0
    if margin >= MARGIN_FAIR:
        return 0.5 + 0.5 * (margin - MARGIN_FAIR) / (MARGIN_EXCELLENT - MARGIN_FAIR)
    if margin >= MARGIN_POOR:
        return 0.5 * margin / MARGIN_FAIR
    return 0.0  # negative margin


def score_price_vs_52w(pct_from_high: float | None) -> float:
    """
    How far below the 52-week high is the current price (negative number).
    Being near the high is bullish momentum → higher score.
    Being far below the high could mean opportunity OR distress.
    """
    if pct_from_high is None:
        return 0.5
    # pct_from_high is negative (e.g., -10 means 10% below high)
    pct = abs(pct_from_high)
    if pct <= 5:
        return 1.0    # near 52w high
    if pct <= 20:
        return 0.7
    if pct <= 40:
        return 0.4
    return 0.2        # deep in the hole


def compute_fundamental_score(ticker: str) -> dict:
    """
    Compute a composite fundamental score (0-1) for the given ticker.

    Returns:
        dict with keys: ticker, fundamental_score, pe_ratio, profit_margin,
                        market_cap, company_name, sector
    """
    with get_session() as session:
        fund = session.get(Fundamental, ticker)

    if fund is None:
        return {
            "ticker": ticker,
            "fundamental_score": 0.5,  # no data → neutral
            "pe_ratio": None,
            "forward_pe": None,
            "profit_margin": None,
            "market_cap": None,
            "company_name": None,
            "sector": None,
        }

    pe_score = score_pe(fund.pe_ratio or fund.forward_pe)
    margin_score = score_profit_margin(fund.profit_margin)

    # Weighted blend
    fundamental_score = pe_score * 0.6 + margin_score * 0.4

    return {
        "ticker": ticker,
        "fundamental_score": _clamp(fundamental_score),
        "pe_ratio": fund.pe_ratio,
        "forward_pe": fund.forward_pe,
        "profit_margin": fund.profit_margin,
        "market_cap": fund.market_cap,
        "company_name": fund.company_name,
        "sector": fund.sector,
        "current_price": fund.current_price,
        "week_52_high": fund.week_52_high,
        "week_52_low": fund.week_52_low,
    }
