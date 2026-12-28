# LUMA — AI Smart Educational Assistant

**Internship Task ID:** `AI-AG-010`  
**Tech Stack:** Python 3.13, Streamlit, NLTK, Scikit-learn, Pandas, NumPy, Plotly, JSON, Pytest

LUMA is a responsive, 100% offline educational intelligence platform built for college learners. It combines an NLTK + TF-IDF offline AI Tutor, an adaptive weak-topic MCQ engine (84 unique questions across 21 curriculum topics), TF-IDF personalized content recommendations, a persistent 7-day study planner, Plotly learning analytics, a read-only Teacher Dashboard, and TXT/CSV progress report exports—backed exclusively by locked, atomic JSON storage.

---

## Key Features

- **Dark Obsidian & Glowing Amber Theme (`#090A0C` / `#151619` / `#FF901A`)**: Bundled `assets/luma-book.png` hero artwork with subtle 5s floating animation, animated LUMA logo, genuine Streamlit bordered cards, animated progress bars, responsive mobile quick-navigation, keyboard shortcuts (`1`–`9`), and `prefers-reduced-motion` + manual reduced-motion accessibility support.
- **9 Complete Views**: Overview, AI Tutor, Quizzes, Study Plan, Resources, Analytics, Teacher View (read-only local demo), Student Profile, and Settings.
- **Multi-Subject Curriculum (21 Topics, 105 Usable Resources)**:
  - **Python**: Variables and Data Types, Control Flow, Functions, Lists and Dictionaries, File Handling, Object-Oriented Programming
  - **Data Science**: Data Analysis, Visualization, Statistics, Machine Learning, Deep Learning
  - **Mathematics**: Algebra, Calculus, Statistics, Linear Algebra, Probability
  - **Web Development**: HTML and CSS, JavaScript, React, Node.js, Databases
- **Offline NLP AI Tutor**: NLTK tokenization & stopword removal, Porter stemming, Scikit-learn TF-IDF vectorization + Cosine Similarity, ambiguity detection, personalized topic-level tips, context-aware resource retrieval, per-student saved chat history, and honest out-of-scope rejection.
- **Adaptive Quiz System**: 84 unique MCQs (`Easy`, `Medium`, `Hard`), randomized option order with remapped answer indices, latest-3-attempt adaptive scaling (`<60%` Easy, `60–79.9%` Medium, `>=80%` Hard), strict manual difficulty, incomplete-submission blocking, duplicate submission prevention, and detailed explanations.
- **Mixed-Subject Analytics & Study Plan**: Pandas/NumPy subject slicing for mixed quizzes, dynamic `Today`/`Tomorrow`/weekday labels, exact daily goal duration splits, and TXT/CSV report exports.

---

## Project Structure

```text
D:\intern\luma_education\
├── .streamlit/
│   └── config.toml
├── assets/
│   └── luma-book.png           # Bundled glowing amber open-book hero PNG
├── data/
│   ├── curriculum.json         # 21 topics, 8 concept FAQs, 105 usable resources
│   ├── demo_students.json      # Clean demo seed (Sakthi + 4 synthetic cohort profiles)
│   └── questions.json          # 84 unique MCQs across Easy / Medium / Hard
├── docs/
│   ├── ARCHITECTURE_AND_EXPLANATION.md
│   ├── DEMO_SCRIPT.md
│   └── TECHNICAL_REPORT.md
├── nltk_data/                  # Local offline NLTK punkt & stopwords corpora
├── src/
│   ├── __init__.py
│   ├── analytics.py            # Pandas/NumPy metrics, mixed-quiz slicing & Plotly charts
│   ├── config.py               # Theme, navigation, curriculum taxonomy, PROJECT_ROOT
│   ├── data_store.py           # Thread/OS-locked atomic JSON persistence & validation
│   ├── nlp_tutor.py            # Offline NLTK + TF-IDF AI Tutor
│   ├── quiz_engine.py          # Adaptive quiz generator, option shuffler & evaluator
│   ├── recommender.py          # TF-IDF + weakness-aware recommender
│   ├── reports.py              # TXT & CSV report generation
│   ├── study_plan.py           # 7-day personalized schedule & live date labels
│   └── ui/
│       ├── __init__.py
│       ├── pages.py
│       ├── pages_insights.py
│       ├── pages_learn.py
│       └── styles.py
├── tests/
│   ├── conftest.py             # Temporary isolated store fixture (protects live data)
│   ├── test_app_smoke.py       # Streamlit AppTest UI & end-to-end regression suite
│   ├── test_luma_core.py       # NLP, quiz, adaptive & recommender tests
│   └── test_luma_workflows.py  # Persistence, analytics, study plan & report tests
├── .gitignore
├── app.py
├── BUG_FIX_REPORT.md
├── PERFORMANCE_REPORT.md
├── pytest.ini
├── README.md
├── requirements.txt
├── RUN_LUMA.cmd                # Windows one-click launcher (http://127.0.0.1:8517)
└── TEST_RESULTS.md
```

---

## Windows Quick Start

### Option 1: One-Click Launcher
Double-click **`RUN_LUMA.cmd`** in `D:\intern\luma_education` (or run `.\RUN_LUMA.cmd` from PowerShell/CMD).  
It verifies Python 3.13, creates `venv` if missing, installs dependencies only on first run, checks `assets\luma-book.png`, selects `http://127.0.0.1:8517` (or the next open port if 8517 is busy), and opens LUMA in your browser.

### Option 2: Manual PowerShell Setup
```powershell
cd D:\intern\luma_education
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m compileall app.py src
.\venv\Scripts\python.exe -m pytest -v
.\venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517
```

---

## Privacy & GitHub Upload Notes

- Live `data/students.json` and lock files are excluded in `.gitignore` so personal learner records are never committed to GitHub. Fresh installs automatically seed from `data/demo_students.json`.
- Teacher View is a local read-only demonstration mode without authentication; keep personal student records out of shared deployments.

---

## Additional Documentation

- [Bug Fix & Audit Report](BUG_FIX_REPORT.md)
- [Automated Test Results](TEST_RESULTS.md)
- [Performance Report](PERFORMANCE_REPORT.md)
- [Architecture & Algorithm Explanations](docs/ARCHITECTURE_AND_EXPLANATION.md)
- [Technical Project Report](docs/TECHNICAL_REPORT.md)
- [Three-Minute Demonstration Script](docs/DEMO_SCRIPT.md)
