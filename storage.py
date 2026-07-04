"""
storage.py

Handles all data persistence for the Pakistani Jobs Aggregator.

Responsibilities:
  - Create and maintain the SQLite jobs table
  - Insert only NEW jobs (deduplicated by URL)
  - Export all stored jobs to CSV and JSON files
  - Provide filter_jobs() for querying the SQLite database
"""

import csv
import json
import logging
import sqlite3
from datetime import datetime, timezone

from config import CSV_FILE, JSON_FILE, DB_FILE

logger = logging.getLogger(__name__)

# Canonical column order used everywhere (SQLite, CSV, JSON).
COLUMNS = [
    "id",
    "title",
    "company",
    "location",
    "salary",
    "job_type",
    "posted_date",
    "url",
    "description",
    "source",
    "scraped_at",
]

# Salary column as plain integer for min_salary filtering.
# We extract the lower bound of "PKR 50000-75000" → 50000.
_SALARY_PARSE_SQL = """
    CAST(
        CASE
            WHEN salary GLOB 'PKR *-*'
                THEN REPLACE(SUBSTR(salary, 5, INSTR(SUBSTR(salary, 5), '-') - 1), ',', '')
            WHEN salary GLOB 'PKR *'
                THEN REPLACE(SUBSTR(salary, 5), ',', '')
            ELSE '0'
        END
        AS INTEGER
    )
"""


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

def init_db(db_path: str = DB_FILE) -> sqlite3.Connection:
    """Open (or create) the SQLite database and ensure the jobs table exists.

    The URL column has a UNIQUE constraint so that INSERT OR IGNORE
    naturally deduplicates on re-runs.

    Args:
        db_path: Path to the SQLite file (default from config).

    Returns:
        An open sqlite3.Connection.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT,
            company     TEXT,
            location    TEXT,
            salary      TEXT,
            job_type    TEXT,
            posted_date TEXT,
            url         TEXT UNIQUE,
            description TEXT,
            source      TEXT,
            scraped_at  TEXT
        )
    """)
    conn.commit()
    return conn


# ---------------------------------------------------------------------------
# Insert
# ---------------------------------------------------------------------------

def insert_jobs(jobs: list[dict], db_path: str = DB_FILE) -> int:
    """Insert a list of job dicts into the database, skipping duplicates.

    Deduplication is enforced by the UNIQUE constraint on `url`.
    INSERT OR IGNORE silently skips any job whose URL already exists.

    Args:
        jobs:    List of job dicts with the canonical fields.
        db_path: Path to the SQLite file.

    Returns:
        Number of new jobs actually inserted (0 if all were duplicates).
    """
    if not jobs:
        return 0

    conn = init_db(db_path)
    now = datetime.now(timezone.utc).isoformat()
    inserted = 0

    for job in jobs:
        try:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO jobs
                    (title, company, location, salary, job_type,
                     posted_date, url, description, source, scraped_at)
                VALUES
                    (:title, :company, :location, :salary, :job_type,
                     :posted_date, :url, :description, :source, :scraped_at)
                """,
                {**job, "scraped_at": now},
            )
            if cur.rowcount:
                inserted += 1
        except sqlite3.Error as exc:
            logger.warning("DB insert error for %s — %s", job.get("url"), exc)

    conn.commit()
    conn.close()
    logger.info("Inserted %d new job(s) (skipped %d duplicate(s))",
                inserted, len(jobs) - inserted)
    return inserted


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_csv(db_path: str = DB_FILE, csv_path: str = CSV_FILE) -> int:
    """Export all jobs from the database to a CSV file.

    Args:
        db_path:  Path to the SQLite file.
        csv_path: Destination CSV path.

    Returns:
        Number of rows written.
    """
    conn = init_db(db_path)
    rows = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM jobs ORDER BY scraped_at DESC"
    ).fetchall()
    conn.close()

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row))

    logger.info("Exported %d jobs to %s", len(rows), csv_path)
    return len(rows)


def export_json(db_path: str = DB_FILE, json_path: str = JSON_FILE) -> int:
    """Export all jobs from the database to a JSON file.

    Args:
        db_path:   Path to the SQLite file.
        json_path: Destination JSON path.

    Returns:
        Number of records written.
    """
    conn = init_db(db_path)
    rows = conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM jobs ORDER BY scraped_at DESC"
    ).fetchall()
    conn.close()

    data = [dict(row) for row in rows]
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    logger.info("Exported %d jobs to %s", len(data), json_path)
    return len(data)


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------

def filter_jobs(
    keyword: str = None,
    location: str = None,
    min_salary: int = None,
    db_path: str = DB_FILE,
) -> list[dict]:
    """Query the SQLite database with optional filters.

    All filters are optional and combined with AND logic when provided.
    Text filters are case-insensitive substring matches (SQL LIKE).
    The salary filter extracts the lower bound of a "PKR X-Y" range and
    compares it numerically.

    Args:
        keyword:    Search term matched against title AND description
                    (e.g. "python", "marketing").
        location:   City substring matched against the location field
                    (e.g. "Lahore", "Karachi").
        min_salary: Minimum salary in PKR (integer). Only jobs whose
                    lower salary bound is >= this value are returned.
        db_path:    Path to the SQLite file.

    Returns:
        List of matching job dicts (all canonical fields + id + scraped_at).

    Example:
        >>> filter_jobs(keyword="python", location="Lahore", min_salary=60000)
    """
    conn = init_db(db_path)
    conditions = []
    params: list = []

    if keyword:
        conditions.append("(title LIKE ? OR description LIKE ?)")
        params.extend([f"%{keyword}%", f"%{keyword}%"])

    if location:
        conditions.append("location LIKE ?")
        params.append(f"%{location}%")

    if min_salary is not None:
        conditions.append(f"{_SALARY_PARSE_SQL} >= ?")
        params.append(min_salary)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"SELECT {', '.join(COLUMNS)} FROM jobs {where} ORDER BY scraped_at DESC"

    rows = conn.execute(sql, params).fetchall()
    conn.close()

    results = [dict(row) for row in rows]
    logger.info(
        "filter_jobs(keyword=%r, location=%r, min_salary=%r) → %d result(s)",
        keyword, location, min_salary, len(results),
    )
    return results
