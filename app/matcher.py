"""
matcher.py
----------
Matcher module using sentence-transformers to calculate profile similarity and map skills.
"""

import numpy as np
from sentence_transformers import SentenceTransformer
from app.utils import normalize_skill

# Global cache for the sentence transformer model
_MODEL = None

def load_model() -> SentenceTransformer:
    """
    Load and return the SentenceTransformer model.
    Cached globally to load only once.
    """
    global _MODEL
    if _MODEL is None:
        print("Loading SentenceTransformer model 'all-MiniLM-L6-v2'...")
        _MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    return _MODEL

def compute_cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Helper to calculate cosine similarity between two numpy vectors.
    """
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return float(np.dot(vec1, vec2) / (norm1 * norm2))

def compute_skill_similarity(candidate_skills: list[str], job_skills: list[str]) -> float:
    """
    Encodes both lists as joined strings and returns cosine similarity (0 to 1).
    """
    model = load_model()
    
    cand_str = ", ".join(candidate_skills).strip()
    job_str = ", ".join(job_skills).strip()
    
    if not cand_str or not job_str:
        return 0.0
        
    embeddings = model.encode([cand_str, job_str], convert_to_numpy=True)
    return max(0.0, min(1.0, compute_cosine_similarity(embeddings[0], embeddings[1])))

def compute_text_similarity(resume_text: str, jd_text: str) -> float:
    """
    Encodes both texts as full strings and returns cosine similarity (0 to 1).
    """
    model = load_model()
    
    if not resume_text.strip() or not jd_text.strip():
        return 0.0
        
    embeddings = model.encode([resume_text, jd_text], convert_to_numpy=True)
    return max(0.0, min(1.0, compute_cosine_similarity(embeddings[0], embeddings[1])))

def find_matched_and_missing(candidate_skills: list[str], job_skills: list[str]) -> dict:
    """
    Normalize all skills using normalize_skill().
    Checks each job skill against candidate skills using:
      1. Exact matching (after normalization)
      2. Semantic similarity threshold of 0.75
      
    Returns:
        dict: {"matched": [...], "missing": [...]}
    """
    model = load_model()
    
    # Normalize inputs
    norm_cand_skills = list(set(normalize_skill(s) for s in candidate_skills if s.strip()))
    norm_job_skills = list(set(normalize_skill(s) for s in job_skills if s.strip()))
    
    if not norm_job_skills:
        return {"matched": [], "missing": []}
    if not norm_cand_skills:
        return {"matched": [], "missing": norm_job_skills}

    # Pre-calculate embeddings for candidate skills
    cand_embeddings = model.encode(norm_cand_skills, convert_to_numpy=True)
    
    matched = []
    missing = []
    
    for js in norm_job_skills:
        # 1. Exact match check
        if js in norm_cand_skills:
            matched.append(js)
            continue
            
        # 2. Substring match check (js in cs or cs in js)
        is_matched = False
        for cs in norm_cand_skills:
            if js in cs or cs in js:
                matched.append(js)
                is_matched = True
                break
        if is_matched:
            continue
            
        # 3. Semantic match check (lowered threshold: 0.65)
        js_embedding = model.encode(js, convert_to_numpy=True)
        for idx, cs in enumerate(norm_cand_skills):
            similarity = compute_cosine_similarity(js_embedding, cand_embeddings[idx])
            if similarity >= 0.65:
                matched.append(js)
                is_matched = True
                break
                
        if not is_matched:
            missing.append(js)
            
    return {
        "matched": sorted(list(set(matched))),
        "missing": sorted(list(set(missing)))
    }

if __name__ == "__main__":
    print("--- Running Matcher Verification ---")
    
    cand = ["Python", "Deep Learning", "sklearn", "git version control"]
    jd = ["Python programming", "Machine Learning", "Kubernetes", "Git"]
    
    print(f"Candidate Skills: {cand}")
    print(f"Job Description Skills: {jd}")
    
    # Test skill list similarity
    list_sim = compute_skill_similarity(cand, jd)
    print(f"\nSkills list similarity: {list_sim:.4f}")
    
    # Test skill matching
    matches = find_matched_and_missing(cand, jd)
    print(f"\nMatched: {matches['matched']}")
    print(f"Missing: {matches['missing']}")
    
    # Test text similarity
    resume = "Passionate AI Software Engineer specializing in PyTorch models and neural network designs."
    jd_text = "Looking for a Deep Learning researcher familiar with PyTorch."
    text_sim = compute_text_similarity(resume, jd_text)
    print(f"\nText/JD similarity: {text_sim:.4f}")
