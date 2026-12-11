"""Content-based recommendations and taste summaries."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _parts(value) -> list[str]:
    return [part.strip() for part in str(value or "").split("|") if part.strip()]


def _catalog(catalog: pd.DataFrame) -> pd.DataFrame:
    result = catalog.copy().fillna("")
    result["year"] = pd.to_numeric(result["year"], errors="coerce").fillna(0).astype(int)
    result["key"] = result["title"].str.casefold() + "|" + result["year"].astype(str)
    return result.drop_duplicates("key").reset_index(drop=True)


def _matched(catalog: pd.DataFrame, profile: pd.DataFrame) -> pd.DataFrame:
    if profile.empty:
        return pd.DataFrame(columns=["key", "rating", "watched", "watchlist"])
    entries = profile.copy()
    entries["year"] = pd.to_numeric(entries["year"], errors="coerce")
    entries["title_key"] = entries["title"].astype(str).str.casefold().str.strip()
    available = catalog[["key", "title", "year"]].copy()
    available["title_key"] = available["title"].str.casefold()
    entries = entries.merge(available, on="title_key", suffixes=("", "_catalog"))
    entries = entries[entries["year"].isna() | (entries["year"] == entries["year_catalog"])]
    return entries.drop_duplicates("key", keep="last")


def _text(movie: pd.Series) -> str:
    # Repeat fields to give them more influence when TF-IDF builds the movie vectors.
    genres = " ".join(_parts(movie.genres))
    director = " ".join(_parts(movie.director))
    actors = " ".join(_parts(movie.actors))
    return " ".join([genres] * 4 + [director] * 3 + [actors] * 2 + [str(movie.overview)])


def _matrix(catalog: pd.DataFrame):
    documents = catalog.apply(_text, axis=1).tolist()
    # TF-IDF downweights words shared by many films; bigrams also preserve phrases such as "science fiction".
    return TfidfVectorizer(stop_words="english", ngram_range=(1, 2)).fit_transform(documents)


def _weight(row: pd.Series) -> float:
    rating = pd.to_numeric(row.get("rating"), errors="coerce")
    if pd.notna(rating):
        # Center ratings at 3 stars: 5 → +1, 3 → 0, and 1 → -1.
        return float((rating - 3) / 2)
    # An unrated watched film adds a small positive hint, weaker than an explicit rating.
    return 0.2 if bool(row.get("watched", False)) else 0.0


def _preference_vector(catalog: pd.DataFrame, profile: pd.DataFrame, matrix):
    matches = _matched(catalog, profile)
    positions = {key: i for i, key in enumerate(catalog["key"])}
    indices, weights = [], []
    for _, row in matches.iterrows():
        weight = _weight(row)
        if weight:
            indices.append(positions[row["key"]])
            weights.append(weight)
    if not weights:
        return None
    # Add liked-film vectors and subtract disliked-film vectors; normalize so profile size
    # does not by itself make the scores larger.
    return np.asarray(matrix[indices].multiply(np.asarray(weights)[:, None]).sum(axis=0)).ravel() / sum(abs(w) for w in weights)


def profile_signals(catalog: pd.DataFrame, profile: pd.DataFrame) -> dict[str, int]:
    """Count history entries that can actually contribute to the catalog taste vector."""
    matched = _matched(_catalog(catalog), profile)
    weights = matched.apply(_weight, axis=1) if not matched.empty else pd.Series(dtype=float)
    return {
        "matched": int((weights != 0).sum()),
        "liked": int((weights > 0).sum()),
        "disliked": int((weights < 0).sum()),
    }


def favorites(catalog: pd.DataFrame, profile: pd.DataFrame, limit: int = 3) -> dict[str, list[str]]:
    """Return ranked genres, directors and actors from liked films."""
    movies = _catalog(catalog)
    matches = _matched(movies, profile)
    joined = movies.merge(matches[["key", "rating", "watched"]], on="key", how="inner")
    output = {}
    for label, column in (("genres", "genres"), ("directors", "director"), ("actors", "actors")):
        counts = Counter()
        for _, row in joined.iterrows():
            weight = max(0, _weight(row))
            for value in _parts(row[column]):
                counts[value] += weight
        output[label] = [name for name, _ in counts.most_common(limit)]
    return output


def recommend(catalog: pd.DataFrame, profile: pd.DataFrame, watchlist_only: bool = False, limit: int = 24) -> pd.DataFrame:
    """Rank unseen catalog films by TF-IDF cosine similarity to viewing taste."""
    movies = _catalog(catalog)
    if movies.empty:
        return movies.assign(score=pd.Series(dtype=float), reason=pd.Series(dtype=str))
    if watchlist_only and not profile.empty:
        pending = profile.loc[profile["watchlist"].astype(bool), ["title", "year"]].copy()
        pending["year"] = pd.to_numeric(pending["year"], errors="coerce").fillna(0).astype(int)
        pending["key"] = pending["title"].str.casefold() + "|" + pending["year"].astype(str)
        pending = pending.loc[~pending["key"].isin(movies["key"])]
        if not pending.empty:
            for column in ("genres", "director", "actors", "overview"):
                pending[column] = ""
            movies = _catalog(pd.concat([movies, pending.drop(columns="key")], ignore_index=True))
    matches = _matched(movies, profile)
    seen = set(matches.loc[matches["watched"].astype(bool) | matches["rating"].notna(), "key"])
    allowed = set(matches.loc[matches["watchlist"].astype(bool), "key"]) if watchlist_only else None
    matrix = _matrix(movies)
    vector = _preference_vector(movies, profile, matrix)
    if vector is None:
        # With no rated or watched matches in the catalog, there is no learned taste signal yet.
        scores = np.full(len(movies), 50.0)
    else:
        # Compare every movie vector to the user's profile; map cosine's [-1, 1] range to [0, 100].
        scores = cosine_similarity(matrix, vector.reshape(1, -1)).ravel()
        scores = np.clip((scores + 1) * 50, 0, 100)
    ranked = movies.assign(score=np.round(scores, 1))
    ranked = ranked[~ranked["key"].isin(seen)]
    if allowed is not None:
        ranked = ranked[ranked["key"].isin(allowed)]
    fav = favorites(catalog, profile)

    def reason(row):
        if not any((row.genres, row.director, row.actors, row.overview)):
            return "Metadata unavailable for a tailored match"
        for genre in _parts(row.genres):
            if genre in fav["genres"]:
                return f"Matches your interest in {genre.lower()}"
        for director in _parts(row.director):
            if director in fav["directors"]:
                return f"More from director {director}"
        for actor in _parts(row.actors):
            if actor in fav["actors"]:
                return f"Features {actor}"
        return "A new direction for your next watch" if vector is not None else "Explore the collection"

    ranked["reason"] = ranked.apply(reason, axis=1)
    return ranked.sort_values(["score", "title"], ascending=[False, True]).head(limit).drop(columns="key").reset_index(drop=True)


def compare_tastes(catalog: pd.DataFrame, first: pd.DataFrame, second: pd.DataFrame) -> dict:
    """Compare content preference vectors and report common high-rated films."""
    movies = _catalog(catalog)
    if movies.empty:
        return {"score": 0, "shared_likes": [], "first_favorites": {}, "second_favorites": {}}
    matrix = _matrix(movies)
    left = _preference_vector(movies, first, matrix)
    right = _preference_vector(movies, second, matrix)
    score = round(float(np.clip(cosine_similarity(left.reshape(1, -1), right.reshape(1, -1))[0, 0], 0, 1) * 100)) if left is not None and right is not None else 0
    first_likes = set(_matched(movies, first).loc[lambda frame: pd.to_numeric(frame["rating"], errors="coerce") >= 4, "key"])
    second_likes = set(_matched(movies, second).loc[lambda frame: pd.to_numeric(frame["rating"], errors="coerce") >= 4, "key"])
    shared = movies.loc[movies["key"].isin(first_likes & second_likes), "title"].tolist()
    return {"score": score, "shared_likes": shared, "first_favorites": favorites(catalog, first), "second_favorites": favorites(catalog, second)}
