# LUMA — Three-Minute Demonstration Script

**Total Duration:** ~3:00 minutes  
**Presenter Setup:** Run `streamlit run app.py` and keep the browser open on `Overview` with active student **Sakthi**.

---

## 0:00 – 0:35 | Introduction & Student Dashboard (`Overview`)
- "Hi, I'm presenting **LUMA**, an offline AI Smart Educational Assistant built with Python 3.13, Streamlit, NLTK, Scikit-learn, Pandas, NumPy, and Plotly."
- Point out the **dark obsidian & glowing amber UI** (`#090A0C`, `#151619`, `#FF901A`), the **animated LUMA logo**, and the **glowing 3D open-book banner** showing Sakthi's next priority lesson.
- Highlight that every KPI—**Average Quiz Score (75%)**, **Completed Lessons (6/21)**, **Learning Streak**, **Weekly Performance Chart**, and **Today's Study Plan**—is computed live from `data/students.json`.

## 0:35 – 1:15 | Offline Intelligent AI Tutor (`AI Tutor`)
- Click **AI Tutor** in the sidebar (or press key `2`).
- Click the quick prompt **"What is overfitting?"** (or **"What is the difference between list and tuple?"**).
- Show the instant offline NLP response: detected **Subject & Topic**, **TF-IDF similarity score**, **Clear Explanation**, **Practical Example**, **Practice Exercise**, **Personalized Learning Tip** referencing Sakthi's actual Machine Learning score, and **3 TF-IDF-retrieved resources**.
- Ask an out-of-scope question like `"What is the weather in Tokyo?"` to demonstrate that LUMA **honestly declines** rather than inventing answers.
- Click **"Start Practice"** to jump directly into an adaptive quiz.

## 1:15 – 1:55 | Adaptive Quizzes & Content Hub (`Quizzes` & `Resources`)
- In **Quizzes**, show how **Adaptive Difficulty** automatically inspects Sakthi's recent subject score (`<60% -> Easy`, `60–79% -> Medium`, `>=80% -> Hard`), while still allowing manual overrides.
- Step through 2 questions using the **numbered question navigation pills**, submit, and show instant **answer explanations** and **duplicate submission protection**.
- Switch to **Resources** (`5`) to show one of the **21 topics** with worked examples, practice hints, and the **TF-IDF Resource Recommender** prioritizing weak topics.

## 1:55 – 2:30 | Study Plan & Learning Analytics (`Study Plan` & `Analytics`)
- Open **Study Plan** (`4`): check off a task checkbox and note how progress updates and persists across restarts in JSON.
- Open **Analytics** (`6`): filter by subject and point out the **Score Improvement Trajectory**, **Subject Mastery**, **Daily Activity**, **Strongest Subjects**, and **Weakest Topics**.

## 2:30 – 3:00 | Teacher View, Profile Isolation & Exports (`Teacher View`, `Student Profile`, `Settings`)
- Open **Teacher View** (`7`): show the **read-only** cohort comparison across Sakthi and synthetic students (Ananya, Rohan, Meera, Vikram), class weak-area diagnostics, and **TXT/CSV report downloads**.
- Briefly open **Student Profile** (`8`) & **Settings** (`9`) to show isolated profile switching/creation and the **Reduced Motion** accessibility toggle.
- Conclude: "All 10 core subsystems are verified by automated `pytest` tests and run 100% locally with zero database or paid API dependencies."
