import requests

from cinematch.posters import find_poster, find_posters


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"HTTP {self.status}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload, status=200, query="Arrival 2016 film"):
        self.payload = payload
        self.status = status
        self.query = query

    def get(self, url, **kwargs):
        assert kwargs["params"]["pilicense"] == "any"
        assert kwargs["params"]["gsrsearch"] == self.query
        return FakeResponse(self.payload, self.status)


def test_finds_matching_film_poster_not_soundtrack_art():
    pages = [
        {"title": "Arrival (soundtrack)", "index": 1, "terms": {"description": ["2016 film soundtrack"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/soundtrack.jpg"}},
        {"title": "Arrival (film)", "index": 2, "terms": {"description": ["2016 American science fiction film"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/poster.jpg"}},
    ]
    poster = find_poster("Arrival", 2016, session=FakeSession({"query": {"pages": pages}}))
    assert poster["url"] == "https://upload.wikimedia.org/wikipedia/en/poster.jpg"
    assert poster["article_url"] == "https://en.wikipedia.org/wiki/Arrival_(film)"


def test_skips_wrong_year_and_handles_missing_or_failed_lookup():
    pages = [{"title": "Arrival (film)", "terms": {"description": ["1996 film"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/wrong.jpg"}}]
    assert find_poster("Arrival", 2016, session=FakeSession({"query": {"pages": pages}})) is None
    assert find_poster("Arrival", 2016, session=FakeSession({}, status=429)) is None


def test_matches_film_article_with_country_in_disambiguation():
    pages = [{"title": "Contact (1997 American film)", "terms": {"description": ["1997 film by Robert Zemeckis"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/contact.jpg"}}]
    poster = find_poster("Contact", 1997, session=FakeSession({"query": {"pages": pages}}, query="Contact 1997 film"))
    assert poster is not None


def test_batch_lookup_gets_multiple_films_in_one_request_and_rejects_wrong_year():
    pages = [
        {"title": "Arrival (film)", "terms": {"description": ["2016 science fiction film"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/arrival.jpg"}},
        {"title": "Contact (1997 American film)", "terms": {"description": ["1997 film"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/contact.jpg"}},
        {"title": "Dune (1984 film)", "terms": {"description": ["1984 film"]}, "thumbnail": {"source": "https://upload.wikimedia.org/wikipedia/en/old-dune.jpg"}},
    ]

    class BatchSession:
        calls = 0

        def get(self, url, **kwargs):
            self.calls += 1
            params = kwargs["params"]
            assert params["action"] == "query"
            assert "Arrival (film)" in params["titles"]
            assert "Contact (1997 American film)" in params["titles"]
            return FakeResponse({"query": {"pages": pages}})

    session = BatchSession()
    posters = find_posters([("Arrival", 2016), ("Contact", 1997), ("Dune", 2021)], session=session)
    assert session.calls == 1
    assert posters[("Arrival", 2016)]["url"].endswith("arrival.jpg")
    assert posters[("Contact", 1997)]["url"].endswith("contact.jpg")
    assert ("Dune", 2021) not in posters
