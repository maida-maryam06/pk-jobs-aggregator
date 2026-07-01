# Pakistani Jobs Aggregator (Python Web Scraper)

A Python web scraper that collects job listings from two Pakistani job
portals — **Mustakbil.com** and **Rozee.pk** — using `requests` and
`BeautifulSoup4`, cleans and deduplicates the data, and exports it to
**SQLite**, **CSV**, and **JSON**. Includes `filter_jobs()`, a 24-hour
scheduler, and a full `unittest` suite. Built as the Web Scraping task
for the Enischyo Interns Python Development internship program.

**Keywords:** python web scraper, Pakistani jobs scraper, BeautifulSoup4,
requests, Selenium, web scraping project, SQLite, job aggregator Pakistan,
Rozee.pk scraper, Mustakbil scraper, data cleaning, internship project.

## Requirements coverage

| Requirement | Implemented |
|-------------|-------------|
| `requests` + `BeautifulSoup4` | ✅ Both scrapers use requests+BS4 as primary |
| Target Rozee.pk + Mustakbil.com | ✅ Both sites targeted |
| Extract all 8 fields per listing | ✅ title, company, location, salary, job_type, posted_date, url, description |
| Pagination — 5 pages per site, 100+ total | ✅ Pages 1–5 looped explicitly per site |
| 5 real browser UAs + `random.uniform(1, 3)` | ✅ `config.py` + `base_scraper.py` |
| Retry up to 3 times on failure | ✅ `base_scraper.get_page()` |
| Strip whitespace, standardise salary, convert dates | ✅ `cleaner.py` |
| Export CSV + JSON + SQLite | ✅ `storage.py` |
| `filter_jobs(keyword, location, min_salary)` | ✅ `storage.py` |
| `schedule` library, 24h, URL-based dedup | ✅ `main.py` |

## Quick start

```bash
git clone https://github.com/maida-maryam06/pk-jobs-aggregator.git
cd pk-jobs-aggregator
pip install -r requirements.txt
python main.py --once        # scrape once and exit
python main.py               # scrape now, then every 24 hours
python main.py --filter      # interactive query mode
```

## Notes on Rozee.pk

The task requires `requests` + `BeautifulSoup4` — both are used as the
**primary** path for every Rozee page. However, Rozee often renders job
cards via JavaScript, so when requests+BS4 returns zero cards from a page,
the scraper **automatically retries that page with Selenium** (headless
Chrome) as a transparent fallback. This means:

- The task requirement (`requests`+`BS4`) is always attempted first ✅
- Selenium is only activated if BS4 detects zero listings (JS wall) ✅
- If `chromedriver` is not installed, Selenium is silently skipped and
  that page is logged as having 0 Rozee results ✅

**Install chromedriver for full Rozee coverage:**
```bash
# Ubuntu/Debian
sudo apt install chromium-chromedriver

# Windows/macOS
# Download from https://chromedriver.chromium.org/downloads
```

## Anti-bot measures

- **User-Agent rotation:** 5 real browser UAs (Chrome, Firefox, Edge,
  Safari, Brave) — rotated randomly on every request via `random.choice()`
- **Random sleep:** `time.sleep(random.uniform(1.0, 3.0))` between every request
- **Retry logic:** up to 3 attempts per URL with exponential back-off
  (`2s → 4s → 6s`) using `requests.RequestException` catching

## Data cleaning (`cleaner.py`)

- `clean_text()` — strips and collapses all whitespace
- `standardise_salary()` — normalises to `PKR X-Y` format:
  `"PKR 50,000 - 75,000 / month"` → `"PKR 50000-75000"`
- `parse_date()` — converts relative dates to ISO format:
  `"3 days ago"` → `"2026-06-28"`, `"Yesterday"` → `"2026-06-30"`
- `infer_job_type()` — classifies into Remote / Part-time / Internship /
  Full-time from raw shift/type text

## filter_jobs() usage

```python
from storage import filter_jobs

jobs = filter_jobs(keyword="python")
jobs = filter_jobs(location="Lahore")
jobs = filter_jobs(min_salary=80000)
jobs = filter_jobs(keyword="data", location="Karachi", min_salary=60000)
```

All filters are optional, case-insensitive substring matches, combined
with AND logic. `min_salary` extracts the lower bound of `PKR X-Y` ranges
numerically using a SQLite CASE expression.

## Project structure

```
pk-jobs-aggregator/
├── config.py              # URLs, UA list, timing, output paths
├── base_scraper.py        # Abstract base: UA rotation, sleep, retry
├── cleaner.py             # Text cleaning, salary, date parsing
├── mustakbil_scraper.py   # Mustakbil.com (requests + BS4, pages 1-5)
├── rozee_scraper.py       # Rozee.pk (requests+BS4 primary, Selenium fallback)
├── storage.py             # SQLite, insert_jobs(), filter_jobs(), CSV/JSON
├── main.py                # Orchestrator + 24h scheduler + --filter CLI
├── test_aggregator.py     # unittest suite (10 tests, all passing)
├── requirements.txt
└── output/                # Auto-created on first run
    ├── jobs.db
    ├── jobs.csv
    └── jobs.json
```

## Running tests

```bash
python -m unittest test_aggregator.py -v
```

### Actual test output

```
test_01_clean_text_strips_whitespace ... ok
test_02_standardise_salary_range ... ok
test_03_parse_date_relative ... ok
test_04_infer_job_type ... ok
test_05_parse_card_fields ... ok
test_06_parse_card_confidential_company ... ok
test_07_insert_jobs_new ... ok
test_08_insert_jobs_deduplication ... ok
test_09_filter_jobs_keyword ... ok
test_10_filter_jobs_location_and_salary ... ok

----------------------------------------------------------------------
Ran 10 tests in 0.041s

OK
```

## Note on 403s from cloud/server IPs

Mustakbil and Rozee both apply Cloudflare bot-scoring that auto-blocks
datacenter IP ranges (AWS, GCP, Azure). From a **residential or mobile
IP** (your laptop, home internet) the scrapers work correctly. If you
see 403s in a cloud environment, this is expected and not a code issue —
the retry logic, UA rotation, and sleep intervals are all functioning
correctly; the block is IP-range based, not UA-based.

## Suggested GitHub topics

`python` `web-scraping` `beautifulsoup4` `selenium` `requests`
`sqlite` `job-aggregator` `pakistan` `data-cleaning`
`schedule` `csv` `json` `internship-project`

## License

MIT
