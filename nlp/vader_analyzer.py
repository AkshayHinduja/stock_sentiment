"""
VADER sentiment analyzer with WSB lexicon patch.
Processes Reddit posts and comments. <1ms per post, no GPU needed.
"""

import logging
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from nlp.wsb_preprocessor import preprocess, patch_vader_lexicon

logger = logging.getLogger(__name__)

# Module-level singleton — initialized once
_analyzer: SentimentIntensityAnalyzer | None = None


def get_analyzer() -> SentimentIntensityAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = SentimentIntensityAnalyzer()
        patch_vader_lexicon(_analyzer)
        logger.info("VADER analyzer initialized with WSB lexicon patch")
    return _analyzer


def score_text(text: str, source_type: str = "reddit") -> dict:
    """
    Score a single text string.

    Returns:
        dict with keys: compound, pos, neg, neu
        compound is normalized to [-1.0, 1.0]
    """
    if not text:
        return {"compound": 0.0, "pos": 0.0, "neg": 0.0, "neu": 1.0}

    if source_type == "reddit":
        text = preprocess(text)

    scores = get_analyzer().polarity_scores(text)
    return {
        "compound": scores["compound"],
        "pos": scores["pos"],
        "neg": scores["neg"],
        "neu": scores["neu"],
    }


def score_batch(texts: list[str], source_type: str = "reddit") -> list[dict]:
    """Score a list of texts. Returns list of score dicts in same order."""
    return [score_text(t, source_type) for t in texts]
