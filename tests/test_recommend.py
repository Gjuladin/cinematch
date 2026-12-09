import pandas as pd

from cinematch.recommend import compare_tastes, favorites, recommend


CATALOG = pd.DataFrame([
    {"title": "Arrival", "year": 2016, "genres": "Science Fiction|Drama", "director": "Denis Villeneuve", "actors": "Amy Adams|Jeremy Renner", "overview": "A linguist meets alien visitors"},
    {"title": "Contact", "year": 1997, "genres": "Science Fiction|Drama", "director": "Robert Zemeckis", "actors": "Jodie Foster", "overview": "A scientist receives an alien signal"},
    {"title": "Prisoners", "year": 2013, "genres": "Thriller|Drama", "director": "Denis Villeneuve", "actors": "Hugh Jackman", "overview": "A father searches for his missing daughter"},
    {"title": "The Hangover", "year": 2009, "genres": "Comedy", "director": "Todd Phillips", "actors": "Bradley Cooper", "overview": "Friends have a wild bachelor party"},
])


def profile(rows):
    return pd.DataFrame(rows, columns=["title", "year", "rating", "watched", "watchlist"])


def test_recommend_ranks_similar_unseen_films_and_explains():
    user = profile([("Arrival", 2016, 5.0, True, False)])
    result = recommend(CATALOG, user)
    assert result.iloc[0].title == "Contact"
    assert "Arrival" not in result.title.tolist()
    assert result.iloc[0].reason


def test_watchlist_only_filters_unseen_and_low_ratings_do_not_help():
    user = profile([("Arrival", 2016, 5.0, True, False), ("The Hangover", 2009, 1.0, True, False), ("Contact", 1997, None, False, True)])
    result = recommend(CATALOG, user, watchlist_only=True)
    assert result.title.tolist() == ["Contact"]


def test_watchlist_keeps_imported_titles_outside_demo_catalog():
    user = profile([("Arrival", 2016, 5.0, True, False), ("Uncatalogued Film", 2020, None, False, True)])
    result = recommend(CATALOG, user, watchlist_only=True)
    assert result.title.tolist() == ["Uncatalogued Film"]
    assert "metadata" in result.iloc[0].reason.lower()


def test_empty_history_has_deterministic_fallback():
    result = recommend(CATALOG, profile([]))
    assert len(result) == 4
    assert result.score.between(0, 100).all()


def test_favorites_and_comparison_use_taste_not_only_overlap():
    first = profile([("Arrival", 2016, 5.0, True, False), ("Prisoners", 2013, 4.5, True, False)])
    second = profile([("Contact", 1997, 5.0, True, False)])
    fav = favorites(CATALOG, first)
    assert fav["directors"][0] == "Denis Villeneuve"
    comparison = compare_tastes(CATALOG, first, second)
    assert 0 < comparison["score"] <= 100
    assert comparison["shared_likes"] == []
