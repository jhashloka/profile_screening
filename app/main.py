"""
main.py
-------
FastAPI API implementation of the Profile Screening Agent.
"""

import os
import json
import sqlite3
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from pydantic import BaseModel
import pandas as pd

from app.parser import extract_resume_text
from app.extractor import extract_candidate_name, build_skill_vocabulary
from app.scorer import score_candidate
from app.explain import generate_explanation
from app.loader import init_db, load_jobs_from_csv, get_all_jobs, get_job_by_id, get_screening_results_for_job

DB_PATH = "database/screening.db"
CSV_PATH = "data/job_dataset.csv"
UPLOAD_DIR = "data/resumes/"

class ScreenRequest(BaseModel):
    candidate_id: int
    job_id: str

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Ensure the DB and directories are initialized on application start.
    """
    # Create required folders
    Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path("database/").mkdir(parents=True, exist_ok=True)

    # Initialize SQLite database if not present or if jobs list is empty
    need_init = False
    if not os.path.exists(DB_PATH):
        need_init = True
    else:
        try:
            # Check if jobs exist (will throw if table 'jobs' does not exist yet)
            jobs = get_all_jobs(DB_PATH)
            need_init = len(jobs) == 0
        except Exception:
            need_init = True

    try:
        if need_init:
            print(f"Initializing database at {DB_PATH}...")
            init_db(DB_PATH)
            if os.path.exists(CSV_PATH):
                load_jobs_from_csv(CSV_PATH, DB_PATH)
            else:
                print(f"Warning: CSV dataset not found at '{CSV_PATH}' during lifespan startup.")
    except Exception as e:
        print(f"Startup initialization error: {e}")

    yield

app = FastAPI(
    title="Profile Screening Agent API",
    description="API for parsing candidate resumes and screening them against job openings.",
    version="1.0.0",
    lifespan=lifespan
)

@app.post("/upload-resume", summary="Upload a candidate resume")
async def upload_resume(file: UploadFile = File(...)):
    """
    Accepts resume file upload, saves it locally, extracts the candidate's name
    and full text, and persists it into the SQLite candidates table.
    """
    ext = Path(file.filename).suffix.lower()
    if ext not in (".pdf", ".docx", ".txt"):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Supported: .pdf, .docx, .txt"
        )

    # Save uploaded file
    file_path = Path(UPLOAD_DIR) / file.filename
    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    # Extract text and candidate name
    try:
        resume_text = extract_resume_text(str(file_path))
        candidate_name = extract_candidate_name(resume_text, fallback=file_path.stem)
    except Exception as e:
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Error parsing resume text: {e}")

    # Save to candidates table in SQLite database
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO candidates (name, filename, resume_text) VALUES (?, ?, ?)",
            (candidate_name, file.filename, resume_text)
        )
        candidate_id = cursor.lastrowid
        conn.commit()
        conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database save error: {e}")

    return {
        "candidate_id": candidate_id,
        "candidate_name": candidate_name,
        "message": "Resume uploaded and profile parsed successfully."
    }

@app.get("/jobs", summary="Get all job postings")
async def get_jobs():
    """
    Returns a list of all job descriptions present in the database.
    """
    try:
        return get_all_jobs(DB_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving jobs: {e}")

@app.post("/screen", summary="Screen a candidate against a job description")
async def screen_candidate(
    req: ScreenRequest = Body(default=None),
    candidate_id: int = None,
    job_id: str = None
):
    """
    Screens candidate profile against job specifications.
    Runs full pipeline: load candidate -> build skill vocab -> extract skills -> score -> explain.
    Supports parsing parameters from JSON body or fallback to URL query parameters.
    """
    c_id = None
    j_id = None
    if req:
        c_id = req.candidate_id
        j_id = req.job_id
    if c_id is None:
        c_id = candidate_id
    if j_id is None:
        j_id = job_id
        
    if c_id is None or j_id is None:
        raise HTTPException(
            status_code=422,
            detail="Missing fields: candidate_id and job_id are required in JSON body or query params."
        )

    # 1. Load candidate text
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT name, resume_text FROM candidates WHERE id = ?", (c_id,))
        cand_row = cursor.fetchone()
        conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database candidate retrieval error: {e}")

    if not cand_row:
        raise HTTPException(status_code=404, detail=f"Candidate with ID {c_id} not found.")

    candidate_name = cand_row["name"]
    resume_text = cand_row["resume_text"]

    # 2. Retrieve job dictionary
    try:
        job_dict = get_job_by_id(j_id, DB_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database job retrieval error: {e}")

    if not job_dict:
        raise HTTPException(status_code=404, detail=f"Job listing ID '{j_id}' not found.")

    # 3. Build skill vocabulary
    try:
        all_jobs = get_all_jobs(DB_PATH)
        df = pd.DataFrame(all_jobs).rename(columns={"skills": "Skills"})
        skill_vocab = build_skill_vocabulary(df)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error building skill vocabulary: {e}")

    # 4. Score candidate (includes parsing skills, exp, and education subscores)
    try:
        score_result = score_candidate(resume_text, job_dict, skill_vocab)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Screening scorer error: {e}")

    # 5. Generate explanation
    try:
        explanation = generate_explanation(score_result, job_dict)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Explanation generator error: {e}")

    # 6. Save result to screening_results table
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO screening_results 
            (candidate_id, job_id, score, skills_score, experience_score, education_score, education_level, experience_years, matched_skills, missing_skills, experience_match, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                c_id,
                j_id,
                score_result["score"],
                score_result["skills_score"],
                score_result["experience_score"],
                score_result["education_score"],
                score_result["education"].get("level", "unknown"),
                float(score_result["experience_match"].split(" ")[0]) if score_result.get("experience_match") else 0.0,
                json.dumps(score_result["matched_skills"]),
                json.dumps(score_result["missing_skills"]),
                score_result["experience_match"],
                explanation
            )
        )
        conn.commit()
        conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database screening results save error: {e}")

    # 7. Return the full required JSON format
    return {
        "candidate_name": candidate_name,
        "score": score_result["score"],
        "total_score": score_result["score"],
        "skills_score": score_result["skills_score"],
        "experience_score": score_result["experience_score"],
        "education_score": score_result["education_score"],
        "candidate_education_level": score_result["education"].get("level", "unknown"),
        "candidate_experience_years": float(score_result["experience_match"].split(" ")[0]) if score_result.get("experience_match") else 0.0,
        "matched_skills": score_result["matched_skills"],
        "missing_skills": score_result["missing_skills"],
        "experience_match": score_result["experience_match"],
        "explanation": explanation
    }

@app.get("/rankings/{job_id}", summary="Get ranked candidates for a job")
async def get_rankings(job_id: str):
    """
    Get all candidate match scores for a job ranked from highest to lowest.
    """
    job = get_job_by_id(job_id, DB_PATH)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job with ID {job_id} not found.")

    try:
        rankings = get_screening_results_for_job(job_id, DB_PATH)
        return {
            "job_id": job_id,
            "job_title": job.get("title", ""),
            "total_candidates": len(rankings),
            "rankings": rankings
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving rankings: {e}")

@app.get("/screen/results/{job_id}", summary="Get screening results for ui.py compatibility")
async def get_screen_results(job_id: str):
    """
    Returns ranking results as a direct list for the new UI compatibility.
    """
    job = get_job_by_id(job_id, DB_PATH)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job with ID {job_id} not found.")

    try:
        return get_screening_results_for_job(job_id, DB_PATH)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving rankings: {e}")

@app.delete("/reset-candidates", summary="Reset all candidates and rankings")
async def reset_candidates():
    """
    Clears all candidates and resets auto-increment ID counter.
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute("DELETE FROM candidates")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='candidates'")
        conn.commit()
        conn.close()
        return {"message": "All candidates deleted. ID counter reset."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database reset error: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)

