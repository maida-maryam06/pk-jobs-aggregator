"""
base_scraper.py

Abstract base class for all site scrapers.

Provides:
  - Random User-Agent rotation across requests
  - Random sleep between requests (1–3 s, configurable in config.py)
  - Retry logic with exponential back-off (up to MAX_RETRIES attempts)
  - A standard get_page(url) method that returns a BeautifulSoup tree
  - Abstract scrape() that each concrete subclass must implement
"""

import random
import time
import logging
from abc import ABC, abstractmethod

import requests
from bs4 import BeautifulSoup

from config import (
    USER_AGENTS,
    SLEEP_MIN, SLEEP_MAX,
    MAX_RETRIES, RETRY_BACKOFF,
    REQUEST_TIMEOUT,
)

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Abstract base class for job-listing scrapers.

    Concrete subclasses implement scrape() and return a list of job dicts
    with the canonical fields:
        title, company, location, salary, job_type,
        posted_date, url, description, source
    """

    SOURCE = "unknown"   # overridden by each subclass

    def __init__(self):
        self.session = requests.Session()

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _random_headers(self) -> dict:
        """Build a request-headers dict with a randomly chosen User-Agent."""
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

    def _sleep(self):
        """Sleep for a random duration between SLEEP_MIN and SLEEP_MAX seconds."""
        duration = random.uniform(SLEEP_MIN, SLEEP_MAX)
        logger.debug("Sleeping %.2f s", duration)
        time.sleep(duration)

    def get_page(self, url: str) -> BeautifulSoup | None:
        """Fetch a URL and return a parsed BeautifulSoup tree.

        Rotates the User-Agent on every call, sleeps between requests,
        and retries up to MAX_RETRIES times on failure with exponential
        back-off.

        Args:
            url: The URL to fetch.

        Returns:
            A BeautifulSoup object for the page, or None if all retries fail.
        """
        self._sleep()
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self.session.get(
                    url,
                    headers=self._random_headers(),
                    timeout=REQUEST_TIMEOUT,
                )
                response.raise_for_status()
                return BeautifulSoup(response.text, "html.parser")
            except requests.RequestException as exc:
                wait = RETRY_BACKOFF * attempt
                logger.warning(
                    "Attempt %d/%d failed for %s — %s. Retrying in %.1f s …",
                    attempt, MAX_RETRIES, url, exc, wait,
                )
                time.sleep(wait)
        logger.error("All %d retries exhausted for %s", MAX_RETRIES, url)
        return None

    # ------------------------------------------------------------------
    # Interface
    # ------------------------------------------------------------------

    @abstractmethod
    def scrape(self) -> list[dict]:
        """Scrape job listings and return them as a list of dicts.

        Each dict must contain the canonical keys:
            title, company, location, salary, job_type,
            posted_date, url, description, source

        Returns:
            List of job listing dicts, deduplicated by URL.
        """
