from cinematch.tmdb import TMDBClient, choose_trailer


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
