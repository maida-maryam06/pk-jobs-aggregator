"""
config.py - Pakistani Jobs Aggregator configuration
"""

import os

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
CSV_FILE   = os.path.join(OUTPUT_DIR, "jobs.csv")
JSON_FILE  = os.path.join(OUTPUT_DIR, "jobs.json")
DB_FILE    = os.path.join(OUTPUT_DIR, "jobs.db")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Anti-bot: 5 real browser User-Agents
# ---------------------------------------------------------------------------
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

# ---------------------------------------------------------------------------
# Anti-bot: timing
# ---------------------------------------------------------------------------
SLEEP_MIN       = 1.0
SLEEP_MAX       = 3.0
MAX_RETRIES     = 3
RETRY_BACKOFF   = 2.0
REQUEST_TIMEOUT = 15

# ---------------------------------------------------------------------------
# Source 1: Mustakbil.com — 5 city/category URLs (~20 jobs each = 100+)
# ---------------------------------------------------------------------------
MUSTAKBIL_BASE = "https://www.mustakbil.com"
MUSTAKBIL_URLS = [
    "https://www.mustakbil.com/jobs/pakistan/lahore",
    "https://www.mustakbil.com/jobs/pakistan/karachi",
    "https://www.mustakbil.com/jobs/pakistan/islamabad",
    "https://www.mustakbil.com/jobs/pakistan/online",
    "https://www.mustakbil.com/jobs/pakistan/entry-level",
]

# ---------------------------------------------------------------------------
# Source 2: Indeed Pakistan — 5 pages via ?start=N (10 jobs/page = 50+)
# Confirmed working July 2026: static HTML, no JS required.
# Pagination: ?start=0, ?start=10, ?start=20, ?start=30, ?start=40
# ---------------------------------------------------------------------------
INDEED_BASE     = "https://pk.indeed.com"
INDEED_BASE_URL = "https://pk.indeed.com/Pakistan-jobs?q=jobs&l=Pakistan"
INDEED_PAGES    = 5   # pages 1-5 (start=0,10,20,30,40)

# ---------------------------------------------------------------------------
# Scheduler
# ---------------------------------------------------------------------------
SCHEDULE_INTERVAL_HOURS = 24
