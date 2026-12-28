# LUMA Architecture & Algorithm Guide

This guide explains the internal algorithms powering **LUMA** so you can understand, tune, and extend every module independently.

---

## 1. Offline NLP AI Tutor (`src/nlp_tutor.py`)

### Pipeline Steps
1. **Normalization & Tokenization (`tokenize_text`)**:
   - Lowercases input and normalizes terms like `node.js -> nodejs`.
   - Uses `nltk.tokenize.word_tokenize` (backed by local `nltk_data/`) with a `RegexpTokenizer` fallback so it never crashes if corpora are absent.
2. **Stopword Filtering & Stemming (`preprocess_text`)**:
   - Removes English stopwords (`is`, `the`, `what`, `how`, etc.) plus conversational tutor filler (`explain`, `difference`, `between`) so TF-IDF focuses on domain terms (`overfit`, `deriv`, `tupl`, `function`).
   - Applies NLTK's `PorterStemmer` (`functions -> function`, `derivatives -> deriv`, `overfitting -> overfit`).
3. **TF-IDF Vectorization & Cosine Similarity (`OfflineTutorEngine`)**:
   - Indexes 21 topic documents and 5 focused concept FAQs using `TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)`.
   - Unigrams + bigrams capture phrases like `"machine learning"`, `"list tuple"`, and `"train test"`.
   - Computes `cosine_similarity(query_vec, doc_matrix)` between the stemmed query and every document.
4. **Thresholding & Honest Out-of-Scope Handling**:
   - Matches only if **raw cosine similarity >= `0.14`** (`CONFIDENCE_THRESHOLD`) AND at least one stemmed query token overlaps the top document.
   - Queries outside the curriculum (e.g., cooking or weather) return `supported=False` with zero fabricated content.
5. **Context-Aware Resource Retrieval**:
   - Runs a second TF-IDF index over all 105 learning resources, boosting resources matching the classified `topic_key` (`+0.25`) to return the top 3 relevant study materials.

### How to Extend
- Add new topics or concept FAQs directly in `data/curriculum.json`; `OfflineTutorEngine` re-indexes automatically on startup.
- Tune `CONFIDENCE_THRESHOLD` in `src/nlp_tutor.py` if you want stricter or broader matching.

---

## 2. Adaptive Quiz Engine (`src/quiz_engine.py`)

### Adaptive Difficulty Logic (`determine_adaptive_difficulty`)
Looks at up to the student's **last 5 quizzes** in the selected subject (falling back to overall recent history if the subject has 0 attempts yet, or `Easy` if the student is brand new):

| Recent Subject Average | Selected Difficulty | Rationale |
| :--- | :--- | :--- |
| `< 60%` | **Easy** | Rebuild core mental models and confidence |
| `60%` to `< 80%` | **Medium** | Consolidate application and edge-case reasoning |
| `>= 80%` | **Hard** | Challenge with synthesis and subtle pitfalls |

Students can override `"Adaptive"` at any time by selecting `Easy`, `Medium`, `Hard`, or `Mixed`.

### Weak-Topic Prioritization (`generate_quiz`)
Each candidate question receives a priority score:
$$\text{priority}(q) = 0.70 \times \text{weakness}(q.\text{topic\_key}) + 0.30 \times \text{random}(0, 1)$$
Weak topics (`< 60%` accuracy or uncompleted) bubble reliably to the top while still randomizing question order across attempts.

### Duplicate Submission Prevention (`submit_quiz`)
- Every generated quiz gets a unique `attempt_id` (`att_<hex>`).
- `submit_quiz` checks both `quiz_session["submitted"]` and whether `attempt_id` already exists in `student["quiz_history"]`, raising `DuplicateSubmissionError` if re-submitted.

---

## 3. Content Recommendation Engine (`src/recommender.py`)

1. **Topic Weakness Computation (`_compute_topic_weakness`)**:
   - Computes per-topic accuracy from `question_results` (falling back to subject average or `0.55` baseline if unattempted).
   - Maps score $s \in [0, 100]$ to weakness $(100 - s)/100$, adding `+0.15` for incomplete lessons.
2. **Personalized Query Construction**:
   - Builds a weighted query from the student's active topic, top 5 weakest topics (repeating high-weakness terms), and any manual search input.
3. **Hybrid Ranking Score**:
   $$\text{final\_score} = 0.55 \times \text{cosine\_sim}(\text{query}, \text{resource}) + 0.45 \times \text{weakness}(\text{topic\_key})$$
   Already-completed resources are multiplied by `0.45` so fresh study materials surface first.

---

## 4. Learning Analytics & Streak Logic (`src/analytics.py`)

- **Pandas & NumPy**: Converts `quiz_history` into typed NumPy arrays (`np.mean`, `np.max`, `np.min`) and Pandas DataFrames for subject breakdowns, 3-quiz rolling averages, and 7-day daily activity tables.
- **Learning Streak (`calculate_learning_streak`)**: Collects unique active dates from both `daily_activity` and `quiz_history` timestamps, then counts consecutive days backward starting from today (or yesterday if today has no activity yet).
- **Course Completion %**: `(len(completed_topics) / 21) * 100` (scoped when a subject filter is active).

---

## 5. Personalized Study Plan & Reports (`src/study_plan.py`, `src/reports.py`)

- **7-Day Study Plan**: Ranks all 21 topics by `weakness + incomplete_bonus`, assigns one focus topic per day over 7 consecutive calendar dates, divides the student's `daily_goal_minutes` across **Lesson (40%)**, **Practice (25%)**, **Revision (15%)**, and **Daily Quiz (20%)**, and saves task checkbox states directly in `students.json`.
- **Report Exports**: Formats student metadata, dynamic KPIs, quiz history, completed topics, weak areas, mentor feedback, and the 7-day schedule into downloadable `.txt` and `.csv` files.
