"""
streamlit_app.py
----------------
Streamlit frontend for the Profile Screening Agent.
Styled with a custom 'Tokyo Night / Neo-Noir Cyberpunk' theme to elevate aesthetics
and avoid generic 'AI slop' defaults.
"""

import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go

API_URL = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="NEURAL SCREEN // PROFILE AGENT",
    page_icon="⚡",
    layout="wide"
)

# Custom Styling Block (Tokyo Night / Neo-Noir Cyberpunk)
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;700&family=Syne:wght@400;700;800&display=swap');
    
    /* Global Overrides */
    .stApp {
        background: radial-gradient(circle at 50% 50%, #14151f 0%, #0c0d12 100%);
        color: #c0caf5;
        font-family: 'JetBrains Mono', monospace;
    }
    
    h1, h2, h3, h4, h5, h6 {
        font-family: 'Syne', sans-serif !important;
        font-weight: 800 !important;
        letter-spacing: -0.03em;
    }
    
    /* Cyberpunk Titles */
    .glitch-title {
        font-size: 3.5rem;
        background: linear-gradient(90deg, #7aa2f7 0%, #bb9af3 50%, #f7768e 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-shadow: 0 0 30px rgba(122, 162, 247, 0.25);
        margin-bottom: 0.2rem;
        text-transform: uppercase;
    }
    
    .tech-sub {
        font-size: 0.9rem;
        color: #565f89;
        text-transform: uppercase;
        letter-spacing: 0.3em;
        margin-bottom: 2.5rem;
    }
    
    /* Glassmorphic Container Cards */
    .deck-card {
        background: rgba(26, 27, 38, 0.65);
        border: 1px solid rgba(122, 162, 247, 0.2);
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.5);
        backdrop-filter: blur(8px);
        -webkit-backdrop-filter: blur(8px);
        border-radius: 8px;
        padding: 1.8rem;
        margin-bottom: 1.5rem;
        transition: border-color 0.3s ease;
    }
    .deck-card:hover {
        border-color: rgba(187, 154, 243, 0.45);
    }
    
    /* Staggered Load Animations */
    @keyframes fadeInUp {
        from {
            opacity: 0;
            transform: translateY(20px);
        }
        to {
            opacity: 1;
            transform: translateY(0);
        }
    }
    
    .animate-load {
        animation: fadeInUp 0.8s cubic-bezier(0.16, 1, 0.3, 1) forwards;
    }
    
    .delay-1 { animation-delay: 0.1s; opacity: 0; }
    .delay-2 { animation-delay: 0.25s; opacity: 0; }
    .delay-3 { animation-delay: 0.4s; opacity: 0; }
    
    /* Glow Tags for Skills */
    .neon-tag {
        display: inline-block;
        padding: 0.3rem 0.8rem;
        margin: 0.25rem;
        border-radius: 4px;
        font-size: 0.8rem;
        font-weight: 500;
        letter-spacing: -0.01em;
    }
    
    .matched {
        background: rgba(158, 206, 106, 0.1);
        color: #73daca;
        border: 1px solid rgba(158, 206, 106, 0.35);
        box-shadow: 0 0 10px rgba(158, 206, 106, 0.05);
    }
    
    .missing {
        background: rgba(247, 118, 142, 0.1);
        color: #f7768e;
        border: 1px solid rgba(247, 118, 142, 0.35);
        box-shadow: 0 0 10px rgba(247, 118, 142, 0.05);
    }
    
    /* Sidebar styling overrides */
    section[data-testid="stSidebar"] {
        background-color: #0c0d12 !important;
        border-right: 1px solid rgba(122, 162, 247, 0.15) !important;
    }
    
    /* Streamlit widget override adjustments */
    div[data-baseweb="select"] > div {
        background-color: #1a1b26 !important;
        color: #c0caf5 !important;
        border: 1px solid rgba(122, 162, 247, 0.2) !important;
    }
    
    .stProgress > div > div > div {
        background: linear-gradient(90deg, #7aa2f7 0%, #bb9af3 100%) !important;
    }
    
    /* Score display text */
    .score-glow {
        font-family: 'Syne', sans-serif;
        font-size: 4rem;
        font-weight: 800;
        color: #2ac3de;
        text-shadow: 0 0 20px rgba(42, 195, 222, 0.4);
    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown("<h1 class='glitch-title'>NEURAL SCREEN</h1>", unsafe_allow_html=True)
st.markdown("<div class='tech-sub'>// Profile Evaluation & Matching Core</div>", unsafe_allow_html=True)

# Helper function to fetch jobs
@st.cache_data(show_spinner=False)
def get_jobs_list():
    response = requests.get(f"{API_URL}/jobs")
    if response.status_code == 200:
        return response.json()
    raise RuntimeError("Failed to fetch jobs from API")

try:
    jobs = get_jobs_list()
except Exception:
    jobs = []

if not jobs:
    st.error("🔌 SYSTEM OFFLINE: Unable to establish link to local API server running on port 8000.")
    st.info("💡 Boot sequence: Run `uvicorn app.main:app --port 8000` in your terminal to initialize backend handlers.")
    st.stop()

# Transform jobs to dict list
jobs_df = pd.DataFrame(jobs)
job_options = {f"{row['title']} // {row['job_id']}".upper(): row['job_id'] for _, row in jobs_df.iterrows()}

# --- Sidebar: Tokyo Night Config Deck ---
with st.sidebar:
    st.markdown("<h3 style='color: #7aa2f7; text-transform: uppercase;'>[SYSTEM SETUP]</h3>", unsafe_allow_html=True)
    selected_job_label = st.selectbox("TARGET PROFILE:", list(job_options.keys()))
    selected_job_id = job_options[selected_job_label]
    
    # Load selected job details
    job_details = next(j for j in jobs if j["job_id"] == selected_job_id)
    
    st.markdown("---")
    st.markdown(f"<h4 style='color: #bb9af3; margin-bottom: 0;'>{job_details['title'].upper()}</h4>", unsafe_allow_html=True)
    st.markdown(f"**INDEX ID:** `{job_details['job_id']}`")
    st.markdown(f"**REQ EXP:** {job_details['years_of_experience']} ({job_details['experience_level']})")
    
    st.markdown("---")
    if st.button("🗑️ RESET CANDIDATES DB", use_container_width=True):
        try:
            res = requests.delete(f"{API_URL}/reset-candidates")
            if res.status_code == 200:
                for key in ["candidate_id", "candidate_name", "screening_result", "batch_dataframe"]:
                    if key in st.session_state:
                        del st.session_state[key]
                st.toast("Database cleared. Ready for fresh ingestion.", icon="✅")
                st.success("Database cleared. Ready for fresh ingestion.")
                st.rerun()
            else:
                st.error(f"Reset failed: {res.text}")
        except Exception as e:
            st.error(f"Connection error: {e}")


# --- Main Layout ---
col1, col2 = st.columns([6, 5])

with col1:
    st.markdown("<h3 style='color: #bb9af3;'>[1] INGESTION TERMINAL</h3>", unsafe_allow_html=True)
    
    with st.container():
        st.markdown("<div class='deck-card'>", unsafe_allow_html=True)
        uploaded_files = st.file_uploader(
            "UPLOAD RESUME DOCUMENTS (PDF / DOCX / TXT):",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True
        )
        st.markdown("</div>", unsafe_allow_html=True)

    num_files = len(uploaded_files) if uploaded_files else 0
    if num_files > 0:
        if num_files == 1:
            # --- Single Upload flow ---
            file = uploaded_files[0]
            st.markdown(f"**Loaded target:** `{file.name}`")
            
            # Action controls
            c_btn1, c_btn2 = st.columns(2)
            with c_btn1:
                upload_clicked = st.button("⚡ EXECUTE UPLOAD", use_container_width=True)
            with c_btn2:
                screen_clicked = st.button("🔍 RUN SCREENING PIPELINE", type="primary", use_container_width=True)
            
            if upload_clicked:
                with st.spinner("Extracting parameters..."):
                    files = {"file": (file.name, file.getvalue(), file.type)}
                    res = requests.post(f"{API_URL}/upload-resume", files=files)
                    if res.status_code == 200:
                        data = res.json()
                        st.session_state.candidate_id = data["candidate_id"]
                        st.session_state.candidate_name = data["candidate_name"]
                        st.toast(f"Candidate {data['candidate_name']} indexed successfully!", icon="✅")
                        st.success(f"PARSED ID: {data['candidate_id']} // CANDIDATE: {data['candidate_name']}")
                    else:
                        st.error(f"Ingestion failure: {res.text}")

            if screen_clicked:
                if "candidate_id" not in st.session_state:
                    st.warning("No parsed candidate in cache. Please click [EXECUTE UPLOAD] first.")
                else:
                    with st.spinner("Decoding profiles..."):
                        payload = {
                            "candidate_id": st.session_state.candidate_id,
                            "job_id": selected_job_id
                        }
                        res = requests.post(f"{API_URL}/screen", json=payload)
                        if res.status_code == 200:
                            st.session_state.screening_result = res.json()
                        else:
                            st.error(f"Pipeline failure: {res.text}")
        else:
            # --- Screen Multiple flow ---
            st.markdown(f"**Multi-target active:** Ingesting `{num_files}` profiles.")
            
            if st.button("🚀 EXECUTE BATCH EVALUATION", type="primary", use_container_width=True):
                batch_results = []
                progress_bar = st.progress(0.0)
                
                for idx, file in enumerate(uploaded_files):
                    st.write(f"Analyzing `{file.name}`...")
                    files = {"file": (file.name, file.getvalue(), file.type)}
                    upload_res = requests.post(f"{API_URL}/upload-resume", files=files)
                    
                    if upload_res.status_code == 200:
                        cand_info = upload_res.json()
                        payload = {"candidate_id": cand_info["candidate_id"], "job_id": selected_job_id}
                        screen_res = requests.post(f"{API_URL}/screen", json=payload)
                        
                        if screen_res.status_code == 200:
                            res_data = screen_res.json()
                            batch_results.append({
                                "Name": res_data["candidate_name"],
                                "Match Score (%)": res_data["score"],
                                "Exp Check": res_data["experience_match"],
                                "Matched Count": len(res_data["matched_skills"]),
                                "Missing Count": len(res_data["missing_skills"])
                            })
                    progress_bar.progress((idx + 1) / num_files)
                
                if batch_results:
                    df = pd.DataFrame(batch_results)
                    df = df.sort_values(by="Match Score (%)", ascending=False).reset_index(drop=True)
                    df.index += 1
                    df.index.name = "Rank"
                    st.session_state.batch_dataframe = df
                    st.toast("Batch screening completed!", icon="🎉")

with col2:
    st.markdown("<h3 style='color: #7aa2f7;'>[2] TELEMETRY READOUTS</h3>", unsafe_allow_html=True)
    
    # 1. Single Screening Results Readout
    if "screening_result" in st.session_state and num_files == 1:
        res = st.session_state.screening_result
        
        # Outer Card with fadeInUp staggered load
        st.markdown("<div class='deck-card animate-load delay-1'>", unsafe_allow_html=True)
        st.markdown(f"<span style='color:#565f89; font-size:0.8rem;'>CANDIDATE PROFILE:</span><br/><strong style='font-size:1.5rem; color:#7aa2f7;'>{res['candidate_name'].upper()}</strong>", unsafe_allow_html=True)
        
        # Big Glow score
        st.markdown(f"<div class='score-glow'>{res['score']}%</div>", unsafe_allow_html=True)
        st.progress(res["score"] / 100.0)
        st.markdown("</div>", unsafe_allow_html=True)
        
        # Skills Columns (staggered delay-2)
        st.markdown("<div class='deck-card animate-load delay-2'>", unsafe_allow_html=True)
        s_col1, s_col2 = st.columns(2)
        with s_col1:
            st.markdown("<h5 style='color:#73daca;'>// MATCHED SKILLS</h5>", unsafe_allow_html=True)
            if res["matched_skills"]:
                html_tags = "".join([f"<span class='neon-tag matched'>{s}</span>" for s in res["matched_skills"]])
                st.markdown(html_tags, unsafe_allow_html=True)
            else:
                st.markdown("<span style='color:#565f89;'>No match intersection</span>", unsafe_allow_html=True)
        with s_col2:
            st.markdown("<h5 style='color:#f7768e;'>// MISSING SKILLS</h5>", unsafe_allow_html=True)
            if res["missing_skills"]:
                html_tags = "".join([f"<span class='neon-tag missing'>{s}</span>" for s in res["missing_skills"]])
                st.markdown(html_tags, unsafe_allow_html=True)
            else:
                st.markdown("<span style='color:#73daca;'>Full match match</span>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        
        # Explanation (staggered delay-3)
        st.markdown("<div class='deck-card animate-load delay-3'>", unsafe_allow_html=True)
        st.markdown("<h5 style='color:#bb9af3;'>// SYSTEM EVALUATION JUSTIFICATION</h5>", unsafe_allow_html=True)
        st.markdown(f"<div style='line-height:1.6; color:#a9b1d6;'>{res['explanation']}</div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

        # 🏆 Candidate Rankings Section
        try:
            rank_res = requests.get(f"{API_URL}/rankings/{selected_job_id}")
            if rank_res.status_code == 200:
                rank_data = rank_res.json()
                rankings = rank_data.get("rankings", [])
                
                if rankings:
                    st.markdown("<div class='deck-card animate-load delay-3'>", unsafe_allow_html=True)
                    st.markdown("<h4 style='color:#7aa2f7;'>🏆 CANDIDATE RANKINGS</h4>", unsafe_allow_html=True)
                    
                    st.markdown("<h6 style='color:#bb9af3;'>// SCORES TELEMETRY</h6>", unsafe_allow_html=True)
                    for r in rankings:
                        st.write(f"{r['candidate_name']} ({r['score']}%)")
                        st.progress(r["score"] / 100.0)
                        
                    # Build dataframe
                    rows = []
                    for r in rankings:
                        matched_list = r.get("matched_skills", [])
                        matched_count = len(matched_list) if isinstance(matched_list, list) else 0
                        rows.append({
                            "Rank": r.get("rank"),
                            "Candidate Name": r.get("candidate_name"),
                            "Score": r.get("score"),
                            "Matched Skills (count)": matched_count,
                            "Experience Match": r.get("experience_match")
                        })
                    
                    df_rank = pd.DataFrame(rows)
                    st.dataframe(df_rank.set_index("Rank"), use_container_width=True)
                    st.markdown("</div>", unsafe_allow_html=True)
        except Exception as e:
            st.error(f"Error loading rankings: {e}")

    # 2. Batch Leaderboard Readout
    elif "batch_dataframe" in st.session_state and num_files > 1:
        df = st.session_state.batch_dataframe
        
        st.markdown("<div class='deck-card animate-load delay-1'>", unsafe_allow_html=True)
        st.markdown("<h4 style='color:#bb9af3; margin-top:0;'>🏆 NEURAL LEADERBOARD</h4>", unsafe_allow_html=True)
        st.dataframe(df, use_container_width=True)
        
        # Visual score breakdown graph
        fig = go.Figure(go.Bar(
            x=df["Name"],
            y=df["Match Score (%)"],
            marker_color='#7aa2f7',
            text=df["Match Score (%)"].apply(lambda x: f"{x}%"),
            textposition='auto',
        ))
        fig.update_layout(
            title=dict(text="Match Score Matrix", font=dict(color='#c0caf5', family='Syne')),
            yaxis=dict(title="Compatibility %", range=[0, 105], tickcolor='#c0caf5', gridcolor='rgba(122,162,247,0.1)'),
            xaxis=dict(tickcolor='#c0caf5'),
            margin=dict(l=20, r=20, t=40, b=20),
            height=260,
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
        )
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='deck-card' style='text-align: center; color: #565f89; padding: 4rem 1.8rem;'>FEEDBACK DECK OFFLINE.<br/>Ingest resumes and execute screening to activate readouts.</div>", unsafe_allow_html=True)
