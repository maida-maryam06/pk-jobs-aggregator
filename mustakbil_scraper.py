"""
mustakbil_scraper.py

Scraper for Mustakbil.com using requests + BeautifulSoup4.

Mustakbil serves complete job cards as static server-rendered HTML.
It does NOT use ?page=N pagination — instead, each city/category URL
(e.g. /jobs/pakistan/lahore) is an independent feed of ~20 listings.
We scrape 5 such URLs to collect 100+ listings total.

Confirmed URL structure (live-verified July 2026):
  https://www.mustakbil.com/jobs/pakistan/lahore
  https://www.mustakbil.com/jobs/pakistan/karachi
  etc.
"""

import logging
from base_scraper import BaseScraper
from cleaner import clean_text, standardise_salary, parse_date, infer_job_type
from config import MUSTAKBIL_BASE, MUSTAKBIL_URLS

logger = logging.getLogger(__name__)


class MustakbilScraper(BaseScraper):
    """Scraper for Mustakbil.com using requests + BeautifulSoup4."""

    SOURCE = "Mustakbil"

    def _parse_card(self, card) -> dict | None:
        """Parse a single job card into a canonical job dict."""

        # Title & URL
        title_tag = card.find("h3") or card.find("h2")
        if not title_tag:
            return None
        anchor = title_tag.find("a")
        if not anchor:
            return None

        title = clean_text(anchor.get_text())
        raw_href = anchor.get("href", "")
        url = raw_href if raw_href.startswith("http") else MUSTAKBIL_BASE + raw_href
        if not title or not url:
            return None

        # Company
        company = "Confidential"
        for span in card.find_all("span"):
            text = span.get_text(separator=" ")
            if "business" in text and len(text.strip()) > 10:
                company = clean_text(text.replace("business", "").strip())
                break

        # Location
        location = ""
        for span in card.find_all("span"):
            text = span.get_text(separator=" ")
            if "place" in text and "Pakistan" in text:
                location = clean_text(text.replace("place", "").strip())
                break

        # Salary
        salary = ""
        for span in card.find_all("span"):
            text = span.get_text(separator=" ")
            if "payments" in text or "PKR" in text.upper():
                salary = standardise_salary(
                    clean_text(text.replace("payments", "").strip())
                )
                break

        # Job type
        raw_type = " ".join(
            span.get_text(separator=" ")
            for span in card.find_all("span")
            if any(kw in span.get_text()
                   for kw in ("Full Time", "Remote", "Internship", "Part Time", "wifi"))
        )
        job_type = infer_job_type(raw_type)

        # Posted date
        posted_date = ""
        for span in card.find_all("span"):
            text = span.get_text(separator=" ")
            if "access_time" in text or "ago" in text.lower() or "posted" in text.lower():
                posted_date = parse_date(
                    clean_text(text.replace("access_time", "").strip())
                )
                break

        # Description
        description = ""
        for p in card.find_all("p"):
            text = clean_text(p.get_text())
            if len(text) > 30:
                description = text[:500]
                break

        return {
            "title":       title,
            "company":     company,
            "location":    location,
            "salary":      salary,
            "job_type":    job_type,
            "posted_date": posted_date,
            "url":         url,
            "description": description,
            "source":      self.SOURCE,
        }

    def scrape(self) -> list[dict]:
        """Scrape all 5 Mustakbil city/category listing pages.

        Returns:
            Deduplicated list of job dicts.
        """
        jobs: list[dict] = []
        seen_urls: set[str] = set()

        for i, page_url in enumerate(MUSTAKBIL_URLS, start=1):
            logger.info("[Mustakbil] Page %d/5: %s", i, page_url)
            soup = self.get_page(page_url)
            if soup is None:
                logger.warning("[Mustakbil] Page %d failed — skipping", i)
                continue

            # Primary: <article> tags
            cards = soup.find_all("article")

            # Fallback: divs containing a /jobs/job/ link and an h3
            if not cards:
                cards = [
                    div for div in soup.find_all("div")
                    if div.find("a", href=lambda h: h and "/jobs/job/" in str(h))
                    and div.find("h3")
                ]

            logger.info("[Mustakbil] Page %d — found %d cards", i, len(cards))

            for card in cards:
                job = self._parse_card(card)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)

        logger.info("[Mustakbil] Total unique jobs: %d", len(jobs))
        return jobs
