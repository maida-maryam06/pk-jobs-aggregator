"""
indeed_scraper.py

Scraper for pk.indeed.com (Indeed Pakistan) using requests + BeautifulSoup4.

Confirmed live July 2026: job listings are fully server-rendered static HTML.
No JavaScript execution required — plain requests + BS4 works.

Pagination: ?start=N  (0, 10, 20, 30, 40 → 5 pages × 10 listings = 50+ jobs)

Fields extracted per listing:
  title, company, location, salary, job_type,
  posted_date, url, description, source

HTML structure (verified from live fetch):
  Each job is a <td> containing:
    - <h2><a> for title + URL
    - company name in a span/div
    - location text
    - salary in a div (if shown)
    - job type in metadata
    - relative date ("3 days ago") in span
"""

import logging
from base_scraper import BaseScraper
from cleaner import clean_text, standardise_salary, parse_date, infer_job_type
from config import INDEED_BASE, INDEED_BASE_URL, INDEED_PAGES

logger = logging.getLogger(__name__)


class IndeedScraper(BaseScraper):
    """Scraper for pk.indeed.com using requests + BeautifulSoup4.

    Scrapes INDEED_PAGES pages of Pakistan job results, each page
    offset by 10: ?start=0, ?start=10, ..., ?start=40.
    """

    SOURCE = "Indeed"

    def _parse_card(self, card) -> dict | None:
        """Parse one Indeed job card into a canonical job dict.

        Args:
            card: BeautifulSoup Tag for one job listing card.

        Returns:
            A job dict or None if title/URL cannot be found.
        """
        # --- Title & URL ---
        title_tag = card.find("h2") or card.find("h3")
        if not title_tag:
            return None
        anchor = title_tag.find("a")
        if not anchor:
            return None

        title = clean_text(anchor.get_text())
        href  = anchor.get("href", "")
        # Indeed uses relative /rc/clk?jk=... paths
        url = INDEED_BASE + href if href.startswith("/") else href
        if not title or not url:
            return None

        # --- Company ---
        company = ""
        for selector in [
            {"data-testid": "company-name"},
            {"class": lambda c: c and "companyName" in " ".join(c)},
        ]:
            tag = card.find(attrs=selector) if isinstance(selector, dict) else None
            if tag:
                company = clean_text(tag.get_text())
                break
        if not company:
            # Fallback: look for span after the title containing company text
            spans = card.find_all("span")
            for span in spans:
                text = clean_text(span.get_text())
                if text and len(text) > 2 and len(text) < 60:
                    company = text
                    break

        # --- Location ---
        location = ""
        loc_tag = (
            card.find(attrs={"data-testid": "text-location"})
            or card.find(class_=lambda c: c and "companyLocation" in " ".join(c) if c else False)
        )
        if loc_tag:
            location = clean_text(loc_tag.get_text())

        # --- Salary ---
        salary = ""
        sal_tag = (
            card.find(attrs={"data-testid": "attribute_snippet_testid"})
            or card.find(class_=lambda c: c and "salary" in " ".join(c).lower() if c else False)
        )
        if sal_tag:
            raw_sal = clean_text(sal_tag.get_text())
            if any(c.isdigit() for c in raw_sal):
                salary = standardise_salary(raw_sal)

        # --- Job type ---
        raw_type = ""
        type_tag = card.find(class_=lambda c: c and "jobType" in " ".join(c) if c else False)
        if type_tag:
            raw_type = clean_text(type_tag.get_text())
        job_type = infer_job_type(raw_type or card.get_text())

        # --- Posted date ---
        posted_date = ""
        date_tag = card.find(class_=lambda c: c and ("date" in " ".join(c).lower()) if c else False)
        if not date_tag:
            date_tag = card.find(attrs={"data-testid": "myJobsStateDate"})
        if date_tag:
            posted_date = parse_date(clean_text(date_tag.get_text()))

        # --- Description ---
        description = ""
        desc_tag = (
            card.find(class_=lambda c: c and "summary" in " ".join(c).lower() if c else False)
            or card.find("ul")
            or card.find("p")
        )
        if desc_tag:
            description = clean_text(desc_tag.get_text())[:500]

        return {
            "title":       title,
            "company":     company or "Confidential",
            "location":    location,
            "salary":      salary,
            "job_type":    job_type,
            "posted_date": posted_date,
            "url":         url,
            "description": description,
            "source":      self.SOURCE,
        }

    def scrape(self) -> list[dict]:
        """Scrape 5 pages of Indeed Pakistan job listings.

        Pagination uses ?start=N where N = 0, 10, 20, 30, 40.
        Each page returns ~10 job cards.

        Returns:
            Deduplicated list of job dicts.
        """
        jobs: list[dict] = []
        seen_urls: set[str] = set()

        for page_num in range(INDEED_PAGES):
            start = page_num * 10
            url = f"{INDEED_BASE_URL}&start={start}"
            logger.info("[Indeed] Page %d/5: %s", page_num + 1, url)

            soup = self.get_page(url)
            if soup is None:
                logger.warning("[Indeed] Page %d failed — skipping", page_num + 1)
                continue

            # Indeed job cards are <td> or <div> elements with a job key attribute
            # Primary: find all elements containing a /rc/clk or /viewjob link + h2
            cards = []

            # Strategy 1: table cells (classic Indeed layout)
            cards = [
                td for td in soup.find_all("td")
                if td.find("h2") and td.find("a", href=lambda h: h and ("rc/clk" in str(h) or "viewjob" in str(h)))
            ]

            # Strategy 2: divs with job_seen_beacon or data-jk attribute
            if not cards:
                cards = soup.find_all("div", attrs={"data-jk": True})

            # Strategy 3: any div containing an h2 with a job link
            if not cards:
                cards = [
                    div for div in soup.find_all("div")
                    if div.find("h2")
                    and div.find("a", href=lambda h: h and ("rc/clk" in str(h) or "viewjob" in str(h)))
                    and not div.find("div", recursive=False, attrs={
                        "class": lambda c: c and any(
                            "job" in x.lower() for x in (c if isinstance(c, list) else [c])
                        )
                    })
                ]
                # Deduplicate nested divs — keep innermost
                filtered = []
                for card in cards:
                    inner = card.find(
                        lambda t: t is not card and t.name == "div"
                        and t.find("h2")
                        and t.find("a", href=lambda h: h and "rc/clk" in str(h))
                    )
                    if not inner:
                        filtered.append(card)
                cards = filtered

            logger.info("[Indeed] Page %d — found %d cards", page_num + 1, len(cards))

            for card in cards:
                job = self._parse_card(card)
                if job and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    jobs.append(job)

        logger.info("[Indeed] Total unique jobs: %d", len(jobs))
        return jobs
