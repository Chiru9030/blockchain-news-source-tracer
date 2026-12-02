"""NLP provenance analyzer computing chronological origin, lexical subjectivity, and source trust."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Set

_SENSATIONAL_TERMS: Set[str] = {
    "shocking",
    "unbelievable",
    "secret",
    "miracle",
    "revealed",
    "insane",
    "destroy",
    "bombshell",
    "exposed",
    "exclusive",
}

_TRUSTED_WIRE_DOMAINS: Set[str] = {
    "reuters",
    "associated press",
    "apnews",
    "bbc",
    "nature",
    "arxiv",
    "ieee",
    "acm",
    "bloomberg",
}


def _parse_iso_utc(raw_ts: str) -> datetime:
    cleaned = raw_ts.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.max.replace(tzinfo=timezone.utc)


def _tokenize(text: str) -> Set[str]:
    return {tok for tok in re.findall(r"[a-z0-9]+", text.lower()) if len(tok) > 2}


def _jaccard_similarity(a: str, b: str) -> float:
    sa, sb = _tokenize(a), _tokenize(b)
    if not sa or not sb:
        return 0.0
    return round(len(sa & sb) / len(sa | sb), 3)


def _estimate_subjectivity(title: str) -> float:
    """Compute objective/sensational lexical score in [0.0, 1.0]."""
    words = _tokenize(title)
    if not words:
        return 0.5
    hits = len(words & _SENSATIONAL_TERMS)
    exclamations = title.count("!")
    all_caps = sum(1 for tok in title.split() if len(tok) >= 4 and tok.isupper())
    penalty = (hits * 0.22) + (exclamations * 0.12) + (all_caps * 0.1)
    return round(min(1.0, max(0.05, 0.12 + penalty)), 2)


class SourceProvenanceAnalyzer:
    """Traces chronological publication lineage and scores primary-source confidence."""

    def analyze_sources(self, articles: List[Dict[str, Any]], query: str = "") -> Dict[str, Any] | None:
        valid = [a for a in articles if a.get("publishedAt") and a.get("title")]
        if not valid:
            return None

        sorted_articles = sorted(valid, key=lambda item: _parse_iso_utc(str(item["publishedAt"])))
        original = sorted_articles[0]
        origin_title = str(original.get("title", ""))

        timeline = []
        for idx, art in enumerate(sorted_articles):
            src_name = str(art.get("source", {}).get("name", "Unknown Publisher"))
            title = str(art.get("title", "Untitled"))
            subj = _estimate_subjectivity(title)
            sim = 1.0 if idx == 0 else _jaccard_similarity(origin_title, title)
            timeline.append(
                {
                    "hop": idx + 1,
                    "role": "Primary Origin" if idx == 0 else "Downstream Propagation",
                    "source": src_name,
                    "title": title,
                    "time": str(art.get("publishedAt")),
                    "url": str(art.get("url", "")),
                    "subjectivity": subj,
                    "lexical_similarity": sim,
                }
            )

        confidence = self._score_confidence(original, sorted_articles, query)
        return {
            "original_article": original,
            "timeline": timeline,
            "confidence_score": confidence,
            "metrics": {
                "origin_subjectivity": _estimate_subjectivity(origin_title),
                "corroborating_sources": len(sorted_articles),
                "wire_authority_verified": any(
                    wire in str(original.get("source", {}).get("name", "")).lower() for wire in _TRUSTED_WIRE_DOMAINS
                ),
            },
        }

    @staticmethod
    def _score_confidence(original: Dict[str, Any], sorted_articles: List[Dict[str, Any]], query: str) -> int:
        score = 62
        title = str(original.get("title", ""))
        src_name = str(original.get("source", {}).get("name", "")).lower()
        subj = _estimate_subjectivity(title)

        if subj < 0.35:
            score += 14
        elif subj > 0.65:
            score -= 10

        if any(wire in src_name for wire in _TRUSTED_WIRE_DOMAINS):
            score += 10

        if len(sorted_articles) >= 4:
            score += 11
        elif len(sorted_articles) >= 2:
            score += 6

        if query and _jaccard_similarity(query, title) >= 0.15:
            score += 3

        return min(99, max(25, score))
