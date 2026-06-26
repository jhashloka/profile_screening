"""
scorer.py
---------
Scoring engine that calculates a compatibility score (0-100) based on weighted sub-criteria:
  1. Skills Match (60%) - uses sentence-transformers similarity.
  2. Experience Match (25%) - compares extracted candidate experience years to job requirements.
  3. Education Match (15%) - compares highest qualification rank to Bachelor's requirement.
"""

from app.utils import parse_years_range, split_skill_list
from app.extractor import extract_skills, extract_experience_years, extract_education
from app.matcher import compute_skill_similarity, find_matched_and_missing

def score_candidate(resume_text: str, job_dict: dict, skill_vocab: set[str]) -> dict:
    """
    Score a candidate resume against a job description.

    Input:
        resume_text: raw text of candidate's resume
        job_dict: dictionary containing job posting columns (skills, years_of_experience, etc.)
        skill_vocab: master set of normalized skills

    Output:
        dict:
            {
                "score": float,
                "matched_skills": list,
                "missing_skills": list,
                "skills_score": float,
                "experience_score": float,
                "education_score": float,
                "experience_match": str,
                "education": dict
            }
    """
    # 1. Extract candidate information
    candidate_skills = extract_skills(resume_text, skill_vocab)
    candidate_years = extract_experience_years(resume_text)
    education_info = extract_education(resume_text)

    # 2. Extract job requirements
    job_skills_str = job_dict.get("skills", "")
    job_skills = split_skill_list(job_skills_str)

    # 3. Calculate Skills score (60%)
    skill_sim = compute_skill_similarity(candidate_skills, job_skills)
    skills_score = skill_sim * 60.0

    # Get matched/missing lists
    match_dict = find_matched_and_missing(candidate_skills, job_skills)
    matched_skills = match_dict["matched"]
    missing_skills = match_dict["missing"]

    # 4. Calculate Experience score (25%)
    job_years_str = job_dict.get("years_of_experience", "")
    min_years, max_years = parse_years_range(job_years_str)

    if candidate_years >= min_years:
        experience_score = 25.0
    elif candidate_years >= min_years - 1.0:
        experience_score = 15.0
    else:
        experience_score = 0.0

    # Format experience match string
    if min_years == max_years:
        exp_match_str = f"{candidate_years} yrs (required: {min_years}+)"
    else:
        exp_match_str = f"{candidate_years} yrs (required: {min_years}-{max_years})"

    # 5. Calculate Education score (15%)
    # rank 2 = bachelor, 3 = master, 4 = phd, 1 = diploma, 0 = high school, -1 = unknown
    edu_rank = education_info.get("rank", -1)

    if edu_rank >= 2:
        education_score = 15.0
    elif edu_rank == 1:
        education_score = 8.0
    elif edu_rank == -1 or education_info.get("level", "unknown") == "unknown":
        education_score = 10.0
    else:
        # High School (rank 0) or other lower levels
        education_score = 0.0

    # Calculate final score
    total_score = skills_score + experience_score + education_score

    return {
        "score": round(total_score, 1),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "skills_score": round(skills_score, 1),
        "experience_score": round(experience_score, 1),
        "education_score": round(education_score, 1),
        "experience_match": exp_match_str,
        "education": education_info
    }

if __name__ == "__main__":
    print("--- Running Scorer Verification ---")
    
    mock_resume = """
    John Doe
    Software Engineer with 4 years of experience.
    Skills: Python, Machine Learning, SQL, Git.
    Education: B.Tech in Computer Science (Bachelor's degree).
    """
    
    mock_job = {
        "skills": "Python; Deep Learning; SQL; Git; Docker",
        "years_of_experience": "3-5 years"
    }
    
    vocab = {"python", "machine learning", "sql", "git", "deep learning", "docker"}
    
    result = score_candidate(mock_resume, mock_job, vocab)
    print("\nScore Result dict:")
    import pprint
    pprint.pprint(result)
