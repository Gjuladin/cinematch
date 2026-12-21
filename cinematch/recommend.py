"""Content-based recommendations and taste summaries."""

from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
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
    entries["profile_row"] = range(len(entries))
    available = catalog[["key", "title", "year"]].copy()
    available["title_key"] = available["title"].str.casefold()
    # A title the catalog holds exactly once can be matched on its name alone. Release years
    # disagree often enough to matter: Letterboxd dates "Kill Bill: The Whole Bloody Affair"
    # to 2004 and TMDB to 2011, and without this the film is never recognised as watched.
    unique_titles = set(available["title_key"].value_counts().loc[lambda counts: counts == 1].index)
    entries = entries.merge(available, on="title_key", suffixes=("", "_catalog"))
    entries["same_year"] = entries["year"].isna() | (entries["year"] == entries["year_catalog"])
    entries = entries[entries["same_year"] | entries["title_key"].isin(unique_titles)]
    # Sort so an exact-year row is the one kept when several history entries hit one catalog film.
    entries = entries.sort_values("same_year", kind="stable")
    return entries.drop_duplicates("key", keep="last").drop(columns="same_year")


# Field weights are hyperparameters: how many times each field is repeated in a film's
# document before TF-IDF runs. Tune them with cinematch.evaluate.grid_search
# (The Hundred-Page Machine Learning Book, 5.7 Hyperparameter Tuning).
FIELD_WEIGHTS = (4, 3, 2)


def _people(value) -> str:
    """Turn each credited person into tokens that cannot collide with ordinary words.

    Split into plain words, "Adam Driver" yields the token "driver", which TF-IDF cannot
    tell from the "driver" of a getaway-driver plot summary, and "james" is one token tying
    together 199 unrelated credits. Prefixing confines person matches to the cast and crew.
    Both the whole name and its parts are emitted, so an exact person counts for most while
    two films sharing one half of a name still match a little.

    Measured on this library (leave-one-out, k=10, best field weights per variant):
    plain words MAP 0.0797, whole names only 0.0584, prefixed whole name + parts 0.1096.
    """
    tokens = []
    for person in _parts(value):
        bits = re.findall(r"[a-z0-9]+", person.casefold())
        if bits:
            tokens.append("p_" + "_".join(bits))
            tokens.extend("p_" + bit for bit in bits)
    return " ".join(tokens)


def person_label(term: str) -> str:
    """Turn a person token back into words, for the feature list the film page shows."""
    words = []
    for token in term.split():  # a bigram feature is two tokens, each possibly a person
        if token.startswith("p_"):
            words.extend(part.capitalize() for part in token[2:].split("_"))
        else:
            words.append(token)
    return " ".join(words)


def _text(movie: pd.Series, weights: tuple[int, int, int] = FIELD_WEIGHTS) -> str:
    # Repeat fields to give them more influence when TF-IDF builds the movie vectors.
    genre_weight, director_weight, actor_weight = weights
    genres = " ".join(_parts(movie.genres))
    director = _people(movie.director)
    actors = _people(movie.actors)
    return " ".join([genres] * genre_weight + [director] * director_weight + [actors] * actor_weight + [str(movie.overview)])


def _vectorize(catalog: pd.DataFrame, weights: tuple[int, int, int] = FIELD_WEIGHTS):
    """Return the film-by-feature matrix and the fitted vectorizer that names its columns."""
    documents = catalog.apply(_text, axis=1, weights=weights).tolist()
    # TF-IDF downweights words shared by many films; bigrams also preserve phrases such as "science fiction".
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    try:
        return vectorizer.fit_transform(documents), vectorizer
    except ValueError:
        # No usable words at all (every film lacks metadata): no features to compare on.
        return csr_matrix((len(documents), 1)), None


def _matrix(catalog: pd.DataFrame, weights: tuple[int, int, int] = FIELD_WEIGHTS):
    return _vectorize(catalog, weights)[0]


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


def recommend(catalog: pd.DataFrame, profile: pd.DataFrame, watchlist_only: bool = False, limit: int = 24, weights: tuple[int, int, int] = FIELD_WEIGHTS) -> pd.DataFrame:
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
    matrix = _matrix(movies, weights)
    vector = _preference_vector(movies, profile, matrix)
    if vector is None:
        # With no rated or watched matches in the catalog, there is no learned taste signal yet.
        scores = np.full(len(movies), 50.0)
    else:
        # Raw cosine against this catalog spans a narrow band (roughly -0.3 to 0.7), so mapping it
        # straight onto 0-100 would make every film look like a coin flip. Min-max normalization
        # stretches the candidates over the full range instead, which is monotone and so does not
        # change the ranking (The Hundred-Page Machine Learning Book, 5.1.3 Normalization).
        scores = cosine_similarity(matrix, vector.reshape(1, -1)).ravel()
    ranked = movies.assign(score=scores)
    ranked = ranked[~ranked["key"].isin(seen)]
    if allowed is not None:
        ranked = ranked[ranked["key"].isin(allowed)]
    # Normalize across the films actually being ranked, after the seen ones are removed, so the
    # shown scores use the whole 0-100 range instead of the narrow band raw cosine occupies.
    if ranked.empty:
        low = high = 0.0
    else:
        low, high = float(ranked["score"].min()), float(ranked["score"].max())
    ranked["score"] = 50.0 if high - low < 1e-9 else np.round((ranked["score"] - low) / (high - low) * 100, 1)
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


