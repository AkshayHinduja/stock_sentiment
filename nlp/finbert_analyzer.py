"""
FinBERT sentiment analyzer for financial news articles.
Model: ProsusAI/finbert (downloaded on first use, ~400MB).
Runs on CPU by default; uses GPU if available.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)

_pipeline = None


def _get_pipeline():
    global _pipeline
    if _pipeline is None:
        try:
            import torch
            from transformers import pipeline as hf_pipeline

            device = 0 if torch.cuda.is_available() else -1
            logger.info(f"Loading FinBERT model (device={'GPU' if device == 0 else 'CPU'})...")
            _pipeline = hf_pipeline(
                "sentiment-analysis",
                model="ProsusAI/finbert",
                tokenizer="ProsusAI/finbert",
                device=device,
                batch_size=16,
            )
            logger.info("FinBERT model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load FinBERT: {e}. News sentiment will be skipped.")
            _pipeline = None
    return _pipeline


# FinBERT label → compound score mapping
_LABEL_TO_SCORE = {
    "positive": 1.0,
    "negative": -1.0,
    "neutral": 0.0,
}


def score_text(text: str) -> Optional[dict]:
    """
    Score a single news headline/summary with FinBERT.

    Returns:
        dict with keys: compound, label, confidence
        or None if the model is unavailable.
    """
    pipe = _get_pipeline()
    if not pipe or not text:
        return None

    try:
        # Truncate to 512 characters (BERT token limit approximation)
        result = pipe(text[:512], truncation=True, max_length=512)[0]
        label = result["label"].lower()
        confidence = result["score"]
        compound = _LABEL_TO_SCORE.get(label, 0.0) * confidence
        return {
            "compound": compound,
            "label": label,
            "confidence": confidence,
        }
    except Exception as e:
        logger.error(f"FinBERT scoring error: {e}")
        return None


def score_batch(texts: list[str]) -> list[Optional[dict]]:
    """Score multiple news texts in a single forward pass (batched)."""
    pipe = _get_pipeline()
    if not pipe:
        return [None] * len(texts)

    try:
        truncated = [t[:512] for t in texts]
        results = pipe(truncated, truncation=True, max_length=512, batch_size=16)
        output = []
        for result in results:
            label = result["label"].lower()
            confidence = result["score"]
            compound = _LABEL_TO_SCORE.get(label, 0.0) * confidence
            output.append({"compound": compound, "label": label, "confidence": confidence})
        return output
    except Exception as e:
        logger.error(f"FinBERT batch scoring error: {e}")
        return [None] * len(texts)


def process_unscored_articles():
    """
    APScheduler job: fetch unprocessed news articles, run FinBERT,
    save scores to sentiment_scores table.
    """
    from storage import get_session, NewsArticle, SentimentScore

    with get_session() as session:
        articles = (
            session.query(NewsArticle)
            .filter_by(finbert_processed=False)
            .limit(100)
            .all()
        )

    if not articles:
        return

    texts = [f"{a.headline}. {a.summary or ''}".strip() for a in articles]
    scores = score_batch(texts)

    with get_session() as session:
        for article, score in zip(articles, scores):
            if score is None:
                continue
            session.add(SentimentScore(
                source_type="news",
                source_id=article.id,
                ticker=article.ticker,
                model_used="finbert",
                compound_score=score["compound"],
                positive=score["confidence"] if score["label"] == "positive" else 0.0,
                negative=score["confidence"] if score["label"] == "negative" else 0.0,
                neutral=score["confidence"] if score["label"] == "neutral" else 0.0,
            ))
            # Mark article as processed
            art = session.get(NewsArticle, article.id)
            if art:
                art.finbert_processed = True

    logger.info(f"FinBERT processed {len(articles)} news articles")
