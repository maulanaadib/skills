#!/usr/bin/env python3
"""Deterministic Tier-2 trigger routing and description-collision evaluator for SELCy skills.

Adapted from the multi-skill catalog Tier-2 evaluation methodology:
  1. Ensures every skill in skills/ has a trigger case entry in tools/trigger_cases.json
     with >= 3 positive prompts and >= 2 negative prompts (each naming an `owner` skill).
  2. Ranks all 14 skill descriptions against realistic user prompts using stemmed
     unigram + bigram TF-IDF cosine similarity (zero token cost, runs in CI).
  3. Verifies:
     - Positive prompts rank their skill within `top_k` (default 3), and catalog-wide
       Rank-1 accuracy meets `--min-rank1` (default 90%).
     - Negative prompts do NOT rank the excluded skill #1, and the declared `owner`
       skill strictly outranks the excluded skill.
     - Pairwise description similarity stays below 75% (error) and warns above 50%.

Usage:
    python tools/eval_triggers.py [--min-rank1 90]
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from collections import Counter

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPO_ROOT / "skills"
CASES_PATH = pathlib.Path(__file__).resolve().parent / "trigger_cases.json"

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its",
    "let", "me", "my", "no", "not", "of", "on", "one", "or", "our", "out", "so",
    "that", "the", "their", "them", "then", "there", "these", "this", "to", "up",
    "us", "use", "used", "using", "want", "we", "what", "when", "where", "which",
    "who", "why", "will", "with", "would", "you", "your",
}

COLLISION_WARN = 0.50
COLLISION_ERROR = 0.75


def stem(word: str) -> str:
    """Lightweight deterministic English suffix stemmer."""
    w = word.lower()
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    for suffix in ("ingly", "edly", "ment", "ness", "tion", "sion", "able", "ible"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            return w[: -len(suffix)]
    for suffix in ("ing", "ers", "est", "ous"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            base = w[: -len(suffix)]
            if len(base) >= 3 and base[-1] == base[-2]:
                base = base[:-1]
            return base
    if w.endswith("ed") and len(w) > 4:
        base = w[:-2]
        if len(base) >= 3 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if w.endswith("es") and len(w) > 4 and w[-3] in "sxzho":
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def tokenize(text: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    unigrams = [
        stem(t)
        for t in raw_tokens
        if t not in STOPWORDS and (len(t) > 1 or t.isdigit())
    ]
    bigrams = [f"{unigrams[i]}_{unigrams[i + 1]}" for i in range(len(unigrams) - 1)]
    return unigrams + bigrams


def load_skill_descriptions() -> dict[str, str]:
    descriptions: dict[str, str] = {}
    for skill_dir in sorted(SKILLS_ROOT.glob("*/*/")):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        txt = skill_md.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"^---\r?\n([\s\S]*?)\r?\n---", txt)
        if not m:
            continue
        desc = ""
        for line in m.group(1).splitlines():
            if line.startswith("description:"):
                desc = line[len("description:") :].strip().strip("\"'")
                break
        # Include hyphen-split skill name words once, matching how routers see name + description.
        name_words = skill_dir.name.replace("selcy-", "").replace("-", " ")
        descriptions[skill_dir.name] = f"{name_words} {desc}"
    return descriptions


def build_tfidf(docs: dict[str, str]) -> tuple[dict[str, float], dict[str, dict[str, float]]]:
    n_docs = len(docs)
    tokenized = {k: tokenize(v) for k, v in docs.items()}
    df: Counter[str] = Counter()
    for toks in tokenized.values():
        for term in set(toks):
            df[term] += 1

    idf = {
        term: math.log((1.0 + n_docs) / (1.0 + freq)) + 1.0
        for term, freq in df.items()
    }

    vectors: dict[str, dict[str, float]] = {}
    for name, toks in tokenized.items():
        tf = Counter(toks)
        vec = {t: (1.0 + math.log(c)) * idf[t] for t, c in tf.items()}
        norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        vectors[name] = {t: w / norm for t, w in vec.items()}

    return idf, vectors


def vectorize_query(query: str, idf: dict[str, float]) -> dict[str, float]:
    toks = tokenize(query)
    tf = Counter(toks)
    default_idf = math.log(1.0 + len(idf)) + 1.0
    vec = {t: (1.0 + math.log(c)) * idf.get(t, default_idf) for t, c in tf.items()}
    norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
    return {t: w / norm for t, w in vec.items()}


def cosine(v1: dict[str, float], v2: dict[str, float]) -> float:
    if len(v1) > len(v2):
        v1, v2 = v2, v1
    return sum(w * v2.get(t, 0.0) for t, w in v1.items())


def rank_skills(
    query: str, idf: dict[str, float], doc_vecs: dict[str, dict[str, float]]
) -> list[tuple[str, float]]:
    q_vec = vectorize_query(query, idf)
    scored = [(name, cosine(q_vec, d_vec)) for name, d_vec in doc_vecs.items()]
    scored.sort(key=lambda kv: (-kv[1], kv[0]))
    return scored


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-rank1", type=float, default=90.0)
    args = parser.parse_args()

    descriptions = load_skill_descriptions()
    if not descriptions:
        print("ERROR: no skills found", file=sys.stderr)
        return 2

    if not CASES_PATH.is_file():
        print(f"ERROR: missing trigger cases file at {CASES_PATH}", file=sys.stderr)
        return 2

    cases_data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases_by_skill = {entry["skill_name"]: entry for entry in cases_data.get("cases", [])}

    errors: list[str] = []
    warnings: list[str] = []

    # 1. Coverage check
    for skill_name in sorted(descriptions):
        if skill_name not in cases_by_skill:
            errors.append(f"Missing trigger eval entry for '{skill_name}' in trigger_cases.json")
            continue
        entry = cases_by_skill[skill_name]
        pos = entry.get("positive", [])
        neg = entry.get("negative", [])
        if len(pos) < 3:
            errors.append(f"'{skill_name}' has {len(pos)} positive trigger(s) — minimum is 3")
        if len(neg) < 2:
            errors.append(f"'{skill_name}' has {len(neg)} negative trigger(s) — minimum is 2")

    for extra in sorted(set(cases_by_skill) - set(descriptions)):
        errors.append(f"trigger_cases.json references unknown skill '{extra}'")

    idf, doc_vecs = build_tfidf(descriptions)

    # 2. Pairwise collision check
    names = sorted(doc_vecs)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            sim = cosine(doc_vecs[names[i]], doc_vecs[names[j]])
            if sim >= COLLISION_ERROR:
                errors.append(
                    f"Description collision ({sim * 100:.1f}% >= 75%): '{names[i]}' vs '{names[j]}'"
                )
            elif sim >= COLLISION_WARN:
                warnings.append(
                    f"High description similarity ({sim * 100:.1f}%): '{names[i]}' vs '{names[j]}'"
                )

    # 3. Positive & negative trigger routing
    pos_total = 0
    rank1_hits = 0
    topk_hits = 0
    neg_total = 0

    for skill_name in names:
        entry = cases_by_skill.get(skill_name)
        if not entry:
            continue

        for p_case in entry.get("positive", []):
            pos_total += 1
            prompt = p_case["prompt"]
            top_k = int(p_case.get("top_k", 3))
            ranked = rank_skills(prompt, idf, doc_vecs)
            rank_names = [r[0] for r in ranked]
            pos_idx = rank_names.index(skill_name) + 1  # 1-based
            if pos_idx == 1 and ranked[0][1] > 0:
                rank1_hits += 1
            if pos_idx <= top_k and dict(ranked)[skill_name] > 0:
                topk_hits += 1
            else:
                top3_fmt = ", ".join(f"{n}({s:.2f})" for n, s in ranked[:3])
                errors.append(
                    f"[{skill_name}] positive missed top-{top_k} (ranked #{pos_idx}): \"{prompt}\" -> [{top3_fmt}]"
                )

        for n_case in entry.get("negative", []):
            neg_total += 1
            prompt = n_case["prompt"]
            owner = n_case.get("owner")
            if not owner or owner not in descriptions:
                errors.append(
                    f"[{skill_name}] negative prompt missing valid 'owner' skill: \"{prompt}\""
                )
                continue
            ranked = rank_skills(prompt, idf, doc_vecs)
            scores = dict(ranked)
            if ranked[0][0] == skill_name and ranked[0][1] > 0:
                errors.append(
                    f"[{skill_name}] negative prompt ranked '{skill_name}' #1: \"{prompt}\""
                )
            if scores[owner] <= scores[skill_name]:
                errors.append(
                    f"[{skill_name}] negative owner '{owner}' ({scores[owner]:.3f}) did not outrank '{skill_name}' ({scores[skill_name]:.3f}): \"{prompt}\""
                )

    rank1_rate = (rank1_hits / pos_total * 100.0) if pos_total else 0.0
    topk_rate = (topk_hits / pos_total * 100.0) if pos_total else 0.0

    print(
        f"Evaluated {len(descriptions)} skills: {pos_total} positive prompts, {neg_total} negative pairwise checks"
    )
    print(
        f"  Top-k pass rate : {topk_hits}/{pos_total} ({topk_rate:.1f}%)"
    )
    print(
        f"  Rank-1 accuracy : {rank1_hits}/{pos_total} ({rank1_rate:.1f}%, floor {args.min_rank1:.1f}%)"
    )

    if rank1_rate < args.min_rank1:
        errors.append(
            f"Catalog Rank-1 rate {rank1_rate:.1f}% fell below --min-rank1 {args.min_rank1:.1f}%"
        )

    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  FAIL  {e}")

    if errors:
        print(f"\nFAILED: {len(errors)} trigger/routing issue(s)")
        return 1

    print("\nAll trigger routing and collision checks PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
