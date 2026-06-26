"""
extractor.py
------------
Step 3 of the pipeline: pull structured information out of the raw resume
text produced by parser.py.

Three things are extracted:
    1. Skills      -> extract_skills()
    2. Education   -> extract_education()
    3. Experience  -> extract_experience_years()

Plus a small helper to guess the candidate's name:
    -> extract_candidate_name()

Design choice: instead of relying on a generic NLP model to "discover"
skills (which is unreliable for niche tech terms like "ASP.NET MVC" or
"SHAP"), we build a SKILL VOCABULARY directly from the job dataset
(every skill mentioned across every job posting) and check which of those
vocabulary terms appear in the resume text. This is fast, fully offline,
and tailored to exactly the skills that matter for this dataset.

spaCy is used ONLY as an optional enhancement for lemmatizing resume text
before matching (so "developing" matches "develop"/"development" style
skills better) and is loaded lazily - if it's not installed or the model
hasn't been downloaded, the code falls back gracefully to plain text
matching.
"""

import re

from app.utils import (
    EDUCATION_PATTERNS,
    clean_text,
    normalize_skill,
)

# ---------------------------------------------------------------------------
# Optional spaCy support (graceful fallback if not available)
# ---------------------------------------------------------------------------
_NLP = None
_SPACY_TRIED = False


def _get_nlp():
    """
    Lazily load the spaCy English model. Returns None if spaCy or the
    'en_core_web_sm' model is not available - callers must handle None.
    """
    global _NLP, _SPACY_TRIED
    if _SPACY_TRIED:
        return _NLP
    _SPACY_TRIED = True
    try:
        import spacy
        _NLP = spacy.load("en_core_web_sm")
    except Exception:
        _NLP = None
    return _NLP


# ---------------------------------------------------------------------------
# 1. SKILL EXTRACTION
# ---------------------------------------------------------------------------

def build_skill_vocabulary(jobs_df) -> set[str]:
    """
    Build the master set of normalized skill names seen across the whole
    job dataset. Used both to know which skills to look for in resumes,
    and as the candidate pool for fuzzy/semantic matching in matcher.py.

    Input:
        jobs_df: pandas DataFrame loaded from job_dataset.csv
                 (must contain a "Skills" column, semicolon-separated)

    Output:
        set[str] - all normalized skill names, e.g.
                    {"python", "machine learning", "sql server", ...}
    """
    from app.utils import split_skill_list

    vocab: set[str] = set()
    for raw_skills in jobs_df["Skills"].dropna():
        vocab.update(split_skill_list(raw_skills))
    return vocab


def extract_skills(resume_text: str, skill_vocab: set[str]) -> list[str]:
    """
    Find which skills from `skill_vocab` are present in the resume text.

    Matching strategy:
        - The resume text is lowercased.
        - For each vocabulary skill, we search for it as a whole phrase
          using word boundaries (so "java" doesn't match inside
          "javascript").
        - Multi-word skills (e.g. "machine learning") are matched as a
          contiguous phrase.

    Input:
        resume_text: raw text from parser.py
        skill_vocab: set of normalized skill names (see build_skill_vocabulary)

    Output:
        list[str] - normalized skills found in the resume, sorted
                     alphabetically
    """
    text = clean_text(resume_text)
    found = []

    for skill in skill_vocab:
        if not skill:
            continue
        # build a regex that matches the skill as a whole phrase
        # escape special regex characters but keep spaces/dots/+ etc working
        pattern = r"(?<![a-z0-9])" + re.escape(skill) + r"(?![a-z0-9])"
        if re.search(pattern, text):
            found.append(skill)

    return sorted(found)


# ---------------------------------------------------------------------------
# 2. EDUCATION EXTRACTION
# ---------------------------------------------------------------------------

