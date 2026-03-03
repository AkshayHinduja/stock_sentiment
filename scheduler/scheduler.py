"""
APScheduler setup.
All jobs run in-process — no external broker needed.
"""

import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from scheduler.jobs import (
    job_collect_reddit,
    job_fetch_prices,
    job_fetch_fundamentals,
    job_fetch_news,
    job_run_finbert,
    job_compute_technicals,
    job_generate_recommendations,
)

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def create_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")

    # Reddit: hot every 30 min, new every 10 min
    scheduler.add_job(
        job_collect_reddit,
        trigger=IntervalTrigger(minutes=30),
        id="collect_reddit",
        name="Collect Reddit Posts",
        replace_existing=True,
    )

    # Prices: every 60 minutes
    scheduler.add_job(
        job_fetch_prices,
        trigger=IntervalTrigger(minutes=60),
        id="fetch_prices",
        name="Fetch Stock Prices",
        replace_existing=True,
    )

    # Fundamentals: every 12 hours (slow-changing data)
    scheduler.add_job(
        job_fetch_fundamentals,
        trigger=IntervalTrigger(hours=12),
        id="fetch_fundamentals",
        name="Fetch Fundamentals",
        replace_existing=True,
    )

    # News + earnings: every 2 hours
    scheduler.add_job(
        job_fetch_news,
        trigger=IntervalTrigger(hours=2),
        id="fetch_news",
        name="Fetch News & Earnings",
        replace_existing=True,
    )

    # FinBERT: every 15 minutes (processes queued news articles)
    scheduler.add_job(
        job_run_finbert,
        trigger=IntervalTrigger(minutes=15),
        id="run_finbert",
        name="Run FinBERT NLP",
        replace_existing=True,
    )

    # Technical indicators: every 30 minutes
    scheduler.add_job(
        job_compute_technicals,
        trigger=IntervalTrigger(minutes=30),
        id="compute_technicals",
        name="Compute Technical Indicators",
        replace_existing=True,
    )

    # Recommendations: every 30 minutes
    scheduler.add_job(
        job_generate_recommendations,
        trigger=IntervalTrigger(minutes=30),
        id="generate_recommendations",
        name="Generate Recommendations",
        replace_existing=True,
    )

    return scheduler


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    _scheduler = create_scheduler()
    _scheduler.start()
    logger.info("Scheduler started with %d jobs", len(_scheduler.get_jobs()))
    return _scheduler


def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


def run_all_jobs_once():
    """Run every job immediately (useful for initial backfill / testing)."""
    logger.info("Running all jobs once...")
    job_collect_reddit()
    job_fetch_prices()
    job_fetch_fundamentals()
    job_fetch_news()
    job_run_finbert()
    job_compute_technicals()
    job_generate_recommendations()
    logger.info("All jobs completed")
