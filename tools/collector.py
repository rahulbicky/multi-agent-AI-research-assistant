"""
tools/collector.py
==================
Standalone + in-process Background Data Collection Scheduler.

Separates external API / RSS feed collection from Streamlit reruns so:
- Application startup is instant and non-blocking.
- Feeds refresh cleanly on configured intervals (Papers: 6h, Global News: 2h, India AI: 4h).
- Can be deployed and run standalone on cloud / cron / worker processes:
    python -m tools.collector --once
    python -m tools.collector --daemon --poll-seconds 300
"""

from __future__ import annotations

import argparse
import logging
import threading
import time
from typing import Optional

from core.config import settings
from core.discovery import (
    collect_all_due_feeds,
    get_global_ai_news,
    get_india_ai_updates,
    get_new_ai_models,
    get_research_papers,
    get_trending_github_ai,
)

logger = logging.getLogger(__name__)

_SCHEDULER_LOCK = threading.Lock()
_SCHEDULER_STARTED = False
_STOP_EVENT = threading.Event()


def _scheduler_loop(poll_seconds: int = 300) -> None:
    """Periodic non-blocking scheduler loop checking due TTLs across all feeds."""
    from core.organizations import get_organizations_feed

    # Kick off immediate due check asynchronously shortly after process boot
    while not _STOP_EVENT.is_set():
        try:
            collect_all_due_feeds(force_refresh=False)
            get_organizations_feed(force_refresh=False, blocking=True)
        except Exception as exc:
            logger.warning("Background feed scheduler cycle warning: %s", exc)
        _STOP_EVENT.wait(timeout=max(30, poll_seconds))


def ensure_background_scheduler_started(poll_seconds: int = 300) -> bool:
    """
    Start the singleton background collector daemon thread once per process.
    Returns True if started in this call, False if already running.
    """
    global _SCHEDULER_STARTED
    with _SCHEDULER_LOCK:
        if _SCHEDULER_STARTED:
            return False
        _SCHEDULER_STARTED = True
        thread = threading.Thread(
            target=_scheduler_loop,
            args=(poll_seconds,),
            name="ai-research-feed-collector",
            daemon=True,
        )
        thread.start()
        logger.info(
            "Background feed scheduler started (Papers=%sh, News=%sh, IndiaAI=%sh).",
            settings.research_feed_refresh_hours,
            settings.global_news_refresh_hours,
            settings.india_ai_refresh_hours,
        )
        return True


def run_once(force: bool = False, feed: Optional[str] = None) -> dict:
    """Run one synchronous collection pass (suitable for cron or CLI workers)."""
    if feed == "papers":
        return {"research_papers": get_research_papers(force_refresh=force, blocking=True)}
    if feed == "news":
        return {"global_ai_news": get_global_ai_news(force_refresh=force, blocking=True)}
    if feed == "india":
        return {"india_ai_updates": get_india_ai_updates(force_refresh=force, blocking=True)}
    if feed == "models":
        return {"new_ai_models": get_new_ai_models(force_refresh=force, blocking=True)}
    if feed == "github":
        return {"trending_github_ai": get_trending_github_ai(force_refresh=force, blocking=True)}
    return collect_all_due_feeds(force_refresh=force)


def main() -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent AI Research Assistant Background Data Collector")
    parser.add_argument("--once", action="store_true", help="Collect due feeds once and exit.")
    parser.add_argument("--force", action="store_true", help="Force refresh even if cache TTL has not expired.")
    parser.add_argument("--feed", choices=["papers", "news", "india", "models", "github"], default=None)
    parser.add_argument("--daemon", action="store_true", help="Run continuously on scheduled interval.")
    parser.add_argument("--poll-seconds", type=int, default=300, help="Wake interval for daemon mode (default: 300s).")
    args = parser.parse_args()

    if args.daemon and not args.once:
        logger.info("Starting standalone collector daemon (poll=%ss)...", args.poll_seconds)
        try:
            while True:
                results = run_once(force=args.force, feed=args.feed)
                for k, v in results.items():
                    logger.info("Collector [%s]: %d item(s)", k, len(v.get("items", [])))
                args.force = False
                time.sleep(max(30, args.poll_seconds))
        except KeyboardInterrupt:
            logger.info("Collector stopped.")
    else:
        results = run_once(force=args.force, feed=args.feed)
        for k, v in results.items():
            print(f"{k}: {len(v.get('items', []))} item(s) | updated={v.get('last_updated_iso', '')}")


if __name__ == "__main__":
    main()