def extract_education(resume_text: str) -> dict:
    """
    Detect the highest education qualification mentioned in the resume.

    Input:
        resume_text: raw text from parser.py

    Output:
        dict:
            {
                "level": "bachelor" | "master" | "phd" | "diploma" |
                         "high school" | "unknown",
                "rank": int   # 0-4, see utils.EDUCATION_LEVELS
            }
    """
    text = clean_text(resume_text)

    best_rank = -1
    best_level = "unknown"

    level_names = {4: "phd", 3: "master", 2: "bachelor", 1: "diploma", 0: "high school"}

    for rank, pattern in EDUCATION_PATTERNS:
        if re.search(pattern, text):
            if rank > best_rank:
                best_rank = rank
                best_level = level_names[rank]

    if best_rank == -1:
        return {"level": "unknown", "rank": -1}

    return {"level": best_level, "rank": best_rank}


# ---------------------------------------------------------------------------
# 3. EXPERIENCE EXTRACTION
# ---------------------------------------------------------------------------

# Matches phrases like:
#   "5 years of experience", "3+ years of experience",
#   "2.5 years experience", "over 4 years of experience"
_EXPERIENCE_PHRASE_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|year|yrs|yr)s?\s*(?:of\s*)?(?:experience|exp)?",
    re.IGNORECASE,
)

# Matches "Month YYYY - Month YYYY" / "YYYY - YYYY" / "YYYY - Present" style
# date ranges commonly found in work experience sections, optionally with month prefixes.
_DATE_RANGE_RE = re.compile(
    r"\b((?:[a-zA-Z]+|\d{1,2})(?:[\s/]+)?)?(\d{4})\s*(?:-|to|–)\s*\b((?:[a-zA-Z]+|\d{1,2})(?:[\s/]+)?)?(present|current|\d{4})\b",
    re.IGNORECASE,
)

_MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "september": 9, "sept": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12
}

def _parse_month(m_str: str) -> int:
    if not m_str:
        return None
    cleaned = re.sub(r"[^\w]", "", m_str).strip().lower()
    if not cleaned:
        return None
    if cleaned.isdigit():
        val = int(cleaned)
        if 1 <= val <= 12:
            return val
    return _MONTH_MAP.get(cleaned[:3], None)

def _calculate_duration_in_years(start_m_str, start_y_str, end_m_str, end_y_str, current_year=2026):
    start_year = int(start_y_str)
    
    if end_y_str.lower() in ("present", "current"):
        end_year = current_year
        end_month = 6  # Current month is June 2026
    else:
        end_year = int(end_y_str)
        end_month = _parse_month(end_m_str)
        
    start_month = _parse_month(start_m_str)
    
    if start_month is None and end_month is None:
        return float(max(0, end_year - start_year))
        
    if start_month is None:
        start_month = 1
    if end_month is None:
        end_month = 12 if not end_y_str.lower() in ("present", "current") else 6
        
    diff_months = (end_year - start_year) * 12 + (end_month - start_month) + 1
    return float(max(0, diff_months)) / 12.0

