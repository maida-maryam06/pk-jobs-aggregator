"""
main.py — Pakistani Jobs Aggregator

Sources: Mustakbil.com + Indeed Pakistan (both requests + BeautifulSoup4)

Usage:
    python main.py          # scrape now, then every 24 hours
    python main.py --once   # scrape once and exit
    python main.py --filter # interactive query mode
"""

import argparse
import logging
import time
import schedule

from mustakbil_scraper import MustakbilScraper
from indeed_scraper import IndeedScraper
from storage import insert_jobs, export_csv, export_json, filter_jobs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")


def run_scrape():
    """Run all scrapers, insert new jobs, export to CSV/JSON."""
    logger.info("=" * 60)
    logger.info("Starting scrape run")
    logger.info("=" * 60)

    all_jobs = []

    # Source 1: Mustakbil (requests + BS4)
    logger.info("── Mustakbil scraper (requests + BS4) ──")
    try:
        jobs = MustakbilScraper().scrape()
        logger.info("Mustakbil: collected %d jobs", len(jobs))
        all_jobs.extend(jobs)
    except Exception as exc:
        logger.error("Mustakbil scraper failed: %s", exc)

    # Source 2: Indeed Pakistan (requests + BS4)
    logger.info("── Indeed Pakistan scraper (requests + BS4) ──")
    try:
        jobs = IndeedScraper().scrape()
        logger.info("Indeed: collected %d jobs", len(jobs))
        all_jobs.extend(jobs)
    except Exception as exc:
        logger.error("Indeed scraper failed: %s", exc)

    logger.info("Total collected: %d", len(all_jobs))
    new_count = insert_jobs(all_jobs)
    logger.info("New jobs inserted into SQLite: %d", new_count)

    csv_count  = export_csv()
    json_count = export_json()
    logger.info("Exported %d jobs to CSV, %d to JSON", csv_count, json_count)
    logger.info("Scrape run complete.")


def interactive_filter():
    """Interactive CLI for querying stored jobs."""
    print("\n=== Pakistani Jobs Aggregator — Filter Mode ===")
    keyword     = input("Keyword (title/description): ").strip() or None
    location    = input("Location (city):            ").strip() or None
    min_sal_str = input("Min salary (PKR integer):   ").strip()
    min_salary  = None
    if min_sal_str:
        try:
            min_salary = int(min_sal_str.replace(",", "").replace(" ", ""))
        except ValueError:
            print("Invalid salary — ignoring.")

    results = filter_jobs(keyword=keyword, location=location, min_salary=min_salary)
    if not results:
        print("\nNo matching jobs found.")
        return

    print(f"\n{len(results)} job(s) found:\n")
    print(f"{'#':<4} {'Title':<38} {'Location':<20} {'Type':<16} {'Source'}")
    print("-" * 100)
    for i, job in enumerate(results, 1):
        print(f"{i:<4} {job['title'][:36]:<38} {job['location'][:18]:<20} "
              f"{job['job_type'][:14]:<16} {job['source']}")


def main():
    parser = argparse.ArgumentParser(description="Pakistani Jobs Aggregator")
    parser.add_argument("--once",   action="store_true", help="Run once and exit")
    parser.add_argument("--filter", action="store_true", dest="filter_mode")
    args = parser.parse_args()

    if args.filter_mode:
        interactive_filter()
        return

    run_scrape()

    if args.once:
        logger.info("--once flag set. Exiting.")
        return

    from config import SCHEDULE_INTERVAL_HOURS
    schedule.every(SCHEDULE_INTERVAL_HOURS).hours.do(run_scrape)
    logger.info("Scheduler active: every %dh. Ctrl+C to stop.", SCHEDULE_INTERVAL_HOURS)
    try:
        while True:
            schedule.run_pending()
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Stopped.")


if __name__ == "__main__":
    main()
