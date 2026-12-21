import pandas as pd

from cinematch.evaluate import grid_search, leave_one_out


CATALOG = pd.DataFrame([
    {"title": "Arrival", "year": 2016, "genres": "Science Fiction|Drama", "director": "Denis Villeneuve", "actors": "Amy Adams", "overview": "A linguist meets alien visitors"},
    {"title": "Contact", "year": 1997, "genres": "Science Fiction|Drama", "director": "Robert Zemeckis", "actors": "Jodie Foster", "overview": "A scientist receives an alien signal"},
    {"title": "Blade Runner 2049", "year": 2017, "genres": "Science Fiction|Drama", "director": "Denis Villeneuve", "actors": "Ryan Gosling", "overview": "A replicant hunts for a lost child"},
    {"title": "The Hangover", "year": 2009, "genres": "Comedy", "director": "Todd Phillips", "actors": "Bradley Cooper", "overview": "Friends have a wild bachelor party"},
    {"title": "Step Brothers", "year": 2008, "genres": "Comedy", "director": "Adam McKay", "actors": "Will Ferrell", "overview": "Two grown men share a bedroom"},
])


def profile(rows):
    return pd.DataFrame(rows, columns=["title", "year", "rating", "watched", "watchlist"])


SCI_FI_FAN = profile([
    ("Arrival", 2016, 5.0, True, False),
    ("Contact", 1997, 5.0, True, False),
    ("Blade Runner 2049", 2017, 4.5, True, False),
    ("The Hangover", 2009, 1.0, True, False),
])


def test_held_out_liked_film_is_ranked_above_the_comedies():
    result = leave_one_out(CATALOG, SCI_FI_FAN, k=2)
    assert result["queries"] == 3
    # Every held-out science fiction film should come back first: only comedies compete.
    assert result["ranks"] == [1, 1, 1]
    assert result["map"] == 1.0
    assert result["recall_at_k"] == 1.0
    # One relevant film per query caps precision@k at 1/k.
    assert result["precision_at_k"] == 0.5


def test_metrics_fall_when_the_signal_is_removed():
    # Strip every field the model can learn from; ranking becomes arbitrary.
    blank = CATALOG.assign(genres="", director="", actors="", overview="")
    assert leave_one_out(blank, SCI_FI_FAN, k=1)["map"] <= leave_one_out(CATALOG, SCI_FI_FAN, k=1)["map"]


def test_no_liked_films_reports_no_queries():
    result = leave_one_out(CATALOG, profile([("The Hangover", 2009, 1.0, True, False)]))
    assert result == {"queries": 0, "hits_at_k": 0, "precision_at_k": 0.0, "recall_at_k": 0.0, "map": 0.0,
                      "k": 10, "ranks": [], "coverage": 0.0, "liked": 0}


def test_liked_films_missing_from_the_catalog_are_not_counted_as_misses():
    # The model cannot rank a film the catalog does not hold, so it is excluded and reported
    # as a coverage gap instead of a failed query.
    history = profile(list(SCI_FI_FAN.itertuples(index=False, name=None)) + [("Some Obscure Short", 1999, 5.0, True, False)])
    result = leave_one_out(CATALOG, history, k=2)
    assert result["liked"] == 4 and result["queries"] == 3
    assert result["coverage"] == 0.75
    assert result["map"] == 1.0  # unchanged by the missing film


def test_grid_search_returns_every_candidate_best_first():
    grid = [(4, 3, 2), (1, 0, 0), (0, 1, 0)]
    scored = grid_search(CATALOG, SCI_FI_FAN, grid, k=2)
    assert len(scored) == len(grid)
    assert [weights for weights, _ in scored] and sorted(scored, key=lambda pair: -pair[1]) == scored
