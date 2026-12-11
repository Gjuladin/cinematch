"""Small TMDB API adapter for metadata and images."""

from __future__ import annotations

import requests


class TMDBError(RuntimeError):
    pass


def usable_url(value) -> str | None:
    """Ignore missing values introduced when local and TMDB rows are combined."""
    return value if isinstance(value, str) and value.startswith("https://") else None


def choose_trailer(videos: list[dict]) -> str | None:
    candidates = [video for video in videos if video.get("site") == "YouTube" and video.get("type") == "Trailer" and video.get("key")]
    if not candidates:
        return None
    candidates.sort(key=lambda video: not video.get("official", False))
    return f"https://www.youtube.com/watch?v={candidates[0]['key']}"


class TMDBClient:
    BASE = "https://api.themoviedb.org/3"

    def __init__(self, token: str, session=None):
        self.token = token.strip()
        self.session = session or requests.Session()

    def _get(self, path: str, params: dict | None = None) -> dict:
        if not self.token:
            raise TMDBError("Set TMDB_READ_ACCESS_TOKEN in .env to enable live movie details.")
        try:
            response = self.session.get(
                f"{self.BASE}{path}", params=params or {},
                headers={"Authorization": f"Bearer {self.token}", "accept": "application/json"}, timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            raise TMDBError(f"TMDB could not be reached: {exc}") from exc

    def search_movie(self, title: str, year: int | None = None) -> dict | None:
        params = {"query": title, "include_adult": "false"}
        if year:
            params["year"] = int(year)
        results = self._get("/search/movie", params).get("results", [])
        if not results:
            return None
        exact = [movie for movie in results if movie.get("title", "").casefold() == title.casefold()]
        movie = (exact or results)[0]
        details = self._get(f"/movie/{movie['id']}", {"append_to_response": "credits,videos"})
        crew = details.get("credits", {}).get("crew", [])
        cast = details.get("credits", {}).get("cast", [])
        poster = details.get("poster_path")
        return {
            "title": details.get("title", title),
            "year": int(details.get("release_date", "0000")[:4] or 0),
            "genres": "|".join(item["name"] for item in details.get("genres", [])),
            "director": "|".join(item["name"] for item in crew if item.get("job") == "Director"),
            "actors": "|".join(item["name"] for item in cast[:6]),
            "overview": details.get("overview", ""),
            "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else None,
            "trailer_url": choose_trailer(details.get("videos", {}).get("results", [])),
            "tmdb_id": movie["id"],
        }

    def discover_movies(self, genre: str | None = None, pages: int = 2) -> list[dict]:
        """Fetch a broad, genre-filterable candidate pool for CineMatch to re-rank."""
        genres = self._get("/genre/movie/list").get("genres", [])
        genre_ids = {item["name"].casefold(): item["id"] for item in genres}
        genre_id = genre_ids.get(genre.casefold()) if genre else None
        if genre and genre_id is None:
            return []
        by_id = {item["id"]: item["name"] for item in genres}
        candidates = []
        for page in range(1, max(1, min(pages, 3)) + 1):
            payload = self._get("/discover/movie", {
                "include_adult": "false", "sort_by": "popularity.desc",
                "vote_count.gte": 100, "page": page,
                **({"with_genres": genre_id} if genre_id else {}),
            })
            for item in payload.get("results", []):
                release = item.get("release_date", "")
                poster = item.get("poster_path")
                candidates.append({
                    "title": item.get("title", ""),
                    "year": int(release[:4] or 0),
                    "genres": "|".join(by_id[value] for value in item.get("genre_ids", []) if value in by_id),
                    "director": "", "actors": "", "overview": item.get("overview", ""),
                    "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else None,
                    "trailer_url": None, "tmdb_id": item.get("id"),
                })
        return candidates
