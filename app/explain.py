"""
explain.py
----------
Rule-based explanation generator for Profile Screening Agent scores.
Generates human-readable 4-5 sentence summaries without external APIs.
"""

import os
import requests
from app.utils import parse_years_range

USE_LLM = True

def get_skill_importance(skill: str) -> str:
    """
    Returns a rule-based reason why a specific skill matters for a role.
    """
    s = skill.lower()
    if any(x in s for x in ["docker", "kubernetes", "aws", "gcp", "azure", "cloud", "devops"]):
        return "critical for deployment and cloud workflows"
    if any(x in s for x in ["react", "vue", "angular", "javascript", "typescript", "html", "css", "frontend"]):
        return "key for web UI design"
    if any(x in s for x in ["python", "machine learning", "deep learning", "pytorch", "tensorflow", "nlp", "cv", "ai"]):
        return "foundational for intelligence models"
    if any(x in s for x in ["sql", "database", "postgres", "mongo", "db"]):
        return "essential for data persistence and queries"
    if any(x in s for x in ["c#", "java", "c++", "golang", "rust", "backend", "net"]):
        return "core for implementing robust backend logic"
    if any(x in s for x in ["git", "ci/cd", "jenkins"]):
        return "important for automated release cycles"
    return "needed to execute the key duties of the role"

def _rule_based_explanation(score_result: dict, job_dict: dict) -> str:
    """
    Original rule-based logic to generate a 4-5 sentence evaluation explanation.
    """
    score = score_result.get("score", 0.0)

    # 1. Overall verdict sentence
    if score >= 80.0:
        verdict = "Strong match."
        rec = "recommend for interview"
    elif score >= 60.0:
        verdict = "Good match."
        rec = "consider with reservations"
    elif score >= 40.0:
        verdict = "Partial match."
        rec = "consider with reservations"
    else:
        verdict = "Weak match."
        rec = "not recommended at this stage"

    # 2. Skills matched sentence
    matched = score_result.get("matched_skills", [])
    if matched:
        matched_str = ", ".join(matched)
        skills_matched_sentence = f"The candidate has successfully demonstrated skills in {matched_str}."
    else:
        skills_matched_sentence = "No matching skills were identified in the resume."

    # 3. Top 3 missing skills with why they matter
    missing = score_result.get("missing_skills", [])
    if missing:
        top_missing = missing[:3]
        missing_exps = []
        for ms in top_missing:
            importance = get_skill_importance(ms)
            missing_exps.append(f"{ms} (which is {importance})")
        missing_str = ", ".join(missing_exps)
        skills_missing_sentence = f"However, they lack key skills like {missing_str}."
    else:
        skills_missing_sentence = "The candidate meets all technical skill requirements."

    # 4. Experience assessment with exact numbers
    job_years_str = job_dict.get("years_of_experience", "")
    min_years, max_years = parse_years_range(job_years_str)
    
    exp_match = score_result.get("experience_match", "")
    cand_years_str = exp_match.split(" ")[0] if exp_match else "0.0"
    
    if min_years == max_years:
        exp_sentence = f"Regarding experience, the candidate has {cand_years_str} years compared to the required {min_years}+ years."
    else:
        exp_sentence = f"Regarding experience, the candidate has {cand_years_str} years compared to the required range of {min_years}-{max_years} years."

    # 5. Recommendation sentence
    rec_sentence = f"Therefore, we suggest to {rec}."

    # Combine sentences
    sentences = [verdict, skills_matched_sentence, skills_missing_sentence, exp_sentence, rec_sentence]
    return " ".join(sentences)

