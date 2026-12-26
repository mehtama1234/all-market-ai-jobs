"""Deterministic, zero-dependency Resume/Skill-to-Live-Market Gap & Salary Matcher."""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from typing import Any

from all_market_ai_jobs.extractor import (
    CLOUD_AI_PATTERNS,
    COMPLIANCE_PATTERNS,
    LEGACY_ENTERPRISE_PATTERNS,
    extract_tags,
)

CATEGORY_WEIGHTS: dict[str, float] = {
    "cloud_ai": 1.0,
    "legacy": 1.15,
    "compliance": 1.25,
}


def build_skill_weight_map() -> dict[str, float]:
    """Return deterministic per-skill weights across all three extractor catalogs."""
    weights: dict[str, float] = {}
    for name in CLOUD_AI_PATTERNS:
        weights[name] = CATEGORY_WEIGHTS["cloud_ai"]
    for name in LEGACY_ENTERPRISE_PATTERNS:
        weights[name] = CATEGORY_WEIGHTS["legacy"]
    for name in COMPLIANCE_PATTERNS:
        weights[name] = CATEGORY_WEIGHTS["compliance"]
    return weights


SKILL_WEIGHTS: dict[str, float] = build_skill_weight_map()


def extract_all_skill_tags(text: str) -> list[str]:
    """Extract sorted canonical skill tags from freeform text or comma-separated skills."""
    if not text:
        return []
    found: set[str] = set()
    found.update(extract_tags(text, CLOUD_AI_PATTERNS))
    found.update(extract_tags(text, LEGACY_ENTERPRISE_PATTERNS))
    found.update(extract_tags(text, COMPLIANCE_PATTERNS))
    return sorted(found)


def _posting_skills(posting: dict[str, Any]) -> set[str]:
    """Resolve canonical skill tags for a posting from pre-extracted lists or raw text."""
    if "skill_tags" in posting and isinstance(posting["skill_tags"], list):
        return {str(s) for s in posting["skill_tags"] if s}

    pre: set[str] = set()
    has_pre_keys = False
    for key in ("cloud_ai_tags", "legacy_tags", "compliance_tags"):
        if key in posting and isinstance(posting[key], list):
            has_pre_keys = True
            pre.update(str(s) for s in posting[key] if s)
    if has_pre_keys:
        return pre

    title = str(posting.get("title") or "")
    desc = str(posting.get("description_text") or posting.get("description") or "")
    return set(extract_all_skill_tags(f"{title}\n{desc}"))


def _posting_usd_midpoint(posting: dict[str, Any]) -> int | None:
    sal_min = posting.get("salary_min")
    sal_max = posting.get("salary_max")
    currency = str(posting.get("salary_currency") or "USD").strip().upper()
    if sal_min and sal_max and currency in ("", "USD"):
        lo, hi = int(sal_min), int(sal_max)
        if 25_000 <= lo <= hi <= 950_000:
            return (lo + hi) // 2
    return None


def _compute_usd_band(values: list[int], fallback_median: int | None, fallback_source: str) -> dict[str, Any]:
    if values:
        n = len(values)
        sorted_vals = sorted(values)
        med = int(statistics.median(sorted_vals))
        if n >= 4:
            q = statistics.quantiles(sorted_vals, n=4)
            p25, p75 = int(q[0]), int(q[2])
        elif n >= 2:
            p25, p75 = int(sorted_vals[0]), int(sorted_vals[-1])
        else:
            p25, p75 = int(round(med * 0.85)), int(round(med * 1.15))
        return {
            "p25": p25,
            "median": med,
            "p75": p75,
            "sample_size": n,
            "source": "matched_usd_postings",
        }

    if fallback_median is not None:
        m = int(fallback_median)
        return {
            "p25": int(round(m * 0.85)),
            "median": m,
            "p75": int(round(m * 1.15)),
            "sample_size": 0,
            "source": fallback_source,
        }

    return {
        "p25": None,
        "median": None,
        "p75": None,
        "sample_size": 0,
        "source": "insufficient_data",
    }


