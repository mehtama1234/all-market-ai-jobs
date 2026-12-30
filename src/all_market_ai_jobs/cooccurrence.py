"""Deterministic Skill Co-Occurrence & Stack Pairing Engine."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from all_market_ai_jobs.extractor import (
    CLOUD_AI_PATTERNS,
    COMPLIANCE_PATTERNS,
    LEGACY_ENTERPRISE_PATTERNS,
    extract_tags,
)


def _skill_category_map() -> dict[str, str]:
    cats: dict[str, str] = {}
    for name in CLOUD_AI_PATTERNS:
        cats[name] = "cloud_ai"
    for name in LEGACY_ENTERPRISE_PATTERNS:
        cats[name] = "legacy"
    for name in COMPLIANCE_PATTERNS:
        cats[name] = "compliance"
    return cats


SKILL_CATEGORIES: dict[str, str] = _skill_category_map()


def extract_canonical_tags(posting: dict[str, Any]) -> set[str]:
    """Extract canonical skill tags from a posting's title and description."""
    title = str(posting.get("title") or "")
    desc = str(posting.get("description_text") or posting.get("description") or "")
    combined = f"{title}\n{desc}"
    tags: set[str] = set()
    tags.update(extract_tags(combined, CLOUD_AI_PATTERNS))
    tags.update(extract_tags(combined, LEGACY_ENTERPRISE_PATTERNS))
    tags.update(extract_tags(combined, COMPLIANCE_PATTERNS))
    return tags


def build_stack_cooccurrence(postings: list[dict[str, Any]], top_n: int = 12) -> dict[str, Any]:
    """Compute N x N skill co-occurrence counts, conditional probabilities P(B | A), lift, and top pairs."""
    total_postings = len(postings)
    skill_freq: Counter[str] = Counter()
    posting_tag_sets: list[set[str]] = []

    for posting in postings:
        tags = extract_canonical_tags(posting)
        if tags:
            posting_tag_sets.append(tags)
            for tag in tags:
                skill_freq[tag] += 1

    ranked = sorted(skill_freq.items(), key=lambda kv: (-kv[1], kv[0]))[: max(int(top_n), 0)]
    skills = [name for name, _ in ranked]
    skill_counts = {name: int(cnt) for name, cnt in ranked}
    skill_categories = {name: SKILL_CATEGORIES.get(name, "cloud_ai") for name in skills}
    n = len(skills)
    idx_map = {name: idx for idx, name in enumerate(skills)}

    counts_matrix: list[list[int]] = [[0] * n for _ in range(n)]
    for tags in posting_tag_sets:
        present = [idx_map[t] for t in tags if t in idx_map]
        for i in present:
            counts_matrix[i][i] += 1
        for pos_a in range(len(present)):
            i = present[pos_a]
            for pos_b in range(pos_a + 1, len(present)):
                j = present[pos_b]
                counts_matrix[i][j] += 1
                counts_matrix[j][i] += 1

    conditional_prob_matrix: list[list[float]] = [[0.0] * n for _ in range(n)]
    lift_matrix: list[list[float]] = [[0.0] * n for _ in range(n)]

    for i in range(n):
        count_i = counts_matrix[i][i]
        for j in range(n):
            count_j = counts_matrix[j][j]
            co = counts_matrix[i][j]
            if count_i > 0:
                conditional_prob_matrix[i][j] = round(100.0 * co / count_i, 1)
            if total_postings > 0 and count_i > 0 and count_j > 0 and co > 0:
                lift_matrix[i][j] = round((co * total_postings) / (count_i * count_j), 2)

    pairs: list[dict[str, Any]] = []
    for i in range(n):
        count_a = counts_matrix[i][i]
        for j in range(i + 1, n):
            co = counts_matrix[i][j]
            if co <= 0:
                continue
            count_b = counts_matrix[j][j]
            pairs.append(
                {
                    "skill_a": skills[i],
                    "skill_b": skills[j],
                    "co_mentions": co,
                    "pct_of_a": round(100.0 * co / count_a, 1) if count_a > 0 else 0.0,
                    "pct_of_b": round(100.0 * co / count_b, 1) if count_b > 0 else 0.0,
                    "lift": lift_matrix[i][j],
                }
            )

    pairs.sort(key=lambda p: (-p["co_mentions"], -p["lift"], p["skill_a"], p["skill_b"]))
    top_pairs = pairs[:15]

    return {
        "schema": "all_market_ai_jobs.cooccurrence.v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_postings": total_postings,
        "postings_with_any_skill": len(posting_tag_sets),
        "top_n": n,
        "skills": skills,
        "skill_counts": skill_counts,
        "skill_categories": skill_categories,
        "counts_matrix": counts_matrix,
        "conditional_prob_matrix": conditional_prob_matrix,
        "lift_matrix": lift_matrix,
        "top_pairs": top_pairs,
    }
