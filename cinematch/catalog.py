"""Build the local film catalog from TMDB.

Discover gives popular films 20 at a time but no credits, so each film needs one
detail call to pick up its director and cast. Run it with:

    python -m cinematch.catalog --pages 150 --out data/movies.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from .tmdb import TMDBClient, TMDBError

COLUMNS = ["title", "year", "genres", "director", "actors", "overview", "tmdb_rating", "poster_url", "tmdb_id"]
WORKERS = 8
MAX_DISCOVER_PAGE = 500  # TMDB refuses pages past this


def _retrying_get(client: TMDBClient, path: str, params: dict | None = None, attempts: int = 4) -> dict:
    """TMDB answers 429 when we go too fast; back off and try again."""
    for attempt in range(attempts):
        try:
            return client._get(path, params)
        except TMDBError:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)
    return {}


def discover_ids(client: TMDBClient, pages: int, min_votes: int = 100) -> list[int]:
    ids: list[int] = []
    seen: set[int] = set()
    for page in range(1, min(pages, MAX_DISCOVER_PAGE) + 1):
        payload = _retrying_get(client, "/discover/movie", {
            "include_adult": "false", "sort_by": "popularity.desc",
            "vote_count.gte": min_votes, "page": page,
        })
        results = payload.get("results", [])
        if not results:
            break
        for item in results:
            if item.get("id") and item["id"] not in seen:
                seen.add(item["id"])
                ids.append(item["id"])
        print(f"\rdiscover page {page}/{pages} · {len(ids)} films", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    return ids


def fetch_film(client: TMDBClient, tmdb_id: int) -> dict | None:
    try:
        details = _retrying_get(client, f"/movie/{tmdb_id}", {"append_to_response": "credits"})
    except TMDBError:
        return None
    release = details.get("release_date") or ""
    credits = details.get("credits", {})
    poster = details.get("poster_path")
    year = int(release[:4]) if release[:4].isdigit() else 0
    title = details.get("title") or ""
    if not title or not year:
        return None
    return {
        "title": title,
        "year": year,
        "genres": "|".join(item["name"] for item in details.get("genres", [])),
        "director": "|".join(item["name"] for item in credits.get("crew", []) if item.get("job") == "Director"),
        "actors": "|".join(item["name"] for item in credits.get("cast", [])[:6]),
        "overview": (details.get("overview") or "").replace("\n", " ").strip(),
        "tmdb_rating": round(float(details.get("vote_average") or 0), 1) or "",
        "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else "",
        "tmdb_id": tmdb_id,
    }


def build(token: str, pages: int, min_votes: int = 100) -> list[dict]:
    session = requests.Session()
    client = TMDBClient(token, session)
    ids = discover_ids(client, pages, min_votes)
    films: list[dict] = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for done, film in enumerate(pool.map(lambda i: fetch_film(client, i), ids), start=1):
            if film:
                films.append(film)
            if done % 50 == 0 or done == len(ids):
                print(f"\rdetails {done}/{len(ids)} · kept {len(films)}", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    # Same title and year twice is the same film as far as the recommender is concerned.
    unique = {(film["title"].casefold(), film["year"]): film for film in films}
    return sorted(unique.values(), key=lambda film: (-float(film["tmdb_rating"] or 0), film["title"]))


def write_csv(films: list[dict], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(films)


if __name__ == "__main__":  # pragma: no cover - manual run
    import os

    from dotenv import load_dotenv

    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=int, default=150, help="discover pages, 20 films each")
    parser.add_argument("--min-votes", type=int, default=100, help="skip films with fewer TMDB votes")
    parser.add_argument("--out", type=Path, default=root / "data" / "movies.csv")
    args = parser.parse_args()

    api_token = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
    if not api_token:
        raise SystemExit("Set TMDB_READ_ACCESS_TOKEN in .env first.")

    catalog = build(api_token, args.pages, args.min_votes)
    write_csv(catalog, args.out)
    print(f"wrote {len(catalog)} films to {args.out}")
