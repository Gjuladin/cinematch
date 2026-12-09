import io
import zipfile

import pytest

from cinematch.imports import ImportErrorUser, combine_profiles, load_letterboxd


def test_zip_combines_ratings_watched_and_watchlist():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ratings.csv", "Date,Name,Year,Letterboxd URI,Rating\n2024-01-01,Arrival,2016,,4.5\n")
        archive.writestr("watched.csv", "Date,Name,Year,Letterboxd URI\n2024-02-02,Arrival,2016,\n2024-02-02,Heat,1995,\n")
        archive.writestr("watchlist.csv", "Date,Name,Year,Letterboxd URI\n2024-03-01,Her,2013,\n")
    profile = load_letterboxd(buffer.getvalue(), "export.zip")
    assert len(profile) == 3
    arrival = profile.set_index("title").loc["Arrival"]
    assert arrival.rating == 4.5
    assert bool(arrival.watched)
    assert bool(profile.set_index("title").loc["Her"].watchlist)


def test_standalone_csv_detects_rating_and_rejects_invalid():
    profile = load_letterboxd(b"Name,Year,Rating\nMoonlight,2016,5\n", "my_movies.csv")
    assert profile.iloc[0].rating == 5
    with pytest.raises(ImportErrorUser, match="rating"):
        load_letterboxd(b"Name,Year,Rating\nMoonlight,2016,8\n", "ratings.csv")


def test_bad_zip_and_missing_title_are_friendly_errors():
    with pytest.raises(ImportErrorUser):
        load_letterboxd(b"not a zip", "export.zip")
    with pytest.raises(ImportErrorUser, match="Name"):
        load_letterboxd(b"Year,Rating\n2016,4\n", "ratings.csv")


def test_separate_ratings_and_watchlist_files_merge():
    ratings = load_letterboxd(b"Name,Year,Rating\nArrival,2016,5\n", "ratings.csv")
    watchlist = load_letterboxd(b"Name,Year\nContact,1997\n", "watchlist.csv")
    merged = combine_profiles([ratings, watchlist])
    assert merged.title.tolist() == ["Arrival", "Contact"]
    assert bool(merged.iloc[1].watchlist)


def test_prefixed_watchlist_filename_is_not_watched_history():
    watchlist = load_letterboxd(b"Name,Year\nContact,1997\n", "sample_watchlist.csv")
    assert bool(watchlist.iloc[0].watchlist)
    assert not bool(watchlist.iloc[0].watched)


def test_invalid_rating_text_is_rejected():
    with pytest.raises(ImportErrorUser, match="rating"):
        load_letterboxd(b"Name,Year,Rating\nArrival,2016,excellent\n", "ratings.csv")


def test_zip_ignores_deleted_and_orphaned_activity():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ratings.csv", "Name,Year,Rating\nArrival,2016,5\n")
        archive.writestr("deleted/diary.csv", "Name,Year,Rating\nRemoved Film,2001,4\n")
        archive.writestr("orphaned/diary.csv", "Name,Year,Rating\nUnavailable Film,2002,4\n")
    result = load_letterboxd(buffer.getvalue(), "letterboxd.zip")
    assert result.title.tolist() == ["Arrival"]
