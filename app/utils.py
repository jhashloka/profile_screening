"""
utils.py
--------
Shared helper functions and lookup tables used across the project:

- Skill synonym / abbreviation normalization (ML -> Machine Learning, etc.)
- Text cleaning helpers
- Parsing messy "years of experience" strings from the job dataset
  (e.g. "3-6 years", "10+", "0-1", "2-3 years")
- Education keyword -> rank mapping (used by extractor.py / scorer.py)

Nothing in this file talks to disk, the database, or any ML model -
it is pure, easily-testable Python.
"""

import re

# ---------------------------------------------------------------------------
# 1. SKILL SYNONYM MAP
# ---------------------------------------------------------------------------
# Maps a lowercase "variant / abbreviation" -> a single canonical skill name.
# Every skill (from the job dataset AND from a resume) is passed through
# `normalize_skill()` before being compared, so "ML", "Machine learning"
# and "machine-learning" all become "machine learning".
#
# Feel free to extend this dictionary - it is the single place to add new
# synonyms as you encounter them in real resumes.
SKILL_SYNONYMS = {
    # --- AI / ML / Data ---
    "ml": "machine learning",
    "machine-learning": "machine learning",
    "dl": "deep learning",
    "ai": "artificial intelligence",
    "genai": "generative ai",
    "gen ai": "generative ai",
    "nlp": "natural language processing",
    "cv": "computer vision",
    "llm": "large language models",
    "llms": "large language models",
    "rl": "reinforcement learning",
    "eda": "exploratory data analysis",
    "sklearn": "scikit-learn",
    "scikit learn": "scikit-learn",
    "tf": "tensorflow",
    "torch": "pytorch",
    "xgb": "xgboost",
    "lgbm": "lightgbm",

    # --- Programming / Web ---
    "js": "javascript",
    "ts": "typescript",
    "py": "python",
    "oop": "object oriented programming",
    "oops": "object oriented programming",
    "html5": "html",
    "css3": "css",
    "reactjs": "react",
    "react.js": "react",
    "nodejs": "node.js",
    "node js": "node.js",
    "express.js": "express",
    "vuejs": "vue",
    "vue.js": "vue",
    "nextjs": "next.js",
    "asp.net mvc": "asp.net",
    ".net core": ".net",
    ".net framework": ".net",

    # --- Databases ---
    "db": "database",
    "dbms": "database management system",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "sql server": "microsoft sql server",
    "ms sql": "microsoft sql server",

    # --- Cloud / DevOps ---
    "aws": "amazon web services",
    "gcp": "google cloud platform",
    "azure": "microsoft azure",
    "cicd": "ci/cd",
    "ci-cd": "ci/cd",
    "k8s": "kubernetes",

    # --- General / Misc ---
    "oss": "open source software",
    "qa": "quality assurance",
    "ui": "user interface",
    "ux": "user experience",
    "ui/ux": "user interface design",
    "rest api": "rest apis",
    "restful api": "rest apis",
    "restful apis": "rest apis",
    "version control": "git",
}

# Words/suffixes that are stripped before comparison because they don't
# change the underlying skill (e.g. "Python basics" -> "python")
NOISE_SUFFIXES = [
    "basics", "basic", "fundamentals", "fundamental",
    "concepts", "knowledge of", "experience with", "experience in",
]


def clean_text(text: str) -> str:
    """
    Lowercase, collapse whitespace, and strip surrounding punctuation.
    Used before any keyword/regex search on resume text.
    """
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_skill(skill: str) -> str:
    """
    Convert a raw skill string into a canonical, comparable form.

    Steps:
        1. lowercase + trim
        2. remove noise suffixes like "basics" / "fundamentals"
        3. map through SKILL_SYNONYMS (abbreviation -> full name)

    Example:
        normalize_skill("ML")              -> "machine learning"
        normalize_skill("Python basics")   -> "python"
        normalize_skill("Scikit-learn")    -> "scikit-learn"
    """
    if not skill:
        return ""

    s = skill.strip().lower()
    s = re.sub(r"[().]", "", s) if s not in SKILL_SYNONYMS else s

    # remove trailing noise words like "basics", "fundamentals"
    for noise in NOISE_SUFFIXES:
        pattern = r"\b" + re.escape(noise) + r"\b"
        s = re.sub(pattern, "", s)

    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip("-/, ")

    # map through synonym table (after cleaning, since "ml basics" -> "ml")
    s = SKILL_SYNONYMS.get(s, s)

    return s


