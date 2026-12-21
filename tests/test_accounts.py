import pandas as pd
import pytest

from cinematch.accounts import create_session, load_profile, login, register, remove_entry, revoke_session, save_profile, session_user, set_entry


def test_account_login_and_movie_profile_persist(tmp_path):
    database = tmp_path / "cinematch.sqlite3"
    user_id = register(database, "film_fan", "eight+chars")
    assert login(database, "FILM_FAN", "eight+chars") == user_id
    assert login(database, "film_fan", "wrong-password") is None
    token = create_session(database, user_id)
    assert session_user(database, token) == user_id
    revoke_session(database, token)
    assert session_user(database, token) is None

    profile = pd.DataFrame([{"title": "Arrival", "year": 2016, "rating": 4.5, "watched": True, "watchlist": False, "watched_date": ""}])
    save_profile(database, user_id, profile)
    restored = load_profile(database, user_id)
    assert restored.iloc[0].title == "Arrival"
    assert restored.iloc[0].rating == 4.5
    assert bool(restored.iloc[0].watched)


def test_registration_validates_credentials_and_unique_username(tmp_path):
    database = tmp_path / "cinematch.sqlite3"
    with pytest.raises(ValueError):
        register(database, "ab", "eight+chars")
    with pytest.raises(ValueError):
        register(database, "valid_name", "short")
    register(database, "valid_name", "eight+chars")
    with pytest.raises(ValueError, match="already registered"):
        register(database, "VALID_NAME", "eight+chars")


def _profile(*rows):
    return pd.DataFrame(list(rows), columns=["title", "year", "rating", "watched", "watchlist", "watched_date"])


def test_a_film_can_be_added_to_an_empty_watchlist():
    result = set_entry(_profile(), "Heat", 1995, watchlist=True)

    assert len(result) == 1
    assert result.iloc[0]["title"] == "Heat"
    assert bool(result.iloc[0]["watchlist"]) and not bool(result.iloc[0]["watched"])


def test_marking_a_watchlist_film_watched_takes_it_off_the_watchlist():
    profile = set_entry(_profile(), "Heat", 1995, watchlist=True)

    result = set_entry(profile, "Heat", 1995, watched=True)

    assert bool(result.iloc[0]["watched"])
    assert not bool(result.iloc[0]["watchlist"]), "Letterboxd drops a film from the watchlist once seen"


def test_rating_a_film_again_replaces_the_rating_and_adds_no_row():
    profile = set_entry(_profile(), "Heat", 1995, watched=True, rating=3.0)

    result = set_entry(profile, "Heat", 1995, rating=4.5)

    assert len(result) == 1
    assert result.iloc[0]["rating"] == 4.5
    assert bool(result.iloc[0]["watched"]), "rating a film must not disturb its other fields"


def test_a_film_is_matched_whatever_the_case_and_leaves_others_alone():
    profile = set_entry(set_entry(_profile(), "Heat", 1995, watched=True), "Drive", 2011, watchlist=True)

    result = remove_entry(profile, "hEaT", 1995)

    assert list(result["title"]) == ["Drive"]


def test_the_same_title_in_another_year_is_a_different_film():
    profile = set_entry(_profile(), "Dune", 1984, watched=True)

    result = set_entry(profile, "Dune", 2021, watchlist=True)

    assert len(result) == 2
    assert sorted(result["year"]) == [1984, 2021]


def test_an_edited_profile_survives_a_save_and_reload(tmp_path):
    path = tmp_path / "accounts.sqlite3"
    user_id = register(path, "editor", "a-long-password")

    save_profile(path, user_id, set_entry(_profile(), "Heat", 1995, watched=True, rating=4.5))
    reloaded = load_profile(path, user_id)

    assert len(reloaded) == 1
    assert reloaded.iloc[0]["rating"] == 4.5
    assert reloaded.iloc[0]["year"] == 1995
