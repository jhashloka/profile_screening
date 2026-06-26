-- SQLite database schema for Profile Screening Agent

CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    experience_level TEXT,
    years_of_experience TEXT,
    skills TEXT,
    responsibilities TEXT,
    keywords TEXT
);

CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    filename TEXT,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resume_text TEXT
);

CREATE TABLE IF NOT EXISTS screening_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER,
    job_id TEXT,
    score REAL,
    skills_score REAL,
    experience_score REAL,
    education_score REAL,
    education_level TEXT,
    experience_years REAL,
    matched_skills TEXT, -- JSON array of strings
    missing_skills TEXT, -- JSON array of strings
    experience_match TEXT,
    explanation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (candidate_id) REFERENCES candidates (id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES jobs (job_id) ON DELETE CASCADE
);