def split_skill_list(raw: str) -> list[str]:
    """
    Split a semicolon-separated skill string from the dataset
    (e.g. "C#; .NET Framework; ASP.NET; SQL Server") into a clean list
    of normalized, de-duplicated skills.
    """
    if not raw or not isinstance(raw, str):
        return []
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    normalized = [normalize_skill(p) for p in parts]
    # remove empties + duplicates while preserving order
    seen = set()
    result = []
    for skill in normalized:
        if skill and skill not in seen:
            seen.add(skill)
            result.append(skill)
    return result


# ---------------------------------------------------------------------------
# 2. EXPERIENCE PARSING
# ---------------------------------------------------------------------------

def parse_years_range(raw: str) -> tuple[float, float]:
    """
    Parse the messy 'YearsOfExperience' column from job_dataset.csv into a
    (min_years, max_years) tuple of floats.

    Handles formats such as:
        "0-1"          -> (0, 1)
        "0-1 Years"    -> (0, 1)
        "0–1 year"     -> (0, 1)   (en-dash)
        "3+"           -> (3, 3)   (open-ended, treat as a single floor)
        "10+ years"    -> (10, 10)
        "3–6 years"    -> (3, 6)
        "2 years"      -> (2, 2)
        ""  / garbage  -> (0, 0)
    """
    if not raw or not isinstance(raw, str):
        return (0.0, 0.0)

    text = raw.strip().lower().replace("–", "-").replace("—", "-")
    text = text.replace("years", "").replace("year", "").strip()

    # "10+" style -> single number, open-ended
    if "+" in text:
        match = re.search(r"(\d+(\.\d+)?)", text)
        if match:
            n = float(match.group(1))
            return (n, n)
        return (0.0, 0.0)

    # "3-6" style -> range
    if "-" in text:
        nums = re.findall(r"\d+(?:\.\d+)?", text)
        if len(nums) >= 2:
            return (float(nums[0]), float(nums[1]))
        if len(nums) == 1:
            return (float(nums[0]), float(nums[0]))
        return (0.0, 0.0)

    # plain number, e.g. "2"
    nums = re.findall(r"\d+(?:\.\d+)?", text)
    if nums:
        n = float(nums[0])
        return (n, n)

    return (0.0, 0.0)


# ---------------------------------------------------------------------------
# 3. EDUCATION LEVELS
# ---------------------------------------------------------------------------
# Higher rank = higher qualification. Used to compare a candidate's highest
# detected qualification against the level expected for the job.
EDUCATION_LEVELS = {
    "phd": 4,
    "doctorate": 4,
    "master": 3,
    "msc": 3,
    "m.sc": 3,
    "mtech": 3,
    "m.tech": 3,
    "mca": 3,
    "mba": 3,
    "bachelor": 2,
    "btech": 2,
    "b.tech": 2,
    "be": 2,
    "b.e": 2,
    "bsc": 2,
    "b.sc": 2,
    "bca": 2,
    "bba": 2,
    "diploma": 1,
    "associate degree": 1,
    "high school": 0,
    "intermediate": 0,
    "12th": 0,
}

# Regex patterns (checked in order of decreasing rank) used by
# extractor.extract_education()
EDUCATION_PATTERNS = [
    (4, r"\b(ph\.?d|doctorate)\b"),
    (3, r"\b(m\.?\s?tech|m\.?\s?sc|mca|mba|master(?:'?s)?(?:\s+of\s+\w+)?)\b"),
    (2, r"\b(b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bca|bba|bachelor(?:'?s)?(?:\s+of\s+\w+)?)\b"),
    (1, r"\b(diploma|associate\s+degree)\b"),
    (0, r"\b(high\s*school|12th|hsc|intermediate)\b"),
]


# ---------------------------------------------------------------------------
# 4. EXPERIENCE LEVEL -> EXPECTED EDUCATION RANK
# ---------------------------------------------------------------------------
# The job dataset has no explicit "Education" column, so we approximate the
# expected minimum education level from the job's ExperienceLevel / Title.
# Most tech roles in the dataset expect at least a Bachelor's degree (rank 2).
# Senior / Lead / Principal roles are treated the same (a Bachelor's is still
# the baseline requirement; extra qualifications only add a small bonus,
# handled in scorer.py).
DEFAULT_REQUIRED_EDUCATION_RANK = 2  # Bachelor's degree