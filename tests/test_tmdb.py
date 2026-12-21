from cinematch.tmdb import TMDBClient, choose_trailer, usable_rating


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("HTTP failure")

    def json(self):
        return self.payload


class FakeSession:
    def get(self, url, **kwargs):
        if url.endswith("/search/movie"):
            return FakeResponse({"results": [{"id": 42, "title": "Arrival", "release_date": "2016-11-11"}]})
        return FakeResponse({"id": 42, "title": "Arrival", "release_date": "2016-11-11", "overview": "Visitors arrive", "poster_path": "/poster.jpg", "genres": [{"name": "Drama"}], "credits": {"crew": [{"job": "Director", "name": "Denis Villeneuve"}], "cast": [{"name": "Amy Adams"}]}, "videos": {"results": [{"site": "YouTube", "type": "Trailer", "official": True, "key": "abc123"}]}})


def test_search_enriches_film_and_provides_poster_trailer():
    client = TMDBClient("token", session=FakeSession())
    movie = client.search_movie("Arrival", 2016)
    assert movie["director"] == "Denis Villeneuve"
    assert movie["poster_url"].endswith("/poster.jpg")
    assert movie["trailer_url"] == "https://www.youtube.com/watch?v=abc123"


def test_trailer_ignores_non_youtube_videos():
    assert choose_trailer([{"site": "Vimeo", "type": "Trailer", "key": "bad"}]) is None


def test_discover_filters_by_genre_and_returns_ml_features():
    class DiscoverySession:
        def get(self, url, **kwargs):
            if url.endswith("/genre/movie/list"):
                return FakeResponse({"genres": [{"id": 80, "name": "Crime"}]})
            assert kwargs["params"]["with_genres"] == 80
            return FakeResponse({"results": [{
                "id": 101, "title": "Example Crime Film", "release_date": "2024-01-01",
                "genre_ids": [80], "overview": "A detective investigates a robbery.",
                "poster_path": "/crime.jpg",
            }]})

    films = TMDBClient("token", session=DiscoverySession()).discover_movies("Crime", pages=1)
    assert films[0]["genres"] == "Crime"
    assert films[0]["year"] == 2024
    assert films[0]["poster_url"].endswith("/crime.jpg")


def test_a_rating_the_catalog_is_missing_reads_as_no_rating():
    """A film the catalog lacks carries "" here, which float() once crashed a card on."""
    assert usable_rating("") is None
    assert usable_rating(None) is None
    assert usable_rating(float("nan")) is None
    assert usable_rating(0) is None, "TMDB writes 0 when nobody has voted"
    assert usable_rating("7.5") == 7.5
    assert usable_rating(8.1) == 8.1
