"""Offline evaluation of the recommender.

Everything here follows The Hundred-Page Machine Learning Book:

* precision@k           -- 5.6.2 Precision/Recall
* average precision/MAP -- 10.2 Learning to Rank
* leave-one-out folds   -- 5.7.1 Cross-Validation (k-fold with k = number of examples)
* grid search           -- 5.7 Hyperparameter Tuning

The task is ranking, not classification, so a "relevant document" is a film the user
rated highly and a "query" is that user's remaining history.
"""

from __future__ import annotations

import pandas as pd

from .recommend import FIELD_WEIGHTS, recommend

LIKED_RATING = 4.0


def _key(title, year) -> tuple[str, int]:
    numeric_year = pd.to_numeric(year, errors="coerce")
    return str(title).casefold().strip(), int(numeric_year) if pd.notna(numeric_year) else 0


def _liked(profile: pd.DataFrame, threshold: float = LIKED_RATING) -> pd.DataFrame:
    ratings = pd.to_numeric(profile.get("rating"), errors="coerce")
    return profile[ratings >= threshold]


def _answerable(catalog: pd.DataFrame, liked: pd.DataFrame) -> pd.DataFrame:
    """Keep only held-out films the catalog actually contains.

    A liked film that is missing from the catalog can never be ranked, so counting it as a
    miss measures catalog coverage, not the model. Coverage is reported separately.
    """
    present = {_key(row.title, row.year) for row in catalog.itertuples()}
    return liked[[_key(row.title, row.year) in present for row in liked.itertuples()]]


def _rank_of(ranked: pd.DataFrame, target: tuple[str, int]) -> int | None:
    """1-based position of a film in a ranked result, or None when it is absent."""
    for position, row in enumerate(ranked.itertuples(), start=1):
        if _key(row.title, row.year) == target:
            return position
    return None


def leave_one_out(catalog: pd.DataFrame, profile: pd.DataFrame, k: int = 10,
                  threshold: float = LIKED_RATING, weights: tuple[int, int, int] = FIELD_WEIGHTS) -> dict:
    """Hide one liked film at a time, then see how the model ranks it back.

    Each held-out film is one query with exactly one relevant document, so
    average precision collapses to 1/rank and precision@k cannot exceed 1/k.
    """
    all_liked = _liked(profile, threshold)
    liked = _answerable(catalog, all_liked)
    ranks: list[int | None] = []
    for position in range(len(liked)):
        held = liked.iloc[position]
        remaining = profile.drop(index=held.name)
        if _liked(remaining, threshold).empty:
            continue  # nothing left to learn a taste from
        ranked = recommend(catalog, remaining, limit=len(catalog), weights=weights)
        ranks.append(_rank_of(ranked, _key(held["title"], held["year"])))

    queries = len(ranks)
    coverage = len(liked) / len(all_liked) if len(all_liked) else 0.0
    if not queries:
        return {"queries": 0, "hits_at_k": 0, "precision_at_k": 0.0, "recall_at_k": 0.0, "map": 0.0,
                "k": k, "ranks": [], "coverage": coverage, "liked": len(all_liked)}
    hits = [rank for rank in ranks if rank is not None and rank <= k]
    return {
        "queries": queries,
        "hits_at_k": len(hits),
        # 5.6.2: relevant documents retrieved / documents retrieved, averaged over queries.
        "precision_at_k": len(hits) / (queries * k),
        # One relevant document per query, so recall@k is the share of queries that hit.
        "recall_at_k": len(hits) / queries,
        # 10.2: AveP with a single relevant document is 1/rank; MAP averages it over queries.
        "map": sum(1 / rank for rank in ranks if rank is not None) / queries,
        "k": k,
        "ranks": ranks,
        # Share of the user's liked films the catalog contains; the rest cannot be scored at all.
        "coverage": coverage,
        "liked": len(all_liked),
    }


def grid_search(catalog: pd.DataFrame, profile: pd.DataFrame, grid: list[tuple[int, int, int]],
                k: int = 10, threshold: float = LIKED_RATING) -> list[tuple[tuple[int, int, int], float]]:
    """Score every candidate field weighting by MAP, best first (5.7 Hyperparameter Tuning)."""
    scored = [(weights, leave_one_out(catalog, profile, k, threshold, weights)["map"]) for weights in grid]
    return sorted(scored, key=lambda pair: pair[1], reverse=True)


def report(catalog: pd.DataFrame, profile: pd.DataFrame, k: int = 10) -> str:
    result = leave_one_out(catalog, profile, k)
    if not result["queries"]:
        return "Not enough highly rated films in the catalog to evaluate."
    return (
        f"Catalog: {len(catalog)} films · queries: {result['queries']} (one held-out liked film each)\n"
        f"coverage:     {result['coverage']:.3f}  ({result['queries']}/{result['liked']} liked films exist in the catalog and can be ranked)\n"
        f"recall@{k}:    {result['recall_at_k']:.3f}  ({result['hits_at_k']}/{result['queries']} held-out films ranked in the top {k})\n"
        f"precision@{k}: {result['precision_at_k']:.3f}  (ceiling is {1 / k:.3f}: one relevant film per query)\n"
        f"MAP:          {result['map']:.3f}  (1.000 means every held-out film came back first)\n"
        f"ranks:        {result['ranks']}"
    )


if __name__ == "__main__":  # pragma: no cover - manual run: python -m cinematch.evaluate
    import argparse
    from pathlib import Path

    from .imports import combine_profiles, load_letterboxd

    parser = argparse.ArgumentParser(description="Evaluate the recommender on the sample profile.")
    parser.add_argument("-k", type=int, default=10, help="cutoff for precision@k and recall@k")
    parser.add_argument("--grid", action="store_true", help="also grid-search the field weights (slow)")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent / "data"
    movies = pd.read_csv(root / "movies.csv").fillna("")
    history = combine_profiles([
        load_letterboxd((root / name).read_bytes(), name)
        for name in ("sample_ratings.csv", "sample_watchlist.csv")
    ])
    print(report(movies, history, args.k))
    # One relevant film among N candidates ranked at random; the yardstick MAP has to beat.
    print(f"chance MAP:   {sum(1 / rank for rank in range(1, len(movies) + 1)) / len(movies):.4f}")

    if args.grid:
        print("\nField weights (genres, director, actors) by MAP:")
        candidates = [(g, d, a) for g in (1, 2, 4, 6) for d in (0, 1, 3) for a in (0, 1, 2)]
        for weights, score in grid_search(movies, history, candidates, args.k)[:8]:
            print(f"  {weights}  MAP {score:.3f}")
