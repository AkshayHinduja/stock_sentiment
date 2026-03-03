"""
Reddit ingestion using PRAW.
Fetches hot, new, and rising posts from configured subreddits,
extracts ticker mentions, scores VADER sentiment, and writes to DB.
"""

import logging
from datetime import datetime, timezone

import praw
from praw.models import Submission

from config.settings import settings
from storage import get_session, Post, Mention, SentimentScore
from ingestion.ticker_extractor import extract_with_context
from nlp.vader_analyzer import score_text

logger = logging.getLogger(__name__)


def get_reddit_client() -> praw.Reddit:
    return praw.Reddit(
        client_id=settings.reddit_client_id,
        client_secret=settings.reddit_client_secret,
        user_agent=settings.reddit_user_agent,
    )


def _submission_to_dict(submission: Submission) -> dict:
    return {
        "id": submission.id,
        "subreddit": str(submission.subreddit),
        "title": submission.title,
        "selftext": getattr(submission, "selftext", ""),
        "author": str(submission.author) if submission.author else "[deleted]",
        "score": submission.score,
        "upvote_ratio": getattr(submission, "upvote_ratio", None),
        "num_comments": submission.num_comments,
        "created_utc": datetime.fromtimestamp(submission.created_utc, tz=timezone.utc),
    }


def _save_post_with_mentions(post_dict: dict):
    """Persist post, extract tickers, save mentions and VADER sentiment."""
    full_text = f"{post_dict['title']} {post_dict['selftext'] or ''}".strip()
    ticker_mentions = extract_with_context(full_text)

    with get_session() as session:
        # Upsert post (skip if already fetched)
        existing = session.get(Post, post_dict["id"])
        if existing:
            existing.score = post_dict["score"]  # update upvotes
            return

        post = Post(**post_dict, post_type="post")
        session.add(post)
        session.flush()

        for item in ticker_mentions:
            mention = Mention(
                post_id=post.id,
                ticker=item["ticker"],
                mention_count=item["count"],
                context_snippet=item["context"][:200],
                mentioned_at=post_dict["created_utc"],
            )
            session.add(mention)

            # Score the full post text with VADER
            sentiment = score_text(full_text, source_type="reddit")
            session.add(SentimentScore(
                source_type="reddit",
                source_id=post.id,
                post_id=post.id,
                ticker=item["ticker"],
                model_used="vader",
                compound_score=sentiment["compound"],
                positive=sentiment["pos"],
                negative=sentiment["neg"],
                neutral=sentiment["neu"],
                post_score=post_dict["score"],
            ))


def fetch_subreddit_listing(listing: str = "hot", limit: int = 100):
    """
    Fetch posts from all configured subreddits.

    Args:
        listing: "hot", "new", or "rising"
        limit:   Max posts per subreddit (Reddit API max = 100)
    """
    if not settings.reddit_client_id or settings.reddit_client_id == "your_client_id_here":
        logger.warning("Reddit credentials not configured — skipping Reddit fetch")
        return

    reddit = get_reddit_client()
    combined = "+".join(settings.subreddits)
    subreddit = reddit.subreddit(combined)

    fetch_fn = {
        "hot": subreddit.hot,
        "new": subreddit.new,
        "rising": subreddit.rising,
    }.get(listing, subreddit.hot)

    saved = 0
    for submission in fetch_fn(limit=limit):
        try:
            post_dict = _submission_to_dict(submission)
            _save_post_with_mentions(post_dict)
            saved += 1
        except Exception as e:
            logger.error(f"Error processing submission {submission.id}: {e}")

    logger.info(f"Reddit {listing}: processed {saved} posts from r/{combined}")


def fetch_all_listings():
    """Fetch hot + new listings (called by scheduler)."""
    fetch_subreddit_listing("hot", limit=100)
    fetch_subreddit_listing("new", limit=100)
