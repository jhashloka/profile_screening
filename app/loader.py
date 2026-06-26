"""
loader.py
---------
Database initialization and data loading utility.
"""

import os
import sqlite3
import csv
import json
from pathlib import Path

def get_connection(db_path: str) -> sqlite3.Connection:
    """
    Get a sqlite3 database connection.
    Sets row_factory to sqlite3.Row for dict-like access.
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(db_path: str):
    """
    Create the database tables using the database/schema.sql file.
    """
    schema_path = Path(__file__).resolve().parent.parent / "database" / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found at {schema_path}")

    # Ensure parent directory of db_path exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()

    conn = get_connection(db_path)
    try:
        conn.executescript(schema_sql)
        conn.commit()
        print(f"Database schema initialized successfully at '{db_path}'.")
    finally:
        conn.close()

def load_jobs_from_csv(csv_path: str, db_path: str):
    """
    Load job listings from a CSV dataset and insert/replace them into the jobs table.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found at {csv_path}")

    conn = get_connection(db_path)
    cursor = conn.cursor()

    jobs_loaded = 0
    try:
        with open(csv_path, mode="r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Map CSV column headers to SQLite table column names
                job_id = row.get("JobID", "").strip()
                if not job_id:
                    continue

                cursor.execute(
                    """
                    INSERT OR REPLACE INTO jobs 
                    (job_id, title, experience_level, years_of_experience, skills, responsibilities, keywords)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        row.get("Title", "").strip(),
                        row.get("ExperienceLevel", "").strip(),
                        row.get("YearsOfExperience", "").strip(),
                        row.get("Skills", "").strip(),
                        row.get("Responsibilities", "").strip(),
                        row.get("Keywords", "").strip(),
                    )
                )
                jobs_loaded += 1
        
        conn.commit()
        print(f"Successfully loaded {jobs_loaded} jobs from CSV into the database.")
    except Exception as e:
        conn.rollback()
        print(f"Error loading jobs from CSV: {e}")
        raise e
    finally:
        conn.close()

def get_all_jobs(db_path: str) -> list[dict]:
    """
    Retrieve all jobs from the database.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM jobs ORDER BY title ASC")
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

def get_job_by_id(job_id: str, db_path: str) -> dict:
    """
    Retrieve a specific job by its ID.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def get_screening_results_for_job(job_id: str, db_path: str) -> list[dict]:
    """
    Query screening_results joined with candidates for a given job_id.
    Returns results ordered by score descending.
    Each dict contains: rank, candidate_id, candidate_name, score, matched_skills, missing_skills, experience_match, explanation.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT 
                sr.candidate_id,
                c.name AS candidate_name,
                sr.score,
                sr.score AS total_score,
                sr.skills_score,
                sr.experience_score,
                sr.education_score,
                sr.education_level AS candidate_education_level,
                sr.experience_years AS candidate_experience_years,
                sr.matched_skills,
                sr.missing_skills,
                sr.experience_match,
                sr.explanation
            FROM screening_results sr
            JOIN candidates c ON sr.candidate_id = c.id
            WHERE sr.job_id = ?
            ORDER BY sr.score DESC
            """,
            (job_id,)
        )
        rows = cursor.fetchall()
        
        results = []
        for idx, row in enumerate(rows):
            d = dict(row)
            try:
                d["matched_skills"] = json.loads(d["matched_skills"]) if isinstance(d["matched_skills"], str) else d["matched_skills"]
            except Exception:
                pass
            try:
                d["missing_skills"] = json.loads(d["missing_skills"]) if isinstance(d["missing_skills"], str) else d["missing_skills"]
            except Exception:
                pass
            
            d["rank"] = idx + 1
            results.append(d)
        return results
    finally:
        conn.close()

if __name__ == "__main__":
    # Define paths relative to this file
    BASE_DIR = Path(__file__).resolve().parent.parent
    DEFAULT_DB = str(BASE_DIR / "database" / "profile_screening.db")
    DEFAULT_CSV = str(BASE_DIR / "data" / "job_dataset.csv")

    print("--- Running Database Initialization Test ---")
    init_db(DEFAULT_DB)

    print("\n--- Running Job Load Test ---")
    load_jobs_from_csv(DEFAULT_CSV, DEFAULT_DB)

    print("\n--- Running Verification Queries ---")
    jobs = get_all_jobs(DEFAULT_DB)
    print(f"Total jobs in database: {len(jobs)}")
    if jobs:
        print(f"First job details: {dict(jobs[0])}")
        
        test_job_id = jobs[0]["job_id"]
        single_job = get_job_by_id(test_job_id, DEFAULT_DB)
        print(f"\nRetrieved job ID '{test_job_id}' directly: {single_job}")
    else:
        print("No jobs found in database.")
