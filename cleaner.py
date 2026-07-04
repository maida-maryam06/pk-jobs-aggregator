"""
cleaner.py

Data cleaning utilities for the Pakistani Jobs Aggregator.

Handles:
  - Whitespace normalisation for all string fields
  - Salary string standardisation  (e.g. "PKR 50,000 - 75,000 / month" → "PKR 50000-75000")
  - Relative date conversion       (e.g. "2 days ago" → "2026-07-01")
  - Job-type inference from raw text
"""

import re
from datetime import date, timedelta


# ---------------------------------------------------------------------------
# General
# ---------------------------------------------------------------------------

def clean_text(text: str) -> str:
    """Strip leading/trailing whitespace and collapse internal whitespace.

    Args:
        text: Raw string from the HTML parser, may contain newlines/tabs.

    Returns:
        Cleaned string, or empty string if input is None/empty.
    """
    if not text:
        return ""
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# Salary
# ---------------------------------------------------------------------------

_SALARY_NOISE = re.compile(
    r"(per month|/month|month|per annum|p\.a\.|annually|pkr|rs\.?|,|\s)",
    flags=re.IGNORECASE,
)
_SALARY_RANGE = re.compile(r"(\d+)\s*[-–to]+\s*(\d+)")
_SINGLE_AMT   = re.compile(r"(\d+)")


def standardise_salary(raw: str) -> str:
    """Convert a messy salary string into a canonical PKR range or amount.

    Examples:
        "PKR 50,000 - 75,000"  →  "PKR 50000-75000"
        "Rs. 100,000/month"    →  "PKR 100000"
        "Not disclosed"        →  "Not disclosed"
        ""                     →  ""

    Args:
        raw: The salary string as scraped from the HTML.

    Returns:
        A standardised salary string, or the original (cleaned) text if
        no numeric amount can be detected.
    """
    if not raw:
        return ""
    cleaned = clean_text(raw)
    stripped = _SALARY_NOISE.sub("", cleaned)
    m = _SALARY_RANGE.search(stripped)
    if m:
        lo, hi = m.group(1), m.group(2)
        return f"PKR {lo}-{hi}"
    m2 = _SINGLE_AMT.search(stripped)
    if m2:
        return f"PKR {m2.group(1)}"
    return cleaned


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------

_RELATIVE_PATTERNS = [
    (re.compile(r"just now|today",            re.I), 0),
    (re.compile(r"(\d+)\s+hour",             re.I), None),  # treated as today
    (re.compile(r"yesterday",                re.I), 1),
    (re.compile(r"(\d+)\s+day",              re.I), "days"),
    (re.compile(r"(\d+)\s+week",             re.I), "weeks"),
    (re.compile(r"(\d+)\s+month",            re.I), "months"),
]


def parse_date(raw: str, today: date = None) -> str:
    """Convert a relative or absolute date string to an ISO date (YYYY-MM-DD).

    Handles:
        "Just now" / "Today"    →  today
        "2 hours ago"           →  today
        "Yesterday"             →  today - 1 day
        "3 days ago"            →  today - 3 days
        "2 weeks ago"           →  today - 14 days
        "1 month ago"           →  today - 30 days
        "Recently posted"       →  today (fallback)
        "2026-06-15"            →  "2026-06-15" (pass-through)
        ""                      →  ""

    Args:
        raw:   The date string as scraped from the HTML.
        today: Reference date (defaults to date.today(); injectable for tests).

    Returns:
        ISO date string YYYY-MM-DD, or empty string if input is empty.
    """
    if not raw:
        return ""
    cleaned = clean_text(raw)

    # Already an ISO date.
    if re.match(r"\d{4}-\d{2}-\d{2}", cleaned):
        return cleaned[:10]

    today = today or date.today()

    for pattern, offset in _RELATIVE_PATTERNS:
        m = pattern.search(cleaned)
        if m:
            if offset == 0 or offset is None:
                return today.isoformat()
            if offset == 1:
                return (today - timedelta(days=1)).isoformat()
            if offset == "days":
                return (today - timedelta(days=int(m.group(1)))).isoformat()
            if offset == "weeks":
                return (today - timedelta(weeks=int(m.group(1)))).isoformat()
            if offset == "months":
                return (today - timedelta(days=int(m.group(1)) * 30)).isoformat()

    # Catch-all for strings like "Recently posted".
    if cleaned:
        return today.isoformat()
    return ""


# ---------------------------------------------------------------------------
# Job type
# ---------------------------------------------------------------------------

_TYPE_PATTERNS = [
    (re.compile(r"\bremote\b|\bonline\b|\bwork[\s-]from[\s-]home\b|\bwfh\b", re.I), "Remote"),
    (re.compile(r"\bpart[\s-]time\b",                                           re.I), "Part-time"),
    (re.compile(r"\bfreelance\b|\bcontract\b",                                  re.I), "Freelance/Contract"),
    (re.compile(r"\binternship\b|\bintern\b",                                   re.I), "Internship"),
    (re.compile(r"\bfull[\s-]time\b",                                           re.I), "Full-time"),
]


def infer_job_type(raw: str) -> str:
    """Infer a canonical job type from a raw type/shift/description string.

    Tries each pattern in priority order (Remote before Part-time, etc.)
    and returns the first match, or "Full-time" as the default.

    Args:
        raw: Raw job type or shift text from the scraper.

    Returns:
        One of: "Remote", "Part-time", "Freelance/Contract",
                "Internship", "Full-time".
    """
    if not raw:
        return "Full-time"
    for pattern, label in _TYPE_PATTERNS:
        if pattern.search(raw):
            return label
    return "Full-time"
