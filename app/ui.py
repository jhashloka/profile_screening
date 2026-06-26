"""
ui.py
-----
Streamlit frontend for the AI Profile Screening Agent.

Allows users to:
  1. Select a job posting from the dataset.
  2. Upload one or more candidate resumes (PDF, DOCX, TXT).
  3. Trigger automated parsing and profile screening.
  4. View a candidate leaderboard ranked by compatibility score.
  5. Analyze detailed skill gaps and explanations using rich visualization.
"""

import streamlit as st
import requests
import json
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go

API_BASE_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="AI Profile Screening Agent",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif;
    }
    
    .main-title {
        font-size: 3rem;
        font-weight: 700;
        background: linear-gradient(135deg, #FF4B4B 0%, #4B79FF 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .subtitle {
        font-size: 1.2rem;
        color: #7f8c8d;
        margin-bottom: 2rem;
    }
    .card {
        background-color: #f8f9fa;
        padding: 1.5rem;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
        margin-bottom: 1rem;
        border-left: 5px solid #4B79FF;
    }
    .dark-card {
        background-color: #262730;
        padding: 1.5rem;
        border-radius: 12px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.2);
        margin-bottom: 1.5rem;
        color: white;
    }
    .score-badge {
        font-size: 2.5rem;
        font-weight: 700;
        color: #4B79FF;
        background-color: #eef2ff;
        padding: 0.5rem 1.5rem;
        border-radius: 50px;
        display: inline-block;
        text-align: center;
        margin: 1rem 0;
    }
    .skill-tag {
        display: inline-block;
        padding: 0.25rem 0.75rem;
        margin: 0.2rem;
        border-radius: 20px;
        font-size: 0.85rem;
        font-weight: 600;
    }
    .matched-tag {
        background-color: #d1e7dd;
        color: #0f5132;
        border: 1px solid #badbcc;
    }
    .missing-tag {
        background-color: #f8d7da;
        color: #842029;
        border: 1px solid #f5c2c7;
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown("<h1 class='main-title'>🎯 AI Profile Screening Agent</h1>", unsafe_allow_html=True)
st.markdown("<p class='subtitle'>A premium college project dashboard to parse resumes and evaluate candidates against dataset job descriptions.</p>", unsafe_allow_html=True)

# Helper function to fetch jobs
@st.cache_data(show_spinner="Loading job postings from dataset...")
def fetch_jobs():
    try:
        response = requests.get(f"{API_BASE_URL}/jobs")
        if response.status_code == 200:
            return response.json()
        return []
    except Exception:
        return []

jobs_data = fetch_jobs()

if not jobs_data:
    st.error("🔌 Could not connect to the Backend API. Please ensure the FastAPI server is running (`uvicorn app.main:app --reload`) on port 8000.")
    st.info("💡 Tip: Run Python backend first, then refresh this page.")
    st.stop()

# Transform jobs to dict list
jobs_df = pd.DataFrame(jobs_data)
job_options = {f"{row['title']} ({row['job_id']})": row['job_id'] for _, row in jobs_df.iterrows()}

# --- Sidebar Configuration ---
with st.sidebar:
    st.markdown("### 📋 Job Specification")
    selected_job_label = st.selectbox("Select a Job Profile:", list(job_options.keys()))
    selected_job_id = job_options[selected_job_label]
    
    # Load selected job details
    job_details = next(j for j in jobs_data if j["job_id"] == selected_job_id)
    
    st.markdown(f"#### **{job_details['title']}**")
    st.markdown(f"**Job ID:** `{job_details['job_id']}`")
    st.markdown(f"**Experience Required:** {job_details['years_of_experience']} ({job_details['experience_level']})")
    
    st.markdown("##### **Required Skills:**")
    skills_list = [s.strip() for s in job_details['skills'].split(";")]
    skills_html = "".join([f"<span class='skill-tag matched-tag'>{s}</span>" for s in skills_list])
    st.markdown(skills_html, unsafe_allow_html=True)
    
    st.markdown("##### **Key Responsibilities:**")
    st.write(job_details['responsibilities'])

# --- Main Layout ---
col1, col2 = st.columns([1, 1])

with col1:
    st.markdown("### 📤 Upload Candidate Resume")
    uploaded_files = st.file_uploader(
        "Upload resumes (PDF, DOCX, or TXT formats supported)", 
        type=["pdf", "docx", "txt"], 
        accept_multiple_files=True
    )
    
    if uploaded_files:
        st.markdown("#### Loaded Resumes:")
        for file in uploaded_files:
            st.markdown(f"- 📄 **{file.name}** ({file.size / 1024:.1f} KB)")
            
        screen_button = st.button("🚀 Run Screening Agent", type="primary")
        
        if screen_button:
            success_count = 0
            screened_candidates = []
            
            with st.spinner("Processing files and matching against job description..."):
                for file in uploaded_files:
                    # 1. Upload file
                    files = {"file": (file.name, file.getvalue(), file.type)}
                    upload_res = requests.post(f"{API_BASE_URL}/upload-resume", files=files)
                    
                    if upload_res.status_code == 200:
                        candidate_info = upload_res.json()
                        candidate_id = candidate_info["candidate_id"]
                        
                        # 2. Screen candidate
                        screen_res = requests.post(
                            f"{API_BASE_URL}/screen", 
                            json={"candidate_id": int(candidate_id), "job_id": selected_job_id}
                        )
                        
                        if screen_res.status_code == 200:
                            screened_candidates.append(screen_res.json())
                            success_count += 1
                        else:
                            st.error(f"Failed to screen {file.name}: {screen_res.text}")
                    else:
                        st.error(f"Failed to parse resume {file.name}: {upload_res.text}")
            
            if success_count > 0:
                st.success(f"Successfully screened {success_count} candidate(s)!")
                # Force reload of leaderboard
                st.cache_data.clear()

with col2:
    st.markdown("### 🏆 Candidate Leaderboard")
    
    # Fetch ranking results from database via FastAPI
    rank_response = requests.get(f"{API_BASE_URL}/screen/results/{selected_job_id}")
    if rank_response.status_code == 200:
        results = rank_response.json()
        if results:
            # Transform to DataFrame for displaying
            leaderboard_data = []
            for r in results:
                leaderboard_data.append({
                    "Rank": 0,  # calculated below
                    "Candidate Name": r["candidate_name"],
                    "Compatibility Score (%)": r["total_score"],
                    "Experience": f"{r['candidate_experience_years']} yrs",
                    "Education": r["candidate_education_level"].upper(),
                    "Skills Match": f"{len(r['matched_skills'])} matched"
                })
            
            df_leaderboard = pd.DataFrame(leaderboard_data)
            df_leaderboard = df_leaderboard.sort_values(by="Compatibility Score (%)", ascending=False)
            df_leaderboard["Rank"] = range(1, len(df_leaderboard) + 1)
            
            # Reset index and show
            st.dataframe(
                df_leaderboard.set_index("Rank"), 
                use_container_width=True,
                column_config={
                    "Compatibility Score (%)": st.column_config.ProgressColumn(
                        "Compatibility Score (%)",
                        help="Candidate match score out of 100",
                        format="%d%%",
                        min_value=0,
                        max_value=100
                    )
                }
            )
            
            # Plotly score comparison chart
            fig = go.Figure(go.Bar(
                x=df_leaderboard["Candidate Name"],
                y=df_leaderboard["Compatibility Score (%)"],
                marker_color='#4B79FF',
                text=df_leaderboard["Compatibility Score (%)"].apply(lambda x: f"{x}%"),
                textposition='auto',
            ))
            fig.update_layout(
                title="Candidate Match Score Comparison",
                yaxis_title="Score (%)",
                yaxis=dict(range=[0, 105]),
                margin=dict(l=20, r=20, t=40, b=20),
                height=250,
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
            )
            st.plotly_chart(fig, use_container_width=True)
            
        else:
            st.info("No candidates screened for this job yet. Upload resumes to see the leaderboard.")
    else:
        st.error("Could not fetch leaderboard data.")

# --- Detailed Screening Details Section ---
st.markdown("---")
st.markdown("### 🔍 Detailed Candidate Analysis")

# Fetch latest results to display detail cards
if rank_response.status_code == 200 and rank_response.json():
    latest_results = rank_response.json()
    
    # Multi-select or radio to pick which candidate to inspect
    names = [r["candidate_name"] for r in latest_results]
    selected_candidate_name = st.selectbox("Select Candidate to Inspect:", names)
    
    candidate_result = next(r for r in latest_results if r["candidate_name"] == selected_candidate_name)
    
    c_col1, c_col2 = st.columns([1, 2])
    
    with c_col1:
        # Score gauge chart
        fig_gauge = go.Figure(go.Indicator(
            mode = "gauge+number",
            value = candidate_result["total_score"],
            domain = {'x': [0, 1], 'y': [0, 1]},
            title = {'text': "Overall Compatibility", 'font': {'size': 20}},
            gauge = {
                'axis': {'range': [None, 100], 'tickwidth': 1, 'tickcolor': "darkblue"},
                'bar': {'color': "#4B79FF"},
                'bgcolor': "white",
                'borderwidth': 2,
                'bordercolor': "gray",
                'steps': [
                    {'range': [0, 40], 'color': '#f8d7da'},
                    {'range': [40, 70], 'color': '#fff3cd'},
                    {'range': [70, 100], 'color': '#d1e7dd'}
                ],
            }
        ))
        fig_gauge.update_layout(
            margin=dict(l=30, r=30, t=50, b=30),
            height=250,
            paper_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig_gauge, use_container_width=True)
        
        # Sub-scores
        st.metric("Skills Component (60%)", f"{candidate_result['skills_score']}%")
        st.metric("Experience Component (25%)", f"{candidate_result['experience_score']}%")
        st.metric("Education Component (15%)", f"{candidate_result['education_score']}%")

    with c_col2:
        st.markdown(f"#### **Screening Report: {selected_candidate_name}**")
        st.info(f"💡 **Experience Verification:** {candidate_result['experience_match']}")
        
        # Skills details
        m_skills = candidate_result["matched_skills"]
        ms_skills = candidate_result["missing_skills"]
        
        st.markdown("##### **Matched Skills**")
        if m_skills:
            m_html = "".join([f"<span class='skill-tag matched-tag'>{s}</span>" for s in m_skills])
            st.markdown(m_html, unsafe_allow_html=True)
        else:
            st.write("No matching skills found.")
            
        st.markdown("##### **Missing Skills**")
        if ms_skills:
            ms_html = "".join([f"<span class='skill-tag missing-tag'>{s}</span>" for s in ms_skills])
            st.markdown(ms_html, unsafe_allow_html=True)
        else:
            st.write("No missing skills! Candidate matches all expected keywords.")
            
        st.markdown("##### **Evaluation Justification:**")
        st.markdown(candidate_result["explanation"])
else:
    st.info("Upload resumes to see detailed analysis profiles.")