def generate_explanation(score_result: dict, job_dict: dict) -> str:
    """
    Generate a 4-5 sentence evaluation explanation based on the score results.
    Uses Gemini API if USE_LLM is True, otherwise falls back to rule-based logic.

    Input:
        score_result: dict containing keys:
            - score
            - matched_skills
            - missing_skills
            - experience_match
            - experience_score
            - education_score
            - skills_score
            - education_level
        job_dict: dict containing job specifications (skills, title, etc.)

    Output:
        str - human-readable summary (4-5 sentences)
    """
    if not USE_LLM:
        return _rule_based_explanation(score_result, job_dict)

    try:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            # Fallback to check local .env file
            for path in [".env", "app/.env", "../.env"]:
                if os.path.exists(path):
                    try:
                        with open(path, "r", encoding="utf-8") as f:
                            for line in f:
                                line = line.strip()
                                if line and not line.startswith("#") and "=" in line:
                                    k, v = line.split("=", 1)
                                    if k.strip() == "GEMINI_API_KEY":
                                        api_key = v.strip().strip("'\"")
                                        break
                    except Exception:
                        pass
                if api_key:
                    break

        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable is not set")

        # Build a structured plain-text prompt for Gemini
        title = job_dict.get("title", "N/A")
        experience_level = job_dict.get("experience_level", "N/A")
        required_skills = job_dict.get("skills", "N/A")
        
        overall_score = score_result.get("score", 0.0)
        skills_score = score_result.get("skills_score", 0.0)
        experience_score = score_result.get("experience_score", 0.0)
        education_score = score_result.get("education_score", 0.0)
        
        matched_skills = score_result.get("matched_skills", [])
        missing_skills = score_result.get("missing_skills", [])
        experience_match = score_result.get("experience_match", "N/A")
        education_level = score_result.get("education_level", "N/A")

        prompt = (
            "You are a professional technical recruiter writing a hiring recommendation explanation. "
            "Analyze the candidate's screening results against the job requirements provided below.\n\n"
            "Job Requirements:\n"
            f"- Title: {title}\n"
            f"- Experience Level: {experience_level}\n"
            f"- Required Skills: {required_skills}\n\n"
            "Candidate Screening Results:\n"
            f"- Overall Match Score: {overall_score}\n"
            f"- Skills Match Score: {skills_score}\n"
            f"- Experience Match Score: {experience_score}\n"
            f"- Education Match Score: {education_score}\n"
            f"- Matched Skills: {', '.join(matched_skills) if matched_skills else 'None'}\n"
            f"- Missing Skills: {', '.join(missing_skills) if missing_skills else 'None'}\n"
            f"- Experience Match: {experience_match}\n"
            f"- Candidate Education Level: {education_level}\n\n"
            "Instructions:\n"
            "1. Write a professional hiring recommendation explaining the candidate's suitability for the role.\n"
            "2. The recommendation must be exactly 4 to 5 sentences long.\n"
            "3. It must be written as a single, continuous paragraph of natural prose.\n"
            "4. Do NOT use bullet points, numbered lists, markdown headers, or line breaks inside the paragraph.\n"
            "5. Do NOT include any score numbers, sub-score values, percentages, or raw ratings (e.g., do not say '88.2' or '85.0' or '88.2%') in the text. Evaluate the candidate's strength in skills, experience, or education qualitatively instead.\n"
            "6. Provide only the recommendation prose. Do not include any introductory remarks, conversational greetings, or markdown code-blocks."
        )

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        payload = {
            "contents": [
                { "parts": [{ "text": prompt }] }
            ],
            "generationConfig": { "maxOutputTokens": 300, "temperature": 0.7 }
        }

        response = requests.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=15
        )
        response.raise_for_status()
        resp_json = response.json()
        
        explanation = resp_json["candidates"][0]["content"]["parts"][0]["text"].strip()
        return explanation

    except Exception as e:
        print(f"[explain.py] Gemini call failed, using fallback: {e}")
        return _rule_based_explanation(score_result, job_dict)

if __name__ == "__main__":
    print("--- Running Explain Verification ---")
    
    mock_score_result = {
        "score": 88.2,
        "matched_skills": ["python", "sql", "git"],
        "missing_skills": ["deep learning", "docker", "kubernetes", "aws"],
        "experience_match": "4.0 yrs (required: 3.0-5.0)",
        "experience_score": 90.0,
        "education_score": 80.0,
        "skills_score": 85.0,
        "education_level": "Master's"
    }
    
    mock_job = {
        "title": "Data Scientist",
        "skills": "Python, SQL, Git, Deep Learning, Docker, Kubernetes, AWS",
        "years_of_experience": "3-5 years",
        "experience_level": "Mid-Senior",
        "responsibilities": "Develop predictive models and machine learning pipelines."
    }
    
    explanation = generate_explanation(mock_score_result, mock_job)
    print("\nGenerated Explanation:")
    print(explanation)

    print("\n=== Side-by-Side Comparison ===")
    
    rule_exp = _rule_based_explanation(mock_score_result, mock_job)
    print("\n[Rule-Based Explanation]")
    print(rule_exp)
    
    print("\n[Gemini-Based Explanation]")
    # If GEMINI_API_KEY is not set, this will output the fallback with the failure message
    gemini_exp = generate_explanation(mock_score_result, mock_job)
    print(gemini_exp)
