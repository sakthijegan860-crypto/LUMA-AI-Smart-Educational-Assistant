"""Personalized TF-IDF & Cosine Similarity content recommendation engine."""

from __future__ import annotations

from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.config import get_all_topic_keys, split_topic_key
from src.data_store import load_curriculum
from src.nlp_tutor import preprocess_to_string


def _compute_topic_weakness(student: dict[str, Any]) -> dict[str, float]:
    """Return a weakness weight in [0.0, 1.0] per canonical topic_key (higher = higher study priority)."""
    all_keys = get_all_topic_keys()
    completed = set(student.get("completed_topics", []))
    quiz_history = student.get("quiz_history", [])

    topic_scores: dict[str, list[float]] = {k: [] for k in all_keys}
    subject_scores: dict[str, list[float]] = {}

    for attempt in quiz_history:
        subj = attempt.get("subject", "")
        score_pct = float(attempt.get("score_pct", 0.0))
        q_results = attempt.get("question_results", [])

        if q_results:
            per_subj: dict[str, list[bool]] = {}
            per_topic: dict[str, list[bool]] = {}
            for qr in q_results:
                tk = qr.get("topic_key")
                q_subj = qr.get("subject") or (split_topic_key(tk)[0] if tk else subj)
                is_ok = bool(qr.get("is_correct"))
                if q_subj:
                    per_subj.setdefault(q_subj, []).append(is_ok)
                if tk:
                    per_topic.setdefault(tk, []).append(is_ok)
            for s_name, flags in per_subj.items():
                if flags:
                    subject_scores.setdefault(s_name, []).append(100.0 * sum(flags) / len(flags))
            for tk, flags in per_topic.items():
                if tk in topic_scores and flags:
                    topic_scores[tk].append(100.0 * sum(flags) / len(flags))
        elif subj and subj not in ("All", "Mixed"):
            subject_scores.setdefault(subj, []).append(score_pct)
            if attempt.get("topic") and attempt.get("topic") != "Mixed":
                tk = f"{subj}::{attempt['topic']}"
                if tk in topic_scores:
                    topic_scores[tk].append(score_pct)

    weakness: dict[str, float] = {}
    for tk in all_keys:
        subj, _ = split_topic_key(tk)
        if topic_scores[tk]:
            avg = sum(topic_scores[tk]) / len(topic_scores[tk])
            base = max(0.0, (100.0 - avg) / 100.0)
        elif subject_scores.get(subj):
            subj_avg = sum(subject_scores[subj]) / len(subject_scores[subj])
            base = max(0.15, (100.0 - subj_avg) / 100.0)
        else:
            base = 0.55 if tk not in completed else 0.20

        if tk not in completed:
            base = min(1.0, base + 0.15)
        weakness[tk] = round(base, 4)

    return weakness


class ContentRecommender:
    """Recommends tutorials, articles, exercises, revision sheets, and worked examples via TF-IDF."""

    def __init__(self, curriculum: dict[str, Any] | None = None) -> None:
        self.curriculum = curriculum or load_curriculum()
        self.resources: list[dict[str, Any]] = list(self.curriculum.get("resources", []))
        self.topics_by_key = {
            t["topic_key"]: t for t in self.curriculum.get("topics", [])
        }

        corpus = [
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
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        self.matrix = self.vectorizer.fit_transform(corpus) if corpus else None

    def _build_student_profile_query(
        self,
        student: dict[str, Any],
        weakness_map: dict[str, float],
        custom_query: str = "",
    ) -> str:
        """Construct a weighted text query reflecting weak topics, active topic, and user search."""
        parts: list[str] = []
        if custom_query.strip():
            parts.extend([custom_query.strip()] * 3)

        active_key = student.get("active_topic_key", "")
        if active_key and active_key in self.topics_by_key:
            t = self.topics_by_key[active_key]
            parts.append(f"{t['subject']} {t['topic']} {' '.join(t.get('keywords', [])[:5])}")

        ranked_weak = sorted(weakness_map.items(), key=lambda kv: kv[1], reverse=True)
        for tk, w in ranked_weak[:5]:
            if tk in self.topics_by_key:
                t = self.topics_by_key[tk]
                repeat = 2 if w >= 0.55 else 1
                snippet = f"{t['subject']} {t['topic']} {' '.join(t.get('keywords', [])[:4])}"
                parts.extend([snippet] * repeat)

        return preprocess_to_string(" ".join(parts))

    def recommend(
        self,
        student: dict[str, Any],
        top_n: int = 6,
        subject_filter: str | None = None,
        type_filter: str | None = None,
        custom_query: str = "",
        include_completed: bool = True,
    ) -> list[dict[str, Any]]:
        """Rank resources using TF-IDF cosine similarity + student weakness personalization."""
        if not self.resources or self.matrix is None:
            return []

        weakness_map = _compute_topic_weakness(student)
        completed_res = set(student.get("completed_resources", []))
        has_query = bool(custom_query.strip())
        profile_query = self._build_student_profile_query(student, weakness_map, custom_query)

        if profile_query:
            q_vec = self.vectorizer.transform([profile_query])
            sims = cosine_similarity(q_vec, self.matrix).flatten()
        else:
            sims = [0.2] * len(self.resources)

        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, res in enumerate(self.resources):
            if subject_filter and subject_filter != "All" and res.get("subject") != subject_filter:
                continue
            if type_filter and type_filter != "All" and res.get("type") != type_filter:
                continue
            if not include_completed and res.get("resource_id") in completed_res:
                continue

            tk = res.get("topic_key", "")
            weak_weight = weakness_map.get(tk, 0.3)
            sim_score = float(sims[idx])

            # Weight search similarity higher when user explicitly enters a search query
            if has_query:
                final_score = (0.80 * sim_score) + (0.20 * weak_weight)
            else:
                final_score = (0.55 * sim_score) + (0.45 * weak_weight)

            if res.get("resource_id") in completed_res:
                final_score *= 0.45

            item = dict(res)
            item["similarity_score"] = round(sim_score, 4)
            item["weakness_priority"] = round(weak_weight, 4)
            item["recommendation_score"] = round(final_score, 4)
            item["is_completed"] = res.get("resource_id") in completed_res
            item["reason"] = self._explain_reason(res, weak_weight, custom_query)
            scored.append((final_score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:top_n]]

    @staticmethod
    def _explain_reason(res: dict[str, Any], weak_weight: float, custom_query: str) -> str:
        if custom_query.strip():
            return f"Matches '{custom_query.strip()}' & {res['topic']} mastery needs"
        if weak_weight >= 0.65:
            return f"High priority: strengthen weak area in {res['topic']}"
        if weak_weight >= 0.45:
            return f"Recommended next step for {res['subject']}"
        return f"Reinforces {res['topic']} retention"
