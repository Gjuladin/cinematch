"""Local SQLite accounts and saved movie profiles."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

PROFILE_COLUMNS = ["title", "year", "rating", "watched", "watchlist", "watched_date"]
ITERATIONS = 310_000


def _connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, salt BLOB NOT NULL, password_hash BLOB NOT NULL, profile_json TEXT NOT NULL DEFAULT '[]')")
    db.execute("CREATE TABLE IF NOT EXISTS login_sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires_at TEXT NOT NULL)")
    return db


def register(path: str | Path, username: str, password: str) -> int:
    username = username.strip()
    if len(username) < 3 or len(username) > 32 or not username.replace("_", "").isalnum():
        raise ValueError("Use 3–32 letters, numbers or underscores for your username.")
    if len(password) < 8:
        raise ValueError("Choose a password with at least 8 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    try:
        with _connect(path) as db:
            cursor = db.execute("INSERT INTO users(username,salt,password_hash) VALUES(?,?,?)", (username, salt, digest))
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise ValueError("That username is already registered.") from exc


def login(path: str | Path, username: str, password: str) -> int | None:
    with _connect(path) as db:
        row = db.execute("SELECT id,salt,password_hash FROM users WHERE username=?", (username.strip(),)).fetchone()
    if row is None:
        return None
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), row[1], ITERATIONS)
    return int(row[0]) if hmac.compare_digest(candidate, row[2]) else None


def create_session(path: str | Path, user_id: int) -> str:
    """Create a month-long opaque session; only its hash is stored in SQLite."""
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    with _connect(path) as db:
        db.execute("INSERT INTO login_sessions(token_hash,user_id,expires_at) VALUES(?,?,?)", (token_hash, user_id, expires))
    return token


def session_user(path: str | Path, token: str | None) -> int | None:
    if not token or len(token) > 128:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    with _connect(path) as db:
        row = db.execute("SELECT user_id,expires_at FROM login_sessions WHERE token_hash=?", (token_hash,)).fetchone()
        if row and row[1] <= now:
            db.execute("DELETE FROM login_sessions WHERE token_hash=?", (token_hash,))
            return None
    return int(row[0]) if row else None


def username_for_user(path: str | Path, user_id: int) -> str | None:
    with _connect(path) as db:
        row = db.execute("SELECT username FROM users WHERE id=?", (user_id,)).fetchone()
    return str(row[0]) if row else None


def revoke_session(path: str | Path, token: str | None) -> None:
    if token:
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with _connect(path) as db:
            db.execute("DELETE FROM login_sessions WHERE token_hash=?", (token_hash,))


def load_profile(path: str | Path, user_id: int) -> pd.DataFrame:
    with _connect(path) as db:
        row = db.execute("SELECT profile_json FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        return pd.DataFrame(columns=PROFILE_COLUMNS)
    return pd.DataFrame(json.loads(row[0]), columns=PROFILE_COLUMNS)


def save_profile(path: str | Path, user_id: int, profile: pd.DataFrame) -> None:
    payload = profile[PROFILE_COLUMNS].astype(object).where(pd.notna(profile[PROFILE_COLUMNS]), None).to_dict(orient="records")
    with _connect(path) as db:
        db.execute("UPDATE users SET profile_json=? WHERE id=?", (json.dumps(payload), user_id))


def _same_film(profile: pd.DataFrame, title: str, year) -> pd.Series:
    years = pd.to_numeric(profile["year"], errors="coerce")
    return (profile["title"].astype(str).str.casefold().str.strip() == str(title).casefold().strip()) & (years == float(year))


def set_entry(profile: pd.DataFrame, title: str, year, *, rating=None, watched=None,
              watchlist=None) -> pd.DataFrame:
    """Add or update one film in a profile, returning a new profile.

    Only the arguments given are changed, so rating a film the user already watched does not
    disturb its other fields. A film marked watched leaves the watchlist, which is how
    Letterboxd treats it.
    """
    result = profile.copy() if not profile.empty else pd.DataFrame(columns=PROFILE_COLUMNS)
    matches = _same_film(result, title, year) if not result.empty else pd.Series(dtype=bool)
    if not matches.any():
        row = {"title": str(title).strip(), "year": int(year), "rating": None,
               "watched": False, "watchlist": False, "watched_date": ""}
        result = pd.concat([result, pd.DataFrame([row], columns=PROFILE_COLUMNS)], ignore_index=True)
        matches = _same_film(result, title, year)
    if rating is not None:
        result.loc[matches, "rating"] = float(rating)
    if watched is not None:
        result.loc[matches, "watched"] = bool(watched)
    if watchlist is not None:
        result.loc[matches, "watchlist"] = bool(watchlist)
    if result.loc[matches, "watched"].any():
        result.loc[matches, "watchlist"] = False
    return result[PROFILE_COLUMNS].reset_index(drop=True)


def remove_entry(profile: pd.DataFrame, title: str, year) -> pd.DataFrame:
    """Drop one film from a profile entirely."""
    if profile.empty:
        return profile
    return profile[~_same_film(profile, title, year)][PROFILE_COLUMNS].reset_index(drop=True)


def default_db_path() -> Path:
    configured = os.getenv("CINEMATCH_DB_PATH")
    return Path(configured) if configured else Path(__file__).resolve().parents[1] / "data" / "cinematch.sqlite3"
