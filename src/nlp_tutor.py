"""Offline NLP-based AI Tutor engine with conversational intents and TF-IDF retrieval."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import nltk
import numpy as np
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer
from nltk.tokenize import RegexpTokenizer, word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import NLTK_DATA_DIR, SUBJECT_TOPICS
from src.data_store import get_student, load_curriculum, save_student

# Register local offline NLTK corpus directory first
if str(NLTK_DATA_DIR) not in nltk.data.path:
    nltk.data.path.insert(0, str(NLTK_DATA_DIR))

_FALLBACK_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "explain", "for", "from", "how", "i", "in", "is", "it", "me", "of", "on",
    "or", "tell", "that", "the", "this", "to", "what", "when", "where", "which",
    "who", "why", "with", "you", "your",
}

_TUTOR_QUERY_STOPWORDS = {
    "explain", "what", "define", "describe", "tell", "meaning",
    "difference", "between", "work", "works", "use", "used", "using",
    "example", "please", "help", "understand", "give", "show",
}

_GREETING_PHRASES = [
    "good morning",
    "good afternoon",
    "good evening",
    "how are you",
    "hello luma",
    "hi luma",
    "hey luma",
    "vanakkam",
    "hello",
    "hai",
    "hey",
    "hi",
]

_CONVERSATIONAL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "identity",
        re.compile(
            r"^\s*(?:who\s+are\s+you|what\s+are\s+you|tell\s+me\s+about\s+yourself|introduce\s+yourself)\s*[?!.]*\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "thanks",
        re.compile(
            r"^\s*(?:thank\s+you(?:\s+so\s+much)?|thanks(?:\s+a\s+lot)?|ty|thx)(?:\s+luma)?\s*[!.]*\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "bye",
        re.compile(
            r"^\s*(?:bye(?:\s+bye)?|goodbye|see\s+you(?:\s+soon|\s+later)?|take\s+care)(?:\s+luma)?\s*[!.]*\s*$",
            re.IGNORECASE,
        ),
    ),
    (
        "help",
        re.compile(
            r"^\s*(?:help|help\s+me|what\s+can\s+you\s+do|how\s+do\s+you\s+work|commands|menu)\s*[?!.]*\s*$",
            re.IGNORECASE,
        ),
    ),
]

_LEADING_GREETING_RE = re.compile(
    r"^\s*(?:"
    + "|".join(re.escape(p) for p in _GREETING_PHRASES)
    + r")(?:\s+luma)?(?:\s*[,!.:;\-]+\s*|\s+|$)",
    re.IGNORECASE,
)

_GREETING_ONLY_RE = re.compile(
    r"^\s*(?:"
    + "|".join(re.escape(p) for p in _GREETING_PHRASES)
    + r")(?:\s+(?:luma|there))?(?:\s+(?:how\s+are\s+you))?\s*[!?.]*\s*$",
    re.IGNORECASE,
)

_STEMMER = PorterStemmer()
_REGEX_TOKENIZER = RegexpTokenizer(r"[a-zA-Z0-9_+#]+")


def _get_stopwords() -> set[str]:
    """Load NLTK English stopwords with an offline fallback set."""
    try:
        words = set(stopwords.words("english"))
    except LookupError:
        words = set(_FALLBACK_STOPWORDS)
    return words | _TUTOR_QUERY_STOPWORDS


def tokenize_text(text: str) -> list[str]:
    """Tokenize text using NLTK word_tokenize with a safe regex fallback."""
    normalized = text.lower().replace("node.js", "nodejs").replace("c++", "cpp")
    try:
        raw_tokens = word_tokenize(normalized)
    except LookupError:
        raw_tokens = _REGEX_TOKENIZER.tokenize(normalized)

    cleaned: list[str] = []
    for tok in raw_tokens:
        stripped = re.sub(r"[^a-z0-9_+#]", "", tok)
        if len(stripped) >= 2 or stripped in {"c", "r", "x", "y"}:
            cleaned.append(stripped)
    return cleaned


def preprocess_text(text: str) -> list[str]:
    """Lowercase, tokenize, filter stopwords, and stem tokens via PorterStemmer."""
    stop_set = _get_stopwords()
    tokens = tokenize_text(text)
    stems: list[str] = []
    for tok in tokens:
        if tok not in stop_set:
            stems.append(_STEMMER.stem(tok))
    return stems


def preprocess_to_string(text: str) -> str:
    """Return space-joined stemmed tokens suitable for TF-IDF vectorization."""
    return " ".join(preprocess_text(text))


def detect_conversational_intent(query: str) -> dict[str, Any]:
    """Detect greetings and small-talk before TF-IDF without false-matching words like 'which'."""
    cleaned = re.sub(r"\s+", " ", query.strip())
    if not cleaned:
        return {"intent": None, "remainder": "", "had_greeting": False}

    for intent_name, pattern in _CONVERSATIONAL_PATTERNS:
        if pattern.match(cleaned):
            return {"intent": intent_name, "remainder": "", "had_greeting": False}

    if _GREETING_ONLY_RE.match(cleaned):
        return {"intent": "greeting", "remainder": "", "had_greeting": True}

    # Check for combined greeting + educational question (e.g., "Hi, explain Python functions")
    match = _LEADING_GREETING_RE.match(cleaned)
    if match:
        remainder = cleaned[match.end():].strip(" ,.!?;:-")
        if remainder:
            # Handle cases like "Hi, how are you?" or "Hello, who are you?"
            if _GREETING_ONLY_RE.match(remainder):
                return {"intent": "greeting", "remainder": "", "had_greeting": True}
            for intent_name, pattern in _CONVERSATIONAL_PATTERNS:
                if pattern.match(remainder):
                    return {"intent": intent_name, "remainder": "", "had_greeting": True}
            return {"intent": "combined", "remainder": remainder, "had_greeting": True}
        return {"intent": "greeting", "remainder": "", "had_greeting": True}

    return {"intent": None, "remainder": cleaned, "had_greeting": False}


class OfflineTutorEngine:
    """Offline NLP tutoring engine powered by NLTK preprocessing and TF-IDF cosine similarity."""

    CONFIDENCE_THRESHOLD = 0.14

    def __init__(self, curriculum: dict[str, Any] | None = None) -> None:
        self.curriculum = curriculum or load_curriculum()
        self.topics = self.curriculum.get("topics", [])
        self.concepts = self.curriculum.get("concepts", [])
        self.resources = self.curriculum.get("resources", [])

        self.documents: list[dict[str, Any]] = []
        corpus_texts: list[str] = []

        # Index specific concept FAQs first with focused trigger weighting
        for concept in self.concepts:
            raw_text = " ".join(
                [
                    concept.get("title", ""),
                    concept.get("title", ""),
                    " ".join(concept.get("triggers", [])),
                    " ".join(concept.get("triggers", [])),
                    concept.get("subject", ""),
                    concept.get("topic", ""),
                    concept.get("explanation", ""),
                ]
            )
            self.documents.append(
                {
                    "kind": "concept",
                    "subject": concept["subject"],
                    "topic": concept["topic"],
                    "topic_key": concept["topic_key"],
                    "title": concept["title"],
                    "explanation": concept["explanation"],
                    "example": concept["example"],
                    "exercise": concept["exercise"],
                    "raw_text": raw_text,
                }
            )
            corpus_texts.append(preprocess_to_string(raw_text))

        # Index all 21 curriculum topics
        for topic in self.topics:
            ex = topic.get("worked_example", {})
            pe = topic.get("practice_exercise", {})
            raw_text = " ".join(
                [
                    topic.get("subject", ""),
                    topic.get("topic", ""),
                    topic.get("topic", ""),
                    " ".join(topic.get("keywords", [])),
                    " ".join(topic.get("keywords", [])),
                    " ".join(topic.get("question_patterns", [])),
                    topic.get("summary", ""),
                    topic.get("explanation", ""),
                ]
            )
            self.documents.append(
                {
                    "kind": "topic",
                    "subject": topic["subject"],
                    "topic": topic["topic"],
                    "topic_key": topic["topic_key"],
                    "title": f"{topic['subject']}: {topic['topic']}",
                    "explanation": topic["explanation"],
                    "example": f"**{ex.get('title', 'Worked Example')}**\n\n```\n{ex.get('code_or_steps', '')}\n```\n{ex.get('walkthrough', '')}",
                    "exercise": f"**{pe.get('title', 'Practice Exercise')}**: {pe.get('prompt', '')}\n\n*Hint:* {pe.get('hint', '')}",
                    "raw_text": raw_text,
                }
            )
            corpus_texts.append(preprocess_to_string(raw_text))

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
        )
        self.doc_matrix = self.vectorizer.fit_transform(corpus_texts)
        self.doc_token_sets = [set(txt.split()) for txt in corpus_texts]

        # Separate TF-IDF index over learning resources for context-aware retrieval
        resource_texts = [
            preprocess_to_string(
                " ".join(
                    [
                        res.get("subject", ""),
                        res.get("topic", ""),
                        res.get("type", ""),
                        res.get("title", ""),
                        res.get("summary", ""),
                        res.get("content", ""),
                    ]
                )
            )
            for res in self.resources
        ]
        self.res_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self.res_matrix = self.res_vectorizer.fit_transform(resource_texts) if resource_texts else None

    def classify_query(self, query: str) -> dict[str, Any]:
        """Classify a student question to (subject, topic) using TF-IDF + Cosine Similarity."""
        processed = preprocess_to_string(query)
        query_stems = set(processed.split())
        if not query_stems or not self.documents:
            return {
                "matched": False,
                "confidence": 0.0,
                "raw_similarity": 0.0,
                "document": None,
                "top_candidates": [],
                "ambiguous": False,
            }

        query_vec = self.vectorizer.transform([processed])
        similarities = cosine_similarity(query_vec, self.doc_matrix).flatten()

        lowered = query.lower()
        adjusted = similarities.copy()
        for idx, doc in enumerate(self.documents):
            if doc["subject"].lower() in lowered and similarities[idx] > 0.05:
                adjusted[idx] += 0.05
            if doc["topic"].lower() in lowered and similarities[idx] > 0.05:
                adjusted[idx] += 0.08

        ranked_indices = np.argsort(adjusted)[::-1]
        best_idx = int(ranked_indices[0])
        best_raw_sim = float(similarities[best_idx])
        best_adj_sim = float(adjusted[best_idx])
        overlap = query_stems & self.doc_token_sets[best_idx]

        top_candidates: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for idx in ranked_indices[:8]:
            doc = self.documents[int(idx)]
            if doc["topic_key"] not in seen_keys and float(similarities[int(idx)]) > 0.04:
                seen_keys.add(doc["topic_key"])
                top_candidates.append(
                    {
                        "subject": doc["subject"],
                        "topic": doc["topic"],
                        "topic_key": doc["topic_key"],
                        "similarity": round(float(similarities[int(idx)]), 4),
                        "adjusted": round(float(adjusted[int(idx)]), 4),
                    }
                )
            if len(top_candidates) >= 3:
                break

        matched = bool(overlap) and best_raw_sim >= self.CONFIDENCE_THRESHOLD
        ambiguous = False
        if matched and len(top_candidates) >= 2:
            c0, c1 = top_candidates[0], top_candidates[1]
            if c1["similarity"] >= self.CONFIDENCE_THRESHOLD and abs(c0["adjusted"] - c1["adjusted"]) <= 0.04:
                if c0["subject"].lower() not in lowered:
                    ambiguous = True

        return {
            "matched": matched,
            "confidence": round(min(1.0, best_adj_sim), 4),
            "raw_similarity": round(best_raw_sim, 4),
            "document": self.documents[best_idx] if matched else None,
            "top_candidates": top_candidates,
            "ambiguous": ambiguous,
        }

    def retrieve_resources(
        self,
        query: str,
        topic_key: str | None = None,
        top_k: int = 3,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant learning resources via TF-IDF cosine similarity."""
        if not self.resources or self.res_matrix is None:
            return []

        processed = preprocess_to_string(query)
        q_vec = self.res_vectorizer.transform([processed])
        sims = cosine_similarity(q_vec, self.res_matrix).flatten()

        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, res in enumerate(self.resources):
            score = float(sims[idx])
            if topic_key and res.get("topic_key") == topic_key:
                score += 0.25
            scored.append((score, res))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        results: list[dict[str, Any]] = []
        for score, res in scored[:top_k]:
            copy = dict(res)
            copy["relevance_score"] = round(min(1.0, score), 4)
            results.append(copy)
        return results

    def _build_personalized_tip(
        self,
        student: dict[str, Any] | None,
        subject: str,
        topic: str,
        topic_key: str,
    ) -> str:
        """Generate a personalized learning tip from per-question topic accuracy and subject history."""
        if not student:
            return (
                f"After reviewing **{topic}**, reinforce your understanding by completing one "
                f"worked example and taking a quick 4-question {subject} check."
            )

        name = student.get("name", "Learner")
        quizzes = student.get("quiz_history", [])
        subj_quizzes = [
            q for q in quizzes
            if q.get("subject") == subject
            or any(
                (r.get("subject") or "").lower() == subject.lower()
                for r in q.get("question_results", [])
            )
        ]
        topic_answers = [
            bool(r.get("is_correct"))
            for q in quizzes
            for r in q.get("question_results", [])
            if r.get("topic_key") == topic_key
        ]
        completed_topics = set(student.get("completed_topics", []))

        if topic_answers:
            avg_topic = 100.0 * sum(topic_answers) / len(topic_answers)
            if avg_topic < 60:
                return (
                    f"{name}, your recent accuracy on **{topic}** is **{avg_topic:.0f}%** "
                    f"({sum(topic_answers)}/{len(topic_answers)} questions). "
                    f"Work through the Practice Exercise below, trace the example line by line, "
                    f"and re-attempt an Easy adaptive quiz to build momentum above 60%."
                )
            if avg_topic < 80:
                return (
                    f"{name}, you are averaging **{avg_topic:.0f}%** in **{topic}** "
                    f"({sum(topic_answers)}/{len(topic_answers)} questions). "
                    f"You have the basics down—tackle a Medium/Hard worked example next to push past 80%."
                )
            return (
                f"Great work, {name}! You're scoring **{avg_topic:.0f}%** on **{topic}**. "
                f"Challenge yourself with Hard quiz questions or summarize key edge cases in your notes."
            )

        if subj_quizzes:
            return (
                f"{name}, you have started **{subject}** quizzes, and you haven't tested "
                f"**{topic}** yet. Click **Start Practice** to benchmark this topic now."
            )

        if topic_key in completed_topics:
            return (
                f"{name}, you already marked **{topic}** complete. Take a quick revision quiz to verify retention!"
            )

        return (
            f"{name}, **{topic}** is a fresh topic for you in **{subject}**. "
            f"Read the example carefully, solve the exercise, then click **Start Practice** for a diagnostic quiz."
        )

    def _build_conversational_response(
        self,
        intent: str,
        raw_query: str,
        student: dict[str, Any] | None,
    ) -> dict[str, Any]:
        """Return a friendly, helpful conversational response for greetings & small talk."""
        name = student.get("name", "Learner") if student else "Learner"
        subjects = list(SUBJECT_TOPICS.keys())
        action_suggestions = [
            {"label": "Learn Python", "type": "prompt", "value": "What are Python functions?"},
            {"label": "Explain Machine Learning", "type": "prompt", "value": "Explain machine learning."},
            {"label": "Practice Mathematics", "type": "prompt", "value": "Explain derivatives."},
            {"label": "Start a Quiz", "type": "quiz", "subject": "All", "topic": "Weakest Priority"},
        ]

        messages = {
            "greeting": (
                f"Hello {name}! I'm **LUMA**, your personal AI learning assistant. "
                f"What would you like to learn today?"
            ),
            "identity": (
                "I'm **LUMA**, your AI educational assistant. I can help you understand concepts, "
                "practice quizzes, and track your learning progress across our core subjects."
            ),
            "thanks": f"You're welcome, {name}! Happy learning—let me know whenever you want to explore another topic or quiz.",
            "help": (
                "I can explain topics with worked examples, recommend study resources, generate adaptive quizzes, "
                "and guide your personalized 7-day study plan."
            ),
            "bye": f"See you soon, {name}. Keep learning!",
        }

        return {
            "supported": True,
            "is_conversational": True,
            "is_academic": False,
            "intent": intent,
            "query": raw_query,
            "subject": None,
            "topic": None,
            "topic_key": None,
            "confidence": 1.0,
            "title": "",
            "greeting_prefix": "",
            "explanation": messages.get(intent, messages["greeting"]),
            "example": "",
            "exercise": "",
            "learning_tip": "",
            "resources": [],
            "can_start_practice": False,
            "subjects_list": subjects,
            "action_suggestions": action_suggestions,
            "suggestions": [],
            "clarification": "",
        }

    def answer_question(
        self,
        query: str,
        student: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Detect conversational intent first, then classify academic queries via TF-IDF."""
        clean_query = query.strip()
        if not clean_query:
            return {
                "supported": False,
                "is_conversational": False,
                "is_academic": False,
                "intent": "empty",
                "query": query,
                "subject": None,
                "topic": None,
                "topic_key": None,
                "confidence": 0.0,
                "title": "",
                "greeting_prefix": "",
                "explanation": "Please type a question about Python, Data Science, Mathematics, or Web Development.",
                "example": "",
                "exercise": "",
                "learning_tip": "",
                "resources": [],
                "can_start_practice": False,
                "suggested_questions": [
                    "What are Python functions?",
                    "Explain machine learning.",
                    "Explain derivatives.",
                    "What is a database?",
                ],
                "suggestions": [],
                "clarification": "",
            }

        conv = detect_conversational_intent(clean_query)
        if conv["intent"] in {"greeting", "identity", "thanks", "help", "bye"}:
            return self._build_conversational_response(conv["intent"], clean_query, student)

        effective_query = conv["remainder"] if conv["intent"] == "combined" else clean_query
        name = student.get("name", "Learner") if student else "Learner"
        greeting_prefix = f"Hello {name}! " if conv["intent"] == "combined" else ""

        classification = self.classify_query(effective_query)
        if not classification["matched"] or classification["document"] is None:
            candidates = classification.get("top_candidates", [])
            suggested_questions = [
                "What are Python functions?",
                "Explain machine learning.",
                "Explain derivatives.",
                "What is a database?",
            ]
            if candidates:
                suggested_questions = [
                    f"Explain {c['topic']} in {c['subject']}" for c in candidates[:3]
                ] + ["What are Python functions?"]
                # Keep unique order, max 4
                seen_q: set[str] = set()
                deduped: list[str] = []
                for sq in suggested_questions:
                    if sq not in seen_q:
                        seen_q.add(sq)
                        deduped.append(sq)
                suggested_questions = deduped[:4]

            return {
                "supported": False,
                "is_conversational": False,
                "is_academic": False,
                "intent": "unsupported",
                "query": clean_query,
                "subject": None,
                "topic": None,
                "topic_key": None,
                "confidence": classification["confidence"],
                "title": "",
                "greeting_prefix": greeting_prefix,
                "explanation": (
                    f"{greeting_prefix}I currently specialize in **Python**, **Data Science**, **Mathematics**, and **Web Development**. "
                    "Could you ask a question related to one of these subjects?"
                ),
                "example": "",
                "exercise": "",
                "learning_tip": "",
                "resources": [],
                "can_start_practice": False,
                "suggested_questions": suggested_questions,
                "suggestions": candidates,
                "clarification": "",
            }

        doc = classification["document"]
        resources = self.retrieve_resources(effective_query, topic_key=doc["topic_key"], top_k=3)
        tip = self._build_personalized_tip(
            student=student,
            subject=doc["subject"],
            topic=doc["topic"],
            topic_key=doc["topic_key"],
        )

        clarification = ""
        if classification.get("ambiguous") and len(classification["top_candidates"]) >= 2:
            alt = classification["top_candidates"][1]
            clarification = (
                f"Your question also closely matches **{alt['subject']} :: {alt['topic']}**. "
                f"If you meant that perspective instead, try asking: *\"Explain {alt['topic']} in {alt['subject']}\"*."
            )

        return {
            "supported": True,
            "is_conversational": False,
            "is_academic": True,
            "intent": "educational",
            "query": clean_query,
            "subject": doc["subject"],
            "topic": doc["topic"],
            "topic_key": doc["topic_key"],
            "confidence": classification["confidence"],
            "title": doc["title"],
            "greeting_prefix": greeting_prefix,
            "explanation": f"{greeting_prefix}{doc['explanation']}" if greeting_prefix else doc["explanation"],
            "example": doc["example"],
            "exercise": doc["exercise"],
            "learning_tip": tip,
            "resources": resources,
            "can_start_practice": True,
            "suggested_questions": [],
            "suggestions": classification.get("top_candidates", []),
            "clarification": clarification,
        }


def ask_and_save(
    student_id: str,
    query: str,
    engine: OfflineTutorEngine | None = None,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Answer a question and save it; greetings do not log academic activity minutes."""
    student = get_student(student_id, students_path)
    tutor = engine or OfflineTutorEngine()
    response = tutor.answer_question(query, student=student)

    turn = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "query": query.strip(),
        "response": response,
    }
    history = list(student.get("tutor_history", []))
    history.append(turn)
    student["tutor_history"] = history

    is_academic = bool(response.get("is_academic"))
    if is_academic and response.get("topic_key"):
        student["active_topic_key"] = response["topic_key"]

    save_student(
        student,
        students_path=students_path,
        add_minutes=5 if is_academic else 0,
        add_actions=1 if is_academic else 0,
    )
    return response


def clear_student_tutor_history(
    student_id: str,
    students_path: Path | None = None,
) -> dict[str, Any]:
    """Clear conversation history for a single student without affecting others."""
    student = get_student(student_id, students_path)
    student["tutor_history"] = []
    return save_student(student, students_path=students_path)
