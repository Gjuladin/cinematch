"""Read Letterboxd account exports without persisting uploaded files."""

from __future__ import annotations

import io
import zipfile
from pathlib import PurePosixPath

import pandas as pd


class ImportErrorUser(ValueError):
    """A readable message for a malformed or unsupported export."""


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
SUPPORTED = {"ratings.csv", "watched.csv", "watchlist.csv", "diary.csv"}
COLUMNS = ["title", "year", "rating", "watched", "watchlist", "watched_date"]


def _read_csv(data: bytes, filename: str) -> pd.DataFrame:
    try:
        frame = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False)
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise ImportErrorUser(f"Could not read {filename} as a CSV file.") from exc
    frame.columns = frame.columns.str.strip().str.lower()
    if "name" not in frame.columns:
        raise ImportErrorUser(f"{filename} needs a Name column.")
    name = PurePosixPath(filename).name.lower()
    if name not in SUPPORTED:
        name = "watchlist.csv" if "watchlist" in name or "watchlist" in frame.columns else "ratings.csv" if "rating" in frame.columns else "watched.csv"
    result = pd.DataFrame()
    result["title"] = frame["name"].astype(str).str.strip()
    if result["title"].eq("").any():
        raise ImportErrorUser(f"{filename} contains a film without a Name.")
    years = frame.get("year", pd.Series([""] * len(frame)))
    result["year"] = pd.to_numeric(years, errors="coerce").astype("Int64")
    ratings = frame.get("rating", pd.Series([""] * len(frame))).astype(str).str.strip()
    result["rating"] = pd.to_numeric(ratings, errors="coerce")
    if (ratings.ne("") & result["rating"].isna()).any():
        raise ImportErrorUser("A rating must be a number between 0.5 and 5 stars.")
    if ((result["rating"].notna()) & (~result["rating"].between(0.5, 5))).any():
        raise ImportErrorUser("A rating must be between 0.5 and 5 stars.")
    result["watched"] = name != "watchlist.csv"
    result["watchlist"] = name == "watchlist.csv"
    result["watched_date"] = frame.get("date", pd.Series([""] * len(frame))).astype(str)
    return result[COLUMNS]


def load_letterboxd(data: bytes, filename: str) -> pd.DataFrame:
    """Normalize a Letterboxd ZIP or CSV into one row per film."""
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise ImportErrorUser("Upload a nonempty file smaller than 20 MB.")
    if filename.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                members = [
                    member for member in archive.infolist()
                    if PurePosixPath(member.filename).name.lower() in SUPPORTED
                    and len(PurePosixPath(member.filename).parts) <= 2
                    and not any(part.lower() in {"deleted", "orphaned"} for part in PurePosixPath(member.filename).parts[:-1])
                ]
                if not members:
                    raise ImportErrorUser("The ZIP needs ratings.csv, watched.csv, diary.csv or watchlist.csv.")
                if sum(member.file_size for member in members) > MAX_UNCOMPRESSED_BYTES:
                    raise ImportErrorUser("The ZIP expands beyond the 50 MB limit.")
                frames = [_read_csv(archive.read(member), member.filename) for member in members]
        except (zipfile.BadZipFile, RuntimeError) as exc:
            raise ImportErrorUser("This is not a readable Letterboxd ZIP export.") from exc
    elif filename.lower().endswith(".csv"):
        frames = [_read_csv(data, filename)]
    else:
        raise ImportErrorUser("Upload a .zip or .csv file.")
    return combine_profiles(frames)


def combine_profiles(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Merge separately uploaded ratings, watched and watchlist CSVs."""
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    combined = pd.concat(frames, ignore_index=True)
    combined["film_key"] = combined["title"].str.casefold() + "|" + combined["year"].astype(str)
    combined = combined.groupby("film_key", sort=False, as_index=False).agg(
        title=("title", "first"), year=("year", "first"), rating=("rating", "max"),
        watched=("watched", "max"), watchlist=("watchlist", "max"), watched_date=("watched_date", "max"),
    )
    combined["watchlist"] = combined["watchlist"] & ~combined["watched"]
    return combined[COLUMNS]
