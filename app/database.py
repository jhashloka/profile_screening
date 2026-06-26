"""
database.py
-----------
SQLite database setup and query helpers.

This module initializes the SQLite database, creates the required tables:
  1. jobs: parsed from job_dataset.csv
  2. candidates: stores parsed resume info
  3. screening_results: stores matching/scoring evaluation results

It runs fully offline and persists the project's data.
"""

import sqlite3
import json
from pathlib import Path
import pandas as pd

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "profile_screening.db"
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "job_dataset.csv"

def get_db_connection() -> sqlite3.Connection:
    """
    Establish a connection to the SQLite database.
    Ensures that parent directories exist.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """
    Initialize the database by creating tables and ingesting the job CSV
    if the jobs table is empty.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Create jobs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            job_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            experience_level TEXT,
            years_of_experience TEXT,
            skills TEXT,
            responsibilities TEXT,
            keywords TEXT
        )
    """)

    # 2. Create candidates table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS candidates (
            candidate_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            skills TEXT, -- JSON list of normalized skills
            education_level TEXT,
            education_rank INTEGER,
            experience_years REAL,
            raw_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 3. Create screening_results table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS screening_results (
            result_id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL,
            job_id TEXT NOT NULL,
            skills_score REAL,
            experience_score REAL,
            education_score REAL,
            total_score REAL,
            matched_skills TEXT, -- JSON list of matched skills
            missing_skills TEXT, -- JSON list of missing skills
            experience_match TEXT,
            explanation TEXT,
            screened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (candidate_id) REFERENCES candidates (candidate_id) ON DELETE CASCADE,
            FOREIGN KEY (job_id) REFERENCES jobs (job_id) ON DELETE CASCADE
        )
    """)

    conn.commit()

    # Ingest CSV if jobs table is empty
    cursor.execute("SELECT COUNT(*) FROM jobs")
    count = cursor.fetchone()[0]

    if count == 0:
        print("Database is empty. Ingesting job dataset from CSV...")
        if CSV_PATH.exists():
            try:
                df = pd.read_csv(CSV_PATH)
                # Re-map/verify column names
                # Expected columns: JobID, Title, ExperienceLevel, YearsOfExperience, Skills, Responsibilities, Keywords
                for _, row in df.iterrows():
                    job_id = str(row.get("JobID", ""))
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
                            str(row.get("Title", "")),
                            str(row.get("ExperienceLevel", "")),
                            str(row.get("YearsOfExperience", "")),
                            str(row.get("Skills", "")),
                            str(row.get("Responsibilities", "")),
                            str(row.get("Keywords", ""))
                        )
                    )
                conn.commit()
                print(f"Successfully ingested {len(df)} jobs into the database.")
            except Exception as e:
                print(f"Error reading or ingesting CSV: {e}")
        else:
            print(f"Warning: Job dataset CSV not found at {CSV_PATH}")

    conn.close()

def save_candidate(name: str, skills: list[str], edu_level: str, edu_rank: int, experience_years: float, raw_text: str) -> int:
    """
    Save a parsed candidate profile to the database.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO candidates (name, skills, education_level, education_rank, experience_years, raw_text)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (name, json.dumps(skills), edu_level, edu_rank, experience_years, raw_text)
    )
    conn.commit()
    candidate_id = cursor.lastrowid
    conn.close()
    return candidate_id

def get_candidate(candidate_id: int) -> dict:
    """
    Retrieve a candidate profile by ID.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM candidates WHERE candidate_id = ?", (candidate_id,))
    row = cursor.fetchone()
    conn.close()

    if row:
        res = dict(row)
        res["skills"] = json.loads(res["skills"]) if res["skills"] else []
        return res
    return None

def get_jobs() -> list[dict]:
    """
    Retrieve all jobs in the database.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs ORDER BY title ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_job_by_id(job_id: str) -> dict:
    """
    Retrieve a specific job by its ID.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def save_screening_result(candidate_id: int, job_id: str, scores: dict, matched_skills: list[str], missing_skills: list[str], experience_match: str, explanation: str) -> int:
    """
    Save a screening evaluation result to the database.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO screening_results 
        (candidate_id, job_id, skills_score, experience_score, education_score, total_score, matched_skills, missing_skills, experience_match, explanation)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            candidate_id,
            job_id,
            scores.get("skills_score", 0.0),
            scores.get("experience_score", 0.0),
            scores.get("education_score", 0.0),
            scores.get("total_score", 0.0),
            json.dumps(matched_skills),
            json.dumps(missing_skills),
            experience_match,
            explanation
        )
    )
    conn.commit()
    result_id = cursor.lastrowid
    conn.close()
    return result_id

def get_results_for_job(job_id: str) -> list[dict]:
    """
    Retrieve all screening results for a job, ranked by total score descending.
    Includes candidate name and details.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT 
            sr.*, 
            c.name AS candidate_name,
            c.experience_years AS candidate_experience_years,
            c.education_level AS candidate_education_level
        FROM screening_results sr
        JOIN candidates c ON sr.candidate_id = c.candidate_id
        WHERE sr.job_id = ?
        ORDER BY sr.total_score DESC
        """,
        (job_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    results = []
    for r in rows:
        d = dict(r)
        d["matched_skills"] = json.loads(d["matched_skills"]) if d["matched_skills"] else []
        d["missing_skills"] = json.loads(d["missing_skills"]) if d["missing_skills"] else []
        results.append(d)
    return results

if __name__ == "__main__":
    # Test initialization
    init_db()
    print("Database initialisation check passed.")
