"""
test_aggregator.py — Unit tests for the Pakistani Jobs Aggregator.
Run: python -m unittest test_aggregator.py -v
"""

import os, tempfile, unittest
from datetime import date
from bs4 import BeautifulSoup

from cleaner import clean_text, standardise_salary, parse_date, infer_job_type
from mustakbil_scraper import MustakbilScraper
from indeed_scraper import IndeedScraper
from storage import init_db, insert_jobs, filter_jobs

MUSTAKBIL_CARD = """
<article>
  <h3><a href="/jobs/job/1432901">Senior Python Developer</a></h3>
  <span>business TechCorp Solutions</span>
  <span>place Lahore, Pakistan</span>
  <span>payments PKR 120,000 - 180,000</span>
  <span>wifi Remote work Full Time schedule Morning Shift</span>
  <span>access_time 3 days ago</span>
  <p>We need an experienced Python Developer with Django and FastAPI.</p>
</article>
"""

# Mirrors the real Indeed Pakistan HTML structure (verified July 2026)
INDEED_CARD = """
<td>
  <h2><a href="/rc/clk?jk=abc123">Data Entry Clerk</a></h2>
  <span data-testid="company-name">Eastern Federal Union</span>
  <div data-testid="text-location">Lahore</div>
  <div>Rs 55,000 - Rs 65,000 a month</div>
  <ul><li>Legal data entry work</li><li>1 year experience required</li></ul>
  <span class="date">Posted 2 days ago</span>
</td>
"""

SAMPLE_JOBS = [
    {"title": "Python Developer", "company": "TechCorp", "location": "Lahore, Pakistan",
     "salary": "PKR 100000-150000", "job_type": "Remote", "posted_date": "2026-07-01",
     "url": "https://mustakbil.com/jobs/job/1001", "description": "Python dev needed.", "source": "Mustakbil"},
    {"title": "Marketing Manager", "company": "BrandCo", "location": "Karachi, Pakistan",
     "salary": "PKR 80000-100000", "job_type": "Full-time", "posted_date": "2026-06-30",
     "url": "https://mustakbil.com/jobs/job/1002", "description": "Marketing manager for FMCG.", "source": "Mustakbil"},
    {"title": "Data Analyst", "company": "DataFirm", "location": "Islamabad, Pakistan",
     "salary": "PKR 60000-90000", "job_type": "Full-time", "posted_date": "2026-06-29",
     "url": "https://pk.indeed.com/rc/clk?jk=xyz789", "description": "SQL and Power BI needed.", "source": "Indeed"},
]


class TestCleaner(unittest.TestCase):

    def test_01_clean_text(self):
        self.assertEqual(clean_text("  hello   world  \n"), "hello world")
        self.assertEqual(clean_text(""), "")
        self.assertEqual(clean_text(None), "")

    def test_02_standardise_salary(self):
        self.assertEqual(standardise_salary("PKR 50,000 - 75,000"), "PKR 50000-75000")
        self.assertEqual(standardise_salary("Rs. 100,000/month"), "PKR 100000")
        self.assertEqual(standardise_salary("Not disclosed"), "Not disclosed")
        self.assertEqual(standardise_salary(""), "")

    def test_03_parse_date(self):
        today = date(2026, 7, 2)
        self.assertEqual(parse_date("Today", today), "2026-07-02")
        self.assertEqual(parse_date("Yesterday", today), "2026-07-01")
        self.assertEqual(parse_date("3 days ago", today), "2026-06-29")
        self.assertEqual(parse_date("2 weeks ago", today), "2026-06-18")
        self.assertEqual(parse_date("", today), "")

    def test_04_infer_job_type(self):
        self.assertEqual(infer_job_type("Remote Full Time"), "Remote")
        self.assertEqual(infer_job_type("Part-time evening"), "Part-time")
        self.assertEqual(infer_job_type("Internship"), "Internship")
        self.assertEqual(infer_job_type("Full Time"), "Full-time")


class TestMustakbilParser(unittest.TestCase):

    def setUp(self):
        self.scraper = MustakbilScraper()

    def test_05_parse_mustakbil_card(self):
        soup = BeautifulSoup(MUSTAKBIL_CARD, "html.parser")
        job = self.scraper._parse_card(soup.find("article"))
        self.assertIsNotNone(job)
        self.assertEqual(job["title"], "Senior Python Developer")
        self.assertIn("mustakbil.com/jobs/job/1432901", job["url"])
        self.assertIn("Lahore", job["location"])
        self.assertEqual(job["salary"], "PKR 120000-180000")
        self.assertEqual(job["job_type"], "Remote")
        self.assertEqual(job["source"], "Mustakbil")


class TestIndeedParser(unittest.TestCase):

    def setUp(self):
        self.scraper = IndeedScraper()

    def test_06_parse_indeed_card(self):
        soup = BeautifulSoup(INDEED_CARD, "html.parser")
        job = self.scraper._parse_card(soup.find("td"))
        self.assertIsNotNone(job)
        self.assertEqual(job["title"], "Data Entry Clerk")
        self.assertIn("rc/clk?jk=abc123", job["url"])
        self.assertEqual(job["source"], "Indeed")
        self.assertGreater(len(job["description"]), 5)


class TestStorage(unittest.TestCase):

    def setUp(self):
        # delete=False + explicit close needed on Windows: the file handle
        # must be released before SQLite (or os.unlink) can access it.
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.db = self.tmp.name
        self.tmp.close()        # release handle so SQLite can open the file
        init_db(self.db)

    def tearDown(self):
        # Flush unreferenced connections then delete; ignore Windows lock errors.
        import gc
        gc.collect()
        try:
            os.unlink(self.db)
        except PermissionError:
            pass  # file will be cleaned up by the OS on process exit

    def test_07_insert_new_jobs(self):
        self.assertEqual(insert_jobs(SAMPLE_JOBS, db_path=self.db), 3)

    def test_08_deduplication(self):
        insert_jobs(SAMPLE_JOBS, db_path=self.db)
        self.assertEqual(insert_jobs(SAMPLE_JOBS, db_path=self.db), 0)
        new = {**SAMPLE_JOBS[0], "url": "https://mustakbil.com/jobs/job/9999"}
        self.assertEqual(insert_jobs([new], db_path=self.db), 1)

    def test_09_filter_keyword(self):
        insert_jobs(SAMPLE_JOBS, db_path=self.db)
        results = filter_jobs(keyword="python", db_path=self.db)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Python Developer")

    def test_10_filter_location_and_salary(self):
        insert_jobs(SAMPLE_JOBS, db_path=self.db)
        results = filter_jobs(location="Lahore", min_salary=100000, db_path=self.db)
        self.assertEqual(len(results), 1)
        results2 = filter_jobs(location="Karachi", min_salary=100000, db_path=self.db)
        self.assertEqual(len(results2), 0)


if __name__ == "__main__":
    unittest.main()