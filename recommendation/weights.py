"""
Configurable weights and thresholds for the recommendation engine.
Edit these values to tune the signal without touching the engine logic.
"""

from config.settings import settings

# Component weights (must sum to 1.0)
WEIGHT_SENTIMENT = settings.weight_sentiment      # 0.30
WEIGHT_TECHNICAL = settings.weight_technical      # 0.35
WEIGHT_FUNDAMENTAL = settings.weight_fundamental  # 0.20
WEIGHT_CATALYST = settings.weight_catalyst        # 0.15

# Signal thresholds
BUY_THRESHOLD = settings.buy_threshold    # 0.65
SELL_THRESHOLD = settings.sell_threshold  # 0.35

# Hard guard thresholds (override score ceiling/floor regardless of weights)
PE_EXTREME_GUARD = 200.0       # PE > 200 → apply penalty multiplier
PE_EXTREME_PENALTY = 0.70      # multiply score by this

MENTION_VELOCITY_GUARD = 3.0   # mentions tripled in 24h = pump risk
MENTION_VELOCITY_CAP = 0.60    # cap score below BUY threshold

RSI_OVERBOUGHT_GUARD = 80.0    # RSI > 80 = overbought → apply penalty
RSI_OVERBOUGHT_PENALTY = 0.85  # multiply score by this
