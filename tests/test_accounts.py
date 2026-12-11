import pandas as pd
import pytest

from cinematch.accounts import create_session, load_profile, login, register, revoke_session, save_profile, session_user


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