def extract_experience_years(resume_text: str) -> float:
    """
    Estimate the candidate's total years of professional experience.

    Strategy:
        1. Look for an explicit "X years of experience" style phrase and
           use the largest such number found (most resumes state a clear
           total near the top).
           Ignore phrases that appear inside a bullet point or sentence
           containing job description leakage words like "required", etc.
        2. If none is found, fall back to summing up YYYY-YYYY /
           YYYY-Present date ranges under include headers, and ignoring exclude headers.
        3. If neither is found, return 0.0 (treated as a fresher/student).

    Input:
        resume_text: raw text from parser.py

    Output:
        float - estimated years of experience (>= 0)
    """
    # 1. explicit "X years of experience" phrases (scoped to ignore leakage sentences)
    phrase_matches = []
    segments = re.split(r"(?:\.(?!\d)|(?<!\d)\.)|[\r\n!?]+", resume_text)
    leak_words = {"required", "must have", "minimum", "preferred", "looking for"}
    
    for seg in segments:
        seg_strip = seg.strip()
        if not seg_strip:
            continue
        seg_lower = seg_strip.lower()
        if any(word in seg_lower for word in leak_words):
            continue
        seg_collapsed = re.sub(r"\s+", " ", seg_lower)
        matches = _EXPERIENCE_PHRASE_RE.findall(seg_collapsed)
        if matches:
            phrase_matches.extend([float(m) for m in matches if m])
            
    if phrase_matches:
        res = max(phrase_matches)
        return round(res, 2) if not res.is_integer() else round(res, 1)

    # 2. date ranges in work history
    lines = resume_text.splitlines()
    include_text_parts = []
    
    exclude_headers = {
        "education", "achievements", "positions of responsibility", "coursework", 
        "certifications", "extra-curricular", "activities", "awards"
    }
    include_headers = {
        "experience", "work experience", "internship", "internships", 
        "research experience", "research"
    }
    
    is_current_section_included = False
    
    for line in lines:
        cleaned_line = re.sub(r"^[\s#*\-\d.]+", "", line)
        cleaned_line = re.sub(r"[:\s*]+$", "", cleaned_line)
        cleaned_line = cleaned_line.strip().lower()
        
        if len(cleaned_line.split()) <= 5:
            is_exc = False
            for eh in exclude_headers:
                if eh == cleaned_line or cleaned_line.endswith(" " + eh) or cleaned_line.startswith(eh + " "):
                    is_exc = True
                    break
            
            if is_exc:
                is_current_section_included = False
                continue
                
            is_inc = False
            for ih in include_headers:
                if ih == cleaned_line or cleaned_line.endswith(" " + ih) or cleaned_line.startswith(ih + " "):
                    is_inc = True
                    break
            
            if is_inc:
                is_current_section_included = True
                continue
        
        if is_current_section_included:
            include_text_parts.append(line)
            
    included_text = "\n".join(include_text_parts)
    cleaned_included = clean_text(included_text)
    
    CURRENT_YEAR = 2026
    total = 0.0
    for start_m, start_y, end_m, end_y in _DATE_RANGE_RE.findall(cleaned_included):
        dur = _calculate_duration_in_years(start_m, start_y, end_m, end_y, CURRENT_YEAR)
        total += dur
        
    return round(total, 2) if not total.is_integer() else round(total, 1)



# ---------------------------------------------------------------------------
# 4. CANDIDATE NAME (best-effort heuristic)
# ---------------------------------------------------------------------------

def extract_candidate_name(resume_text: str, fallback: str = "Unknown Candidate") -> str:
    """
    Best-effort guess at the candidate's name.

    Strategy:
        1. If spaCy is available, run NER on the first ~300 characters and
           return the first PERSON entity found.
        2. Otherwise, fall back to the first non-empty line of the resume
           that looks like a name (2-4 capitalized words, no digits/@/etc).

    Input:
        resume_text: raw text from parser.py
        fallback: value to return if no name can be detected

    Output:
        str - best-guess candidate name
    """
    head = resume_text.strip()[:300]

    nlp = _get_nlp()
    if nlp is not None:
        doc = nlp(head)
        for ent in doc.ents:
            if ent.label_ == "PERSON" and ent.start_char < 300:
                return ent.text.strip()

    # fallback heuristic: first line that looks like "Firstname Lastname"
    text_for_heuristic = resume_text.strip()[:500]
    skip_headers = {
        "experience", "education", "skills", "projects", "summary",
        "objective", "achievements", "certifications", "internships",
        "research", "publications", "contact", "profile", "work experience",
        "technical skills", "positions of responsibility"
    }
    for line in text_for_heuristic.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower() in skip_headers:
            continue
        if any(ch.isdigit() for ch in line):
            continue
        if "@" in line or "http" in line.lower():
            continue
        words = line.split()
        if 1 <= len(words) <= 4 and all(w[0].isupper() for w in words if w[0].isalpha()):
            return line

    return fallback