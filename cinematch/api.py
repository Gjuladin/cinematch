"""HTTP wrapper over the recommender, so the Expo app can use the same model as the web app.

The model stays in Python: scikit-learn has no React Native equivalent, and reimplementing
TF-IDF in JavaScript would mean two models to keep honest instead of one. The phone calls
this service over the local network.

Run it with:
    .venv/bin/python -m cinematch.api
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from cinematch.accounts import (
    create_session,
    default_db_path,
    load_profile,
    login as login_user,
    register as register_user,
    remove_entry,
    revoke_session,
    save_profile,
    session_user,
    set_entry,
    username_for_user,
)
from cinematch.recommend import explain, favorites, library, profile_signals, recommend
from cinematch.tmdb import TMDBClient, TMDBError, usable_rating, usable_url

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "movies.csv"

app = FastAPI(title="CineMatch")
# Expo serves the app from a random port on the LAN, so the origin is not knowable up front.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@lru_cache(maxsize=1)
def catalog() -> pd.DataFrame:
    return pd.read_csv(CATALOG_PATH).fillna("")


def token() -> str:
    return os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()


def current_user(authorization: str = Header(default="")) -> int:
    """The signed-in user, from the same session token the web app issues."""
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    user_id = session_user(default_db_path(), token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Sign in to continue.")
    return user_id


def profile(user_id: int) -> pd.DataFrame:
    return load_profile(default_db_path(), user_id)


class Credentials(BaseModel):
    username: str
    password: str


@app.post("/api/register")
def register(body: Credentials) -> dict:
    try:
        user_id = register_user(default_db_path(), body.username, body.password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"token": create_session(default_db_path(), user_id),
            "username": username_for_user(default_db_path(), user_id)}


@app.post("/api/login")
def login(body: Credentials) -> dict:
    user_id = login_user(default_db_path(), body.username, body.password)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    return {"token": create_session(default_db_path(), user_id),
            "username": username_for_user(default_db_path(), user_id)}


@app.post("/api/logout")
def logout(authorization: str = Header(default="")) -> dict:
    if authorization.lower().startswith("bearer "):
        revoke_session(default_db_path(), authorization[7:].strip())
    return {"ok": True}


def _cards(frame: pd.DataFrame) -> list[dict]:
    """The fields a poster card needs, with NaN flattened to JSON-safe values."""
    cards = []
    for row in frame.to_dict("records"):
        cards.append({
            "title": str(row.get("title", "")),
            "year": int(pd.to_numeric(row.get("year"), errors="coerce") or 0),
            "genres": str(row.get("genres", "")),
            "poster": usable_url(row.get("poster_url")),
            "tmdbRating": usable_rating(row.get("tmdb_rating")),
            "score": float(row["score"]) if pd.notna(row.get("score")) else None,
            "reason": str(row.get("reason", "")),
            "rating": usable_rating(row.get("rating")),
            "watched": bool(row.get("watched")) if pd.notna(row.get("watched")) else False,
            "watchlist": bool(row.get("watchlist")) if pd.notna(row.get("watchlist")) else False,
        })
    return cards


def _with_library(frame: pd.DataFrame, user_id: int) -> pd.DataFrame:
    """Attach the viewer's rating/watched/watchlist to catalog rows.

    recommend() ranks the catalog and knows nothing about the library, so without this a
    card can never show that a film is already on the watchlist.
    """
    if frame.empty:
        return frame
    mine = library(catalog(), profile(user_id))
    if mine.empty:
        return frame
    def key(data):
        years = pd.to_numeric(data["year"], errors="coerce").astype("Int64").astype(str)
        return data["title"].astype(str).str.casefold().str.strip() + "|" + years
    flags = mine[["rating", "watched", "watchlist"]].assign(_key=key(mine)).drop_duplicates("_key")
    merged = frame.assign(_key=key(frame)).merge(flags, on="_key", how="left").drop(columns="_key")
    for column in ("watched", "watchlist"):
        merged[column] = merged[column].fillna(False).astype(bool)
    return merged


@app.get("/api/profile")
def read_profile(user_id: int = Depends(current_user)) -> dict:
    mine = profile(user_id)
    signals = profile_signals(catalog(), mine)
    favourites = favorites(catalog(), mine)
    watched = int((mine["watched"].astype(bool) | mine["rating"].notna()).sum()) if not mine.empty else 0
    return {
        "films": len(mine),
        "watched": watched,
        "watchlist": int(mine["watchlist"].astype(bool).sum()) if not mine.empty else 0,
        "matched": signals["matched"],
        "liked": signals["liked"],
        "catalog": len(catalog()),
        "genres": favourites["genres"][:6],
        "directors": favourites["directors"][:6],
        "actors": favourites["actors"][:6],
        "username": username_for_user(default_db_path(), user_id),
    }


@app.get("/api/recommendations")
def read_recommendations(limit: int = 30, genre: str | None = None,
                         user_id: int = Depends(current_user)) -> dict:
    pool = catalog()
    if genre:
        # recommend() ranks whatever pool it is given, so a genre filter narrows the pool.
        pool = pool[pool["genres"].astype(str).str.contains(genre, case=False, regex=False, na=False)]
    ranked = recommend(pool, profile(user_id), limit=limit)
    return {"films": _cards(_with_library(ranked, user_id))}


@app.get("/api/watchlist")
def read_watchlist(limit: int = 60, user_id: int = Depends(current_user)) -> dict:
    results = recommend(catalog(), profile(user_id), watchlist_only=True, limit=limit)
    return {"films": _cards(_with_library(results, user_id))}


@app.get("/api/library")
def read_library(view: str = "all", page: int = 1, size: int = 40,
                 user_id: int = Depends(current_user)) -> dict:
    mine = library(catalog(), profile(user_id))
    if view == "watched":
        mine = mine[mine["watched"].astype(bool) | mine["rating"].notna()]
    elif view == "watchlist":
        mine = mine[mine["watchlist"].astype(bool)]
    mine = mine.sort_values(["rating", "title"], ascending=[False, True], na_position="last")
    start = max(0, (page - 1) * size)
    return {"total": len(mine), "page": page, "size": size,
            "films": _cards(mine.iloc[start:start + size])}


@app.get("/api/search")
def search(q: str, limit: int = 20, user_id: int = Depends(current_user)) -> dict:
    query = q.strip()
    if not query:
        return {"films": []}
    movies = catalog()
    hits = movies[movies["title"].astype(str).str.contains(query, case=False, regex=False, na=False)]
    starts = hits["title"].astype(str).str.lower().str.startswith(query.lower())
    hits = hits.assign(_s=~starts).sort_values(["_s", "title"]).drop(columns="_s").head(limit)
    if token() and len(hits) < limit:
        try:
            remote = pd.DataFrame(TMDBClient(token()).search_movies(query))
        except TMDBError:
            remote = pd.DataFrame()
        if not remote.empty:
            hits = pd.concat([hits, remote], ignore_index=True)
    if hits.empty:
        return {"films": []}
    for column in ("genres", "poster_url", "overview"):
        hits[column] = hits[column].fillna("") if column in hits.columns else ""
    key = hits["title"].astype(str).str.casefold() + "|" + pd.to_numeric(hits["year"], errors="coerce").astype("Int64").astype(str)
    hits = hits.assign(_key=key).drop_duplicates("_key").head(limit)
    mine = library(movies, profile(user_id))
    if not mine.empty:
        mine_key = mine["title"].astype(str).str.casefold() + "|" + pd.to_numeric(mine["year"], errors="coerce").astype("Int64").astype(str)
        mine = mine[["rating", "watched", "watchlist"]].assign(_key=mine_key)
        hits = hits.merge(mine, on="_key", how="left")
        for column in ("watched", "watchlist"):
            hits[column] = hits[column].fillna(False).astype(bool)
    return {"films": _cards(hits.drop(columns="_key"))}


@app.get("/api/film")
def read_film(title: str, year: int, user_id: int = Depends(current_user)) -> dict:
    movies, mine = catalog(), profile(user_id)
    detail = explain(movies, mine, title, year)
    if detail is not None:
        film = detail["film"]
        scored = recommend(movies, mine, limit=len(movies))
        row = scored.loc[(scored["title"] == film["title"]) & (scored["year"] == int(film["year"]))]
        match = float(row.iloc[0]["score"]) if len(row) else None
    else:
        fetched = None
        if token():
            try:
                fetched = TMDBClient(token()).search_movie(title, year)
            except TMDBError:
                fetched = None
        if fetched is None:
            raise HTTPException(status_code=404, detail="That film could not be found.")
        film, match = pd.Series(fetched), None

    entry = None
    if not mine.empty:
        same = mine[(mine["title"].astype(str).str.casefold() == str(film["title"]).casefold())
                    & (pd.to_numeric(mine["year"], errors="coerce") == float(film["year"]))]
        if len(same):
            row = same.iloc[0]
            entry = {
                "rating": usable_rating(row["rating"]),
                "watched": bool(row["watched"]) or pd.notna(row["rating"]),
                "watchlist": bool(row["watchlist"]),
            }
    return {
        "title": str(film["title"]),
        "year": int(film["year"]),
        "genres": str(film.get("genres", "")),
        "director": str(film.get("director", "")),
        "actors": str(film.get("actors", "")),
        "overview": str(film.get("overview", "")),
        "poster": usable_url(film.get("poster_url")),
        "tmdbRating": usable_rating(film.get("tmdb_rating")),
        "trailer": usable_url(film.get("trailer_url")),
        "match": match,
        "entry": entry,
        "why": None if detail is None else {
            "features": detail["features"],
            "pulledToward": [
                {"title": item["title"], "year": int(item["year"]), "rating": float(item["rating"]),
                 "similarity": round(float(item["similarity"]), 3),
                 "contribution": round(float(item["contribution"]), 4)}
                for item in detail["pulled_toward"]],
            "pushedAway": [
                {"title": item["title"], "year": int(item["year"]), "rating": float(item["rating"])}
                for item in detail["pushed_away"]],
            "sharedGenres": detail["shared_genres"][:6],
            "sharedPeople": detail["shared_people"][:6],
        },
    }


class LibraryEdit(BaseModel):
    title: str
    year: int
    action: str  # watchlist | watched | rate | remove
    rating: float | None = None


@app.post("/api/library")
def edit_library(edit: LibraryEdit, user_id: int = Depends(current_user)) -> dict:
    mine = profile(user_id)
    if edit.action == "remove":
        updated = remove_entry(mine, edit.title, edit.year)
    elif edit.action == "watchlist":
        updated = set_entry(mine, edit.title, edit.year, watchlist=True)
    elif edit.action == "watched":
        updated = set_entry(mine, edit.title, edit.year, watched=True)
    elif edit.action == "rate":
        if edit.rating is None or not 0.5 <= edit.rating <= 5:
            raise HTTPException(status_code=400, detail="A rating must be between 0.5 and 5.")
        updated = set_entry(mine, edit.title, edit.year, rating=edit.rating, watched=True)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown action {edit.action!r}.")
    save_profile(default_db_path(), user_id, updated)
    return {"films": len(updated)}


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("CINEMATCH_API_PORT", "8000")))


if __name__ == "__main__":
    main()
