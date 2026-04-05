#!/usr/bin/env python3
"""
Main entry point for land-tracker-carmel.

Usage:
  python run.py              # scrape, update DB, regenerate dashboard
  python run.py --discover   # print Yad2 city codes found in responses
  python run.py --dashboard  # regenerate dashboard only (no scrape)
"""

import sys
import logging
import subprocess
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


def run_scrape():
    from scraper import scrape_all
    from database import init_db, upsert_listing, mark_inactive
    from dashboard import generate

    log.info("=== land-tracker-carmel starting ===")
    init_db()

    listings = scrape_all()

    if not listings:
        log.warning("No listings returned from scrape. Dashboard will not be updated.")
        return

    active_ids: set[str] = set()
    stats = {"new": 0, "price_change": 0, "unchanged": 0}

    for listing in listings:
        result = upsert_listing(listing)
        active_ids.add(listing["id"])
        stats[result["action"]] += 1
        if result["action"] == "price_change":
            log.info(
                "Price change for %s: %s → %s",
                listing["id"],
                result["old_price"],
                listing.get("price"),
            )

    mark_inactive(active_ids)

    log.info(
        "DB updated — new: %d | price changes: %d | unchanged: %d",
        stats["new"], stats["price_change"], stats["unchanged"],
    )

    path = generate()
    log.info("Opening dashboard: %s", path)
    subprocess.run(["open", path], check=False)
    log.info("=== Done ===")


def run_discover():
    from scraper import discover_area_codes
    discover_area_codes()


def run_dashboard_only():
    from database import init_db
    from dashboard import generate
    init_db()
    path = generate()
    subprocess.run(["open", path], check=False)


if __name__ == "__main__":
    args = sys.argv[1:]

    if "--discover" in args:
        run_discover()
    elif "--dashboard" in args:
        run_dashboard_only()
    else:
        run_scrape()