def library(catalog: pd.DataFrame, profile: pd.DataFrame) -> pd.DataFrame:
    """The user's own films, with catalog artwork and genres attached where they are known.

    Uses the same matching as the recommender, so a film shown here with a poster is exactly
    one the model can reason about.
    """
    result = profile.copy().reset_index(drop=True)
    for column, default in (("poster_url", ""), ("genres", ""), ("tmdb_rating", None)):
        result[column] = default
    if profile.empty:
        return result
    movies = _catalog(catalog)
    keys = dict(zip(_matched(movies, profile)["profile_row"], _matched(movies, profile)["key"]))
    meta = movies.set_index("key")
    for column in ("poster_url", "genres", "tmdb_rating"):
        if column in meta.columns:
            result[column] = [meta.at[keys[row], column] if row in keys else None for row in range(len(result))]
    return result


def explain(catalog: pd.DataFrame, profile: pd.DataFrame, title: str, year: int, limit: int = 5) -> dict | None:
    """Say why one film scored as it did.

    The score is a cosine similarity to a weighted average of the user's history, so each
    rated film contributes `rating weight x similarity to this film`. Ranking those
    contributions names the films actually responsible for the recommendation.
    """
    movies = _catalog(catalog)
    positions = {key: index for index, key in enumerate(movies["key"])}
    key = f"{str(title).casefold()}|{int(year)}"
    if key not in positions:
        return None
    matrix, vectorizer = _vectorize(movies)
    target = matrix[positions[key]]
    film = movies.loc[movies["key"] == key].iloc[0]
    contributions = []
    for _, row in _matched(movies, profile).iterrows():
        weight = _weight(row)
        if not weight or row["key"] == key:
            continue
        neighbour = movies.loc[movies["key"] == row["key"]].iloc[0]
        similarity = float(cosine_similarity(matrix[positions[row["key"]]], target)[0, 0])
        contributions.append({
            "title": neighbour["title"],
            "year": int(neighbour["year"]),
            "rating": pd.to_numeric(row.get("rating"), errors="coerce"),
            "similarity": similarity,
            "contribution": weight * similarity,
            "shared_genres": sorted(set(_parts(film.genres)) & set(_parts(neighbour["genres"]))),
            "shared_people": sorted(
                (set(_parts(film.director)) & set(_parts(neighbour["director"])))
                | (set(_parts(film.actors)) & set(_parts(neighbour["actors"])))
            ),
        })
    contributions.sort(key=lambda item: item["contribution"], reverse=True)
    # Cosine similarity is a sum over features, so the per-feature products say which words
    # actually produced the match: the vocabulary behind the score, not a guess at it.
    features = []
    taste = _preference_vector(movies, profile, matrix)
    if taste is not None and vectorizer is not None:
        products = np.asarray(target.todense()).ravel() * taste
        names = vectorizer.get_feature_names_out()
        # Longest phrase first among equals, so "science fiction" is kept over "science" and
        # "fiction", and a term whose words are all accounted for is dropped as a repeat.
        candidates = sorted(((float(products[i]), str(names[i])) for i in np.nonzero(products > 0)[0]),
                            key=lambda item: (-item[0], -len(item[1].split())))
        covered: set[str] = set()
        for value, term in candidates:
            # Dedupe on the label, so "Adam Driver" also accounts for the bare "Adam" and
            # "Driver" tokens that follow it; otherwise one person fills the whole list.
            label = person_label(term)
            words = set(label.casefold().split())
            if words - covered:
                covered |= words
                features.append({"term": label, "value": value})
            if len(features) == 8:
                break
    positive = [item for item in contributions if item["contribution"] > 0][:6]
    against = [item for item in contributions if item["contribution"] < 0][-4:][::-1]
    return {
        "film": film,
        "features": features,
        "pulled_toward": positive,
        "pushed_away": against,
        # What the top contributors have in common with this film, most frequent first.
        "shared_genres": [value for value, _ in Counter(g for item in positive for g in item["shared_genres"]).most_common()],
        "shared_people": [value for value, _ in Counter(p for item in positive for p in item["shared_people"]).most_common()],
    }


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
