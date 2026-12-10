"""Optional movie artwork from Wikipedia's public page-image API."""

from __future__ import annotations

import re
from urllib.parse import quote, urlsplit

import requests


def _film_title(value: str) -> str:
    without_suffix = re.sub(r"\s+\([^)]*\bfilm\)$", "", value, flags=re.IGNORECASE)
    return re.sub(r"[\W_]+", "", without_suffix.casefold())


def _poster_from_page(page: dict, title: str, year: int | None) -> dict | None:
    page_title = str(page.get("title", ""))
    description = " ".join(page.get("terms", {}).get("description", [])).casefold()
    image_url = page.get("thumbnail", {}).get("source", "")
    if _film_title(page_title) != _film_title(title):
        return None
    if "film" not in description and "movie" not in description:
        return None
    if year and str(year) not in f"{page_title} {description}":
        return None
    if urlsplit(image_url).scheme != "https" or urlsplit(image_url).hostname != "upload.wikimedia.org":
        return None
    article_url = f"https://en.wikipedia.org/wiki/{quote(page_title.replace(' ', '_'), safe='():')}"
    return {"url": image_url, "article_url": article_url}


def find_posters(movies: list[tuple[str, int]], session=None) -> dict[tuple[str, int], dict]:
    """Look up images for a grid of films using at most 50 article titles per request."""
    movies = [(str(title).strip(), int(year)) for title, year in movies if str(title).strip()]
    if not movies:
        return {}
    candidates = list(dict.fromkeys(
        candidate
        for title, year in movies
        for candidate in (title, f"{title} (film)", f"{title} ({year} film)", f"{title} ({year} American film)")
    ))
    pages = []
    client = session or requests
    for start in range(0, len(candidates), 50):
        try:
            response = client.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query", "titles": "|".join(candidates[start:start + 50]),
                    "redirects": 1, "prop": "pageimages|pageterms", "piprop": "thumbnail",
                    "pithumbsize": 500, "pilicense": "any", "wbptterms": "description",
                    "format": "json", "formatversion": 2,
                },
                headers={"User-Agent": "CineMatch/1.0 (local personal movie discovery app)"},
                timeout=10,
            )
            response.raise_for_status()
            pages.extend(response.json().get("query", {}).get("pages", []))
        except (requests.RequestException, ValueError, TypeError):
            break
    result = {}
    for title, year in movies:
        for page in pages:
            poster = _poster_from_page(page, title, year)
            if poster:
                result[(title, year)] = poster
                break
    return result


def find_poster(title: str, year: int | None = None, session=None) -> dict | None:
    """Find the lead image for a matching film article, or return None."""
    if not title.strip():
        return None
    client = session or requests
    try:
        response = client.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query", "generator": "search", "gsrsearch": f"{title} {year} film" if year else f"{title} film",
                "gsrlimit": 5, "prop": "pageimages|pageterms", "piprop": "thumbnail",
                "pithumbsize": 500, "pilicense": "any", "wbptterms": "description",
                "format": "json", "formatversion": 2,
            },
            headers={"User-Agent": "CineMatch/1.0 (local personal movie discovery app)"},
            timeout=6,
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", [])
    except (requests.RequestException, ValueError, TypeError):
        return None
    for page in sorted(pages, key=lambda item: item.get("index", 99)):
        poster = _poster_from_page(page, title, year)
        if poster:
            return poster
    return None
