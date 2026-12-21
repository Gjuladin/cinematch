import csv

from cinematch.catalog import COLUMNS, fetch_film, write_csv
from cinematch.tmdb import TMDBClient, TMDBError


DETAILS = {
    "title": "Arrival",
    "release_date": "2016-11-10",
    "genres": [{"name": "Science Fiction"}, {"name": "Drama"}],
    "overview": "A linguist meets\nalien visitors",
    "vote_average": 7.573,
    "poster_path": "/abc.jpg",
    "credits": {
        "crew": [{"job": "Editor", "name": "Joe Walker"}, {"job": "Director", "name": "Denis Villeneuve"}],
        "cast": [{"name": f"Actor {i}"} for i in range(1, 9)],
    },
}


class FakeClient(TMDBClient):
    def __init__(self, payload, error=False):
        self.payload, self.error, self.calls = payload, error, 0

    def _get(self, path, params=None):
        self.calls += 1
        if self.error:
            raise TMDBError("boom")
        return self.payload


def test_fetch_film_maps_tmdb_details_onto_catalog_columns():
    film = fetch_film(FakeClient(DETAILS), 329865)
    assert film["title"] == "Arrival"
    assert film["year"] == 2016
    assert film["genres"] == "Science Fiction|Drama"
    assert film["director"] == "Denis Villeneuve"
    assert film["actors"] == "Actor 1|Actor 2|Actor 3|Actor 4|Actor 5|Actor 6"  # capped at six
    assert film["overview"] == "A linguist meets alien visitors"  # newline flattened for CSV
    assert film["tmdb_rating"] == 7.6
    assert film["poster_url"].endswith("/abc.jpg")
    assert set(film) == set(COLUMNS)


def test_films_without_a_title_or_release_year_are_skipped():
    assert fetch_film(FakeClient({**DETAILS, "release_date": ""}), 1) is None
    assert fetch_film(FakeClient({**DETAILS, "title": ""}), 2) is None


def test_a_film_that_keeps_failing_is_dropped_after_retrying(monkeypatch):
    monkeypatch.setattr("cinematch.catalog.time.sleep", lambda seconds: None)  # skip the backoff waits
    client = FakeClient(DETAILS, error=True)
    assert fetch_film(client, 3) is None
    assert client.calls == 4


def test_write_csv_round_trips(tmp_path):
    path = tmp_path / "movies.csv"
    write_csv([fetch_film(FakeClient(DETAILS), 329865)], path)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert [field for field in rows[0]] == COLUMNS
    assert rows[0]["title"] == "Arrival"
