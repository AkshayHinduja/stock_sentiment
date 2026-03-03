"""
WallStreetBets text preprocessor.
- Converts emoji to sentiment-bearing text tokens
- Normalizes common WSB slang before VADER scoring
- Patches VADER's lexicon with WSB-specific sentiment scores
"""

import re

# Emoji → sentiment token mapping
EMOJI_MAP = {
    "🚀": " ROCKET_EMOJI ",
    "🌙": " MOON_EMOJI ",
    "💎": " DIAMOND_EMOJI ",
    "🙌": " DIAMOND_HANDS_EMOJI ",
    "🐻": " BEAR_EMOJI ",
    "🐂": " BULL_EMOJI ",
    "📈": " CHART_UP_EMOJI ",
    "📉": " CHART_DOWN_EMOJI ",
    "💸": " MONEY_LOST_EMOJI ",
    "💰": " MONEY_EMOJI ",
    "🔥": " FIRE_EMOJI ",
    "😂": " LAUGHING_EMOJI ",
    "😭": " CRYING_EMOJI ",
    "🤡": " CLOWN_EMOJI ",
}

# Custom VADER lexicon entries for WSB terms
# Scores range from -4 (most negative) to +4 (most positive)
WSB_LEXICON: dict[str, float] = {
    # Bullish terms
    "ROCKET_EMOJI": 2.8,
    "MOON_EMOJI": 2.5,
    "CHART_UP_EMOJI": 2.0,
    "MONEY_EMOJI": 1.5,
    "FIRE_EMOJI": 1.8,
    "DIAMOND_EMOJI": 1.5,
    "DIAMOND_HANDS_EMOJI": 2.0,
    "BULL_EMOJI": 1.8,
    "tendies": 2.5,
    "mooning": 2.5,
    "moon": 2.0,
    "bullish": 2.0,
    "diamond": 1.5,
    "yolo": 0.5,
    "apes": 0.3,
    "ape": 0.3,
    "calls": 1.0,
    "call": 0.8,
    "printing": 1.5,      # "this is printing" = making money
    "print": 0.5,
    "squeeze": 1.5,
    "gamma": 0.5,
    "banging": 1.0,
    "banger": 1.5,
    "chad": 1.5,
    "gains": 2.0,
    "gainz": 2.0,
    # Bearish terms
    "BEAR_EMOJI": -1.8,
    "CHART_DOWN_EMOJI": -2.0,
    "MONEY_LOST_EMOJI": -1.5,
    "CLOWN_EMOJI": -1.2,
    "CRYING_EMOJI": -1.5,
    "LAUGHING_EMOJI": 0.5,
    "fud": -2.0,
    "rekt": -2.5,
    "baghold": -2.0,
    "bagholder": -2.0,
    "paperhands": -1.5,
    "puts": -1.0,
    "put": -0.8,
    "bearish": -2.0,
    "crash": -2.5,
    "crashing": -2.5,
    "dumping": -2.0,
    "dump": -1.5,
    "tank": -2.0,
    "tanking": -2.5,
    "bleeding": -2.0,
    "loss": -2.0,
    "losses": -2.5,
    "rug": -2.5,         # "rug pull"
    "rugpull": -3.0,
    "short": -0.5,
    "shorted": -1.0,
    "worthless": -2.5,
    "bankrupt": -3.0,
    # Neutral / directional
    "dd": 0.3,           # due diligence - slightly positive (implies research)
    "theta": 0.0,
    "delta": 0.0,
    "iv": 0.0,           # implied volatility - neutral
    "otm": -0.3,         # out of the money - slightly negative
    "itm": 0.5,          # in the money - slightly positive
    "hodl": 0.5,
}

# Slang normalization: replace → replacement (for tokenization)
SLANG_NORMALIZATIONS = [
    (r"\bto the moon\b", "mooning"),
    (r"\bdiamonds?\s*hands?\b", "diamond_hands"),
    (r"\bpaper\s*hands?\b", "paperhands"),
    (r"\bbag\s*holders?\b", "bagholder"),
    (r"\brug\s*pull\b", "rugpull"),
    (r"\bshort\s*squeeze\b", "squeeze"),
]


def preprocess(text: str) -> str:
    """
    Normalize WSB text before passing to VADER.
    Converts emoji and slang to lexicon-friendly tokens.
    """
    if not text:
        return ""

    # Replace emoji characters with text tokens
    for emoji, token in EMOJI_MAP.items():
        text = text.replace(emoji, token)

    # Normalize multi-word slang to single tokens
    for pattern, replacement in SLANG_NORMALIZATIONS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    return text


def patch_vader_lexicon(sia):
    """
    Inject WSB custom scores into an existing SentimentIntensityAnalyzer.
    Call this once after instantiating the analyzer.
    """
    sia.lexicon.update(WSB_LEXICON)
    return sia
