# LUMA — Technical Project Report

- **Project Title:** LUMA — AI Smart Educational Assistant
- **Internship Task ID:** `AI-AG-010`
- **Date:** December 26, 2026
- **Technology Stack:** Python 3.13, Streamlit, NLTK, Scikit-learn, Pandas, NumPy, Plotly, JSON, Pytest

---

## 1. Executive Summary

LUMA is a self-contained, database-free, offline AI-assisted learning platform designed for college students studying **Python**, **Data Science**, **Mathematics**, and **Web Development**. Unlike cloud-dependent wrappers, LUMA executes natural language topic classification, adaptive difficulty calibration, personalized resource ranking, 7-day study scheduling, and learning analytics entirely locally using deterministic JSON storage and classical machine learning/NLP pipelines.

---

## 2. System Architecture

LUMA follows a clean layered architecture:

1. **Configuration & Taxonomy (`src/config.py`)**: Defines the 4 subjects, 21 canonical topics (`Subject::Topic`), 5 resource types, 9 sidebar navigation items, and the dark obsidian/amber color palette (`#090A0C`, `#151619`, `#FF901A`, `#FFFFFF`, `#B8B8B8`).
2. **Atomic Persistence Layer (`src/data_store.py`)**: Reads `data/curriculum.json` and `data/questions.json`, and persists per-student progress, quiz history, tutor conversations, study plans, and accessibility preferences into `data/students.json` via temporary-file + `os.replace()` atomic writes.
3. **Offline Intelligence Engines**:
   - `src/nlp_tutor.py`: NLTK preprocessing + TF-IDF + Cosine Similarity tutoring engine.
   - `src/recommender.py`: Hybrid TF-IDF similarity + quiz-weakness resource recommender.
   - `src/quiz_engine.py`: Adaptive difficulty selector, weak-topic-prioritized quiz generator, automated grader, and duplicate submission guard.
   - `src/study_plan.py`: 7-day study plan scheduler prioritizing weak and incomplete topics.
4. **Analytics & Reporting (`src/analytics.py`, `src/reports.py`)**: Pandas/NumPy KPI aggregations, Plotly interactive visualizations, and TXT/CSV export builders.
5. **Presentation Layer (`app.py`, `src/ui/`)**: Custom dark-mode CSS, glowing 3D open-book SVG illustration, responsive mobile navigation, keyboard shortcuts (`1`–`9`), and reduced-motion accessibility support.

---

## 3. Dataset Design

- **`data/curriculum.json`**:
  - **21 curriculum topics** across 4 subjects, each containing concept explanations, worked examples, practice exercises with hints and reference solutions, keywords, and question patterns.
  - **5 focused concept FAQs** targeting high-frequency student queries (e.g., overfitting, list vs. tuple, derivatives, Python functions, machine learning).
  - **105 usable resources** (5 per topic covering *Tutorial*, *Article*, *Practice Exercise*, *Revision Material*, and *Worked Example*).
- **`data/questions.json`**:
  - **84 unique MCQs** (4 per topic across *Easy*, *Medium*, and *Hard* difficulties) with 4 options and explanatory feedback.
- **`data/students.json`**:
  - Default active learner **Sakthi** (`stu_sakthi`) plus 4 synthetic cohort profiles (**Ananya Rao**, **Rohan Verma**, **Meera Nair**, **Vikram Iyer**) for realistic Teacher View comparisons.

---

## 4. Verification Summary

Automated verification is implemented in `tests/test_luma_core.py` and `tests/test_luma_workflows.py` using `pytest`, validating NLP classification, honest out-of-scope rejection, adaptive difficulty thresholds, duplicate submission rejection, TF-IDF recommendations, atomic JSON persistence, student isolation, analytics accuracy, study plan persistence, and TXT/CSV report exports.

---

## 5. Future Enhancements

- Optional spaced-repetition flashcard deck mode synced with `quiz_history`.
- Importing custom instructor-authored MCQ JSON packs via Teacher View.
- Multi-cohort filtering and semester archiving.