def match_skills_against_corpus(
    text_or_skills: str,
    postings: list[dict[str, Any]],
    analytics: dict[str, Any],
) -> dict[str, Any]:
    """Match candidate resume text or skill list against live AI job postings and market analytics.

    Returns a deterministic dictionary containing:
    - detected_skills: sorted list of matched canonical tags
    - recommended_families: top 4 job families with match score & observed median USD base
    - top_matching_jobs: top 10 live postings with overlap & matched/missing skills
    - highest_roi_missing_skills: top 6 corpus-frequent skills absent from candidate text
    - estimated_usd_band: p25, median, p75 across matched USD postings or top-family fallback
    """
    detected_skills = extract_all_skill_tags(text_or_skills)
    cand_set = set(detected_skills)
    cand_count = max(len(cand_set), 1)

    corpus_skill_counts: Counter[str] = Counter()
    family_scores: dict[str, list[float]] = defaultdict(list)
    family_usd_vals: dict[str, list[int]] = defaultdict(list)
    scored_jobs: list[dict[str, Any]] = []
    matched_usd_midpoints: list[int] = []

    for p in postings:
        p_skills = _posting_skills(p)
        for s in p_skills:
            corpus_skill_counts[s] += 1

        family = str(p.get("job_family") or p.get("family") or "JF03 · Applied AI, RAG & Data Science")
        usd_mid = _posting_usd_midpoint(p)
        if usd_mid is not None:
            family_usd_vals[family].append(usd_mid)

        matched = sorted(cand_set & p_skills)
        missing = sorted(p_skills - cand_set)

        if p_skills and matched:
            overlap_pct = round(100.0 * len(matched) / len(p_skills), 1)
            matched_weight = sum(SKILL_WEIGHTS.get(s, 1.0) for s in matched)
            total_weight = sum(SKILL_WEIGHTS.get(s, 1.0) for s in p_skills)
            weighted_overlap = matched_weight / total_weight if total_weight > 0 else 0.0
            candidate_coverage = len(matched) / cand_count
            match_score = round(100.0 * (0.55 * weighted_overlap + 0.45 * candidate_coverage), 1)
        else:
            overlap_pct = 0.0
            match_score = 0.0

        family_scores[family].append(match_score)
        if match_score > 0 and usd_mid is not None:
            matched_usd_midpoints.append(usd_mid)

        scored_jobs.append(
            {
                "company": str(p.get("company_name") or p.get("company") or ""),
                "title": str(p.get("title") or ""),
                "family": family,
                "region": str(p.get("region") or ""),
                "url": str(p.get("url") or ""),
                "matched_skills": matched,
                "missing_skills": missing,
                "overlap_pct": overlap_pct,
                "match_score": match_score,
                "salary_midpoint_usd": usd_mid,
            }
        )

    # Rank job families (top 4)
    sal_by_family = (analytics or {}).get("salary_summary", {}).get("by_job_family_median_usd", {})
    family_rankings: list[dict[str, Any]] = []
    for fam, scores in family_scores.items():
        if not scores:
            continue
        sorted_scores = sorted(scores, reverse=True)
        top_slice = sorted_scores[:5]
        avg_top = sum(top_slice) / len(top_slice)
        matched_cnt = sum(1 for sc in scores if sc > 0)
        fam_score = round(avg_top * (0.85 + 0.15 * (matched_cnt / len(scores))), 1)

        obs_med: int | None = None
        if isinstance(sal_by_family.get(fam), dict) and sal_by_family[fam].get("median_usd") is not None:
            obs_med = int(sal_by_family[fam]["median_usd"])
        elif family_usd_vals.get(fam):
            obs_med = int(statistics.median(family_usd_vals[fam]))

        family_rankings.append(
            {
                "job_family": fam,
                "match_score": fam_score,
                "matched_postings": matched_cnt,
                "total_postings": len(scores),
                "observed_median_usd": obs_med,
            }
        )

    family_rankings.sort(
        key=lambda r: (-r["match_score"], -r["matched_postings"], -r["total_postings"], r["job_family"])
    )
    recommended_families = family_rankings[:4]

    # Top 10 matching jobs
    scored_jobs.sort(
        key=lambda j: (
            -j["match_score"],
            -len(j["matched_skills"]),
            -j["overlap_pct"],
            j["company"].lower(),
            j["title"].lower(),
        )
    )
    positive_jobs = [j for j in scored_jobs if j["match_score"] > 0]
    top_matching_jobs = (positive_jobs if positive_jobs else scored_jobs)[:10]

    # Highest-ROI missing skills (top 6 not in candidate skills, ranked by live corpus frequency)
    total_postings = len(postings)
    if not corpus_skill_counts and analytics:
        for bucket in ("cloud_ai_stack_mentions", "legacy_enterprise_mentions", "compliance_mandate_mentions"):
            for k, v in (analytics.get(bucket) or {}).items():
                corpus_skill_counts[str(k)] += int(v)
        total_postings = int(analytics.get("coverage", {}).get("deduplicated_ai_postings") or 1)

    denom = max(total_postings, 1)
    missing_candidates = [
        (skill, cnt) for skill, cnt in corpus_skill_counts.items() if skill not in cand_set and cnt > 0
    ]
    missing_candidates.sort(key=lambda kv: (-kv[1], kv[0]))
    highest_roi_missing_skills = [
        {
            "skill": skill,
            "count": cnt,
            "share_pct": round(100.0 * cnt / denom, 1),
        }
        for skill, cnt in missing_candidates[:6]
    ]

    # Estimated USD band
    fallback_median: int | None = None
    fallback_source = "insufficient_data"
    for fam_entry in recommended_families:
        if fam_entry.get("observed_median_usd") is not None:
            fallback_median = int(fam_entry["observed_median_usd"])
            fallback_source = "top_family_median_fallback"
            break
    if fallback_median is None:
        overall_med = (analytics or {}).get("salary_summary", {}).get("median_midpoint_usd")
        if overall_med is not None:
            fallback_median = int(overall_med)
            fallback_source = "corpus_median_fallback"

    estimated_usd_band = _compute_usd_band(matched_usd_midpoints, fallback_median, fallback_source)

    return {
        "detected_skills": detected_skills,
        "recommended_families": recommended_families,
        "top_matching_jobs": top_matching_jobs,
        "highest_roi_missing_skills": highest_roi_missing_skills,
        "estimated_usd_band": estimated_usd_band,
    }
