import pandas as pd

from cinematch.recommend import compare_tastes, explain, favorites, recommend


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


def test_a_watched_film_is_not_recommended_when_only_the_year_disagrees():
    # Letterboxd dates "Kill Bill: The Whole Bloody Affair" to 2004, TMDB to 2011. The catalog
    # holds that title once, so it is still the same film and must count as watched.
    catalog = pd.concat([CATALOG, pd.DataFrame([
        {"title": "Kill Bill: The Whole Bloody Affair", "year": 2011, "genres": "Action|Thriller",
         "director": "Quentin Tarantino", "actors": "Uma Thurman", "overview": "A bride takes revenge"},
    ])], ignore_index=True)
    user = profile([("Kill Bill: The Whole Bloody Affair", 2004, 5.0, True, False)])
    assert "Kill Bill: The Whole Bloody Affair" not in recommend(catalog, user).title.tolist()


def test_an_ambiguous_title_still_needs_its_year():
    # Two films share this title, so the year is the only thing telling them apart.
    catalog = pd.concat([CATALOG, pd.DataFrame([
        {"title": "Dune", "year": 1984, "genres": "Science Fiction", "director": "David Lynch", "actors": "Kyle MacLachlan", "overview": "A duke's son leads desert warriors"},
        {"title": "Dune", "year": 2021, "genres": "Science Fiction", "director": "Denis Villeneuve", "actors": "Timothee Chalamet", "overview": "A duke's son leads desert warriors"},
    ])], ignore_index=True)
    user = profile([("Dune", 2021, 5.0, True, False)])
    recommended = recommend(catalog, user)
    rows = recommended[recommended.title == "Dune"]
    assert rows.year.tolist() == [1984]  # the version actually watched stays filtered out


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


def test_explain_names_the_films_and_words_behind_a_score():
    catalog = pd.DataFrame([
        {"title": "Space Two", "year": 2020, "genres": "Science Fiction", "director": "Ada Vee",
         "actors": "Rex Kay", "overview": "A pilot crosses the void.", "tmdb_rating": 8.0},
        {"title": "Space One", "year": 2015, "genres": "Science Fiction", "director": "Ada Vee",
         "actors": "Rex Kay", "overview": "A pilot leaves home.", "tmdb_rating": 7.5},
        {"title": "Parlour Talk", "year": 2011, "genres": "Romance", "director": "Jo Finch",
         "actors": "Mia Doe", "overview": "A pilot discusses the weather.", "tmdb_rating": 6.0},
    ])
    profile = pd.DataFrame([
        {"title": "Space One", "year": 2015, "rating": 5.0, "watched": True, "watchlist": False},
        {"title": "Parlour Talk", "year": 2011, "rating": 1.0, "watched": True, "watchlist": False},
    ])

    result = explain(catalog, profile, "Space Two", 2020)

    assert result["pulled_toward"][0]["title"] == "Space One"
    assert result["pushed_away"][0]["title"] == "Parlour Talk"
    assert "Science Fiction" in result["shared_genres"]
    assert "Ada Vee" in result["shared_people"]
    # The words behind the score, each counted once: no term repeats another's vocabulary.
    terms = [item["term"] for item in result["features"]]
    # Person tokens are namespaced to keep them out of the overview vocabulary,
    # then turned back into words for display.
    assert terms and "Ada Vee" in terms
    assert len(terms) == len(set(terms))
    seen: set[str] = set()
    for term in terms:
        assert set(term.casefold().split()) - seen
        seen |= set(term.casefold().split())


def test_explain_returns_nothing_for_a_film_outside_the_catalog():
    catalog = pd.DataFrame([{"title": "Space One", "year": 2015, "genres": "Science Fiction",
                             "director": "Ada Vee", "actors": "Rex Kay", "overview": "A pilot.",
                             "tmdb_rating": 7.5}])
    profile = pd.DataFrame([{"title": "Space One", "year": 2015, "rating": 5.0, "watched": True, "watchlist": False}])

    assert explain(catalog, profile, "Not Here", 1999) is None
