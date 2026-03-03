"""
Stock Sentiment Analyzer — main entrypoint.

Starts the background scheduler and launches the Streamlit dashboard.

Usage:
    # Activate venv first:
    source .venv/bin/activate

    # Run everything:
    python main.py

    # Dashboard only (no scheduler):
    streamlit run dashboard/app.py

    # Run all jobs once (good for testing):
    python main.py --run-once
"""

import sys
import os
import logging
import subprocess
import atexit

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    run_once = "--run-once" in sys.argv

    # Initialize database tables
    from storage.database import init_db
    logger.info("Initializing database...")
    init_db()

    # Load ticker validation cache from DB
    from ingestion.ticker_extractor import load_validation_cache_from_db
    load_validation_cache_from_db()

    if run_once:
        logger.info("Running all jobs once (--run-once mode)")
        from scheduler.scheduler import run_all_jobs_once
        run_all_jobs_once()
        logger.info("Done.")
        return

    # Start background scheduler
    from scheduler.scheduler import start_scheduler, stop_scheduler
    scheduler = start_scheduler()
    atexit.register(stop_scheduler)

    # Run initial collection immediately on startup
    logger.info("Running initial data collection...")
    from scheduler.jobs import (
        job_collect_reddit,
        job_fetch_prices,
        job_fetch_fundamentals,
        job_compute_technicals,
        job_generate_recommendations,
    )
    job_collect_reddit()
    job_fetch_prices()
    job_fetch_fundamentals()
    job_compute_technicals()
    job_generate_recommendations()

    # Launch Streamlit dashboard
    dashboard_path = os.path.join(os.path.dirname(__file__), "dashboard", "app.py")
    logger.info(f"Launching Streamlit dashboard: {dashboard_path}")
    streamlit_proc = subprocess.Popen([
        sys.executable, "-m", "streamlit", "run", dashboard_path,
        "--server.port", "8501",
        "--server.headless", "true",
    ])

    print("\n" + "="*60)
    print("  Stock Sentiment Analyzer is running!")
    print("  Dashboard: http://localhost:8501")
    print("  Press Ctrl+C to stop.")
    print("="*60 + "\n")

    try:
        streamlit_proc.wait()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        streamlit_proc.terminate()
        stop_scheduler()


if __name__ == "__main__":
    main()
