# AI Profile Screening Agent

An offline, AI-powered resume and profile screening tool for recruiters. It parses PDF, DOCX, and TXT resumes, extracts candidate information (skills, experience, education), evaluates them against job profiles, computes compatibility scores, and details matches and gaps.

---

## 1. Technologies Used

* **Frontend**: `Streamlit` (Dashboard UI, interactive tables, evaluation charts, candidate comparisons).
* **Backend**: `FastAPI` (Asynchronous REST API endpoints, automated Swagger documentation, Pydantic schemas).
* **Database**: `SQLite` (Local database storing jobs, candidate profiles, and historical screening outcomes).
* **Document Parsing**:
  * `PyMuPDF` (`fitz`) for PDF text parsing.
  * `python-docx` for Word (.docx) text parsing.
* **Natural Language Processing (NLP)**:
  * `spaCy` (`en_core_web_sm` model) for entity-based candidate name extraction.
  * `sentence-transformers` (`all-MiniLM-L6-v2` embedding model) for semantic matching of skills and text comparisons.

---

## 2. Folder Structure

```
project/
 ├── app/
 │    ├── database.py       # Helper SQLite DB connections
 │    ├── explain.py        # Rule-based score justification text generator
 │    ├── extractor.py      # Skill, education, experience, and name parser
 │    ├── loader.py         # DB tables setup, CSV loader, and query functions
 │    ├── main.py           # FastAPI backend endpoints
 │    ├── matcher.py        # Sentence-transformers semantic similarity comparison
 │    ├── parser.py         # Text extraction dispatchers (PDF, DOCX, TXT)
 │    ├── scorer.py         # Weighted multi-criteria compatibility scoring
 │    ├── ui.py             # Streamlit visual components
 │    └── utils.py          # Text cleanup helper and skill synonyms dictionary
 ├── data/
 │    ├── job_dataset.csv    # Source job postings CSV dataset
 │    └── resumes/          # Ingestion path for uploaded resumes
 ├── database/
 │    └── screening.db      # SQLite database file (created automatically on startup)
 ├── .env.example           # Configuration template file
 ├── .gitignore             # Configured files to exclude from Git
 ├── requirements.txt       # Dependencies list
 ├── streamlit_app.py       # Streamlit UI dashboard
 └── README.md              # Project guide & instructions
```

---

## 3. Installation & Setup

### Step A: Clone the Repository
Clone the project repository and navigate to its root folder:
```bash
git clone <your-repository-url>
cd profile_screening_2
```

### Step B: Set Up a Virtual Environment
It is highly recommended to use a Python virtual environment:
* **Windows (PowerShell)**:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
* **macOS / Linux**:
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

### Step C: Install Dependencies
Install the required packages using pip:
```bash
pip install -r requirements.txt
```

### Step D: Download spaCy English Language Model
Required for identifying candidate names via Named Entity Recognition (NER):
```bash
python -m spacy download en_core_web_sm
```

### Step E: Configure Environment Variables
1. Copy the template configuration file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill out your variables (e.g. `GEMINI_API_KEY`) if needed.

---

## 4. Running the Application

To run the complete system, start both the backend API and the frontend dashboard in separate terminal windows.

### 1. Launch the FastAPI Backend
```bash
# Ensure your virtual environment (.venv) is activated first
uvicorn app.main:app --reload --port 8000
```
* **Backend API**: `http://127.0.0.1:8000`
* **Swagger API Docs**: `http://127.0.0.1:8000/docs` (Interact and test endpoints directly)
* *Note: The SQLite database file (`database/screening.db`) is automatically initialized and loaded with jobs from `data/job_dataset.csv` on the first backend run.*

### 2. Launch the Streamlit Frontend Dashboard
```bash
# Open a new terminal, activate .venv, and run:
streamlit run streamlit_app.py
```
* **Recruiter UI Dashboard**: `http://localhost:8501` (This will open automatically in your browser)

---

## 5. Under the Hood: Matching & Scoring Logic

The application evaluates candidates against job descriptions using a weighted compatibility scoring formula (**100 Points Max**):

1. **Skills Match (60 Points Max)**:
   * Builds a custom skill vocabulary directly from the job postings dataset.
   * Compares extracted candidate skills against required job skills.
   * Embeds skill lists using the local `all-MiniLM-L6-v2` transformer model to perform semantic similarity matching (mapping synonyms like "Git" and "git version control" above a `0.65` cosine similarity threshold).
2. **Experience Match (25 Points Max)**:
   * Compares the candidate's parsed years of experience against job min/max requirements.
   * Full points (`25`) are awarded if candidate meets the requirement; partial points (`15`) if they are within 1 year; otherwise `0`.
3. **Education Match (15 Points Max)**:
   * Ranks candidates based on their highest academic credentials: PhD/Master's/Bachelor's receive `15` points, Diploma receives `8` points, High School or lower receives `0` points.
