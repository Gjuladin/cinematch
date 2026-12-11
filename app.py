"""CineMatch Streamlit interface."""

from __future__ import annotations

import html
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from cinematch.accounts import default_db_path, load_profile, login, register, save_profile
from cinematch.imports import ImportErrorUser, combine_profiles, load_letterboxd
from cinematch.posters import find_poster, find_posters
from cinematch.recommend import compare_tastes, favorites, recommend
from cinematch.tmdb import TMDBClient, TMDBError, usable_url


ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="CineMatch · Find your next favorite", page_icon="🎬", layout="wide")

CSS = """
<style>
:root { --surface:#14181c; --panel:#1b2229; --line:#37414b; --text:#eef2f4; --muted:#aab5be; --green:#00d889; --orange:#ff9b54; --blue:#42c4ef; }
html, body, [class*="css"], [data-testid="stApp"] { font-family:Arial,Helvetica,sans-serif; }
.stApp { background:var(--surface); color:var(--text); }
[data-testid="stHeader"] { background:#14181ce8; }
[data-testid="stSidebar"] { background:var(--panel); border-right:1px solid var(--line); }
.block-container { max-width:1320px; padding-top:1.8rem; }
h1,h2,h3 { font-family:Arial,Helvetica,sans-serif!important; letter-spacing:-.035em; }
h1 { font-size:clamp(2.1rem,4vw,3.45rem)!important; line-height:1.1!important; }
h2 { font-size:1.65rem!important; }
.eyebrow { color:var(--green); font-size:.71rem; font-weight:800; letter-spacing:.17em; text-transform:uppercase; }
.hero { padding:1.7rem 2rem; border:1px solid #3d4a52; border-radius:10px; background:linear-gradient(115deg,#26323c,#1b252d 60%,#18362f); margin-bottom:1.1rem; }
.hero h1 { margin:.35rem 0 .55rem; }
.hero p { color:#c5d0d7; max-width:720px; font-size:.96rem; line-height:1.55; margin:0; }
.hero strong { color:var(--orange); }
.brand-logo { max-width:255px; margin:.1rem 0 .35rem; }
.brand-logo svg { display:block; width:100%; height:auto; }
.metric { border-bottom:2px solid var(--line); padding:.6rem .15rem .8rem; min-height:74px; }
.metric b { display:block; color:var(--text); font-size:1.55rem; }
.metric span { color:var(--muted); font-size:.79rem; }
.poster-fallback { aspect-ratio:2/3; display:flex; align-items:end; padding:.75rem; border-radius:4px; background:linear-gradient(145deg,#435360,#222e37 58%,#172026); border:1px solid var(--line); color:#fff; font-size:1.1rem; line-height:1.2; }
div[data-testid="stImage"] { aspect-ratio:2/3; overflow:hidden; border-radius:4px; background:#26313b; border:1px solid #44505a; transition:border-color .18s ease,transform .18s ease; }
div[data-testid="stImage"]:hover { border-color:var(--green); transform:translateY(-3px); }
div[data-testid="stImage"] [data-testid="stImageContainer"], div[data-testid="stImage"] [data-testid="stImageLink"] { display:block; width:100%; height:100%; }
div[data-testid="stImage"] img { width:100%!important; height:100%!important; object-fit:cover; }
.film-title { font-weight:700; font-size:.94rem; margin:.42rem 0 .12rem; line-height:1.3; }
.film-meta { color:var(--muted); font-size:.76rem; line-height:1.35; }
.film-reason { color:var(--green); font-size:.76rem; margin-top:.28rem; line-height:1.35; }
.section-note { color:var(--muted); margin-bottom:.7rem; font-size:.91rem; }
.taste-pill { display:inline-block; color:#d9f8e9; border:1px solid #267b5c; background:#193b31; padding:.32rem .66rem; border-radius:4px; margin:.2rem .3rem .2rem 0; font-size:.82rem; }
div.stButton > button, div.stLinkButton > a { border-radius:4px; }
div[data-baseweb="tab-list"] { gap:.4rem; border-bottom:1px solid var(--line); }
button[role="tab"] { font-weight:700; text-transform:uppercase; letter-spacing:.06em; font-size:.78rem; }
button[role="tab"][aria-selected="true"] { color:var(--green)!important; }
button:focus-visible, a:focus-visible, input:focus-visible { outline:2px solid var(--blue)!important; outline-offset:3px!important; }
@media(max-width:700px){.block-container{padding:1rem}.hero{padding:1.2rem}.brand-logo{max-width:210px}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def catalog() -> pd.DataFrame:
    return pd.read_csv(ROOT / "data" / "movies.csv").fillna("")


@st.cache_data(show_spinner=False)
def sample_profile(friend: bool = False) -> pd.DataFrame:
    files = ["sample_friend_ratings.csv"] if friend else ["sample_ratings.csv", "sample_watchlist.csv"]
    return combine_profiles([load_letterboxd((ROOT / "data" / name).read_bytes(), name) for name in files])


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_details(title: str, year: int, token: str) -> dict | None:
    return TMDBClient(token).search_movie(title, year)


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_poster(title: str, year: int) -> dict | None:
    return find_poster(title, year)


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_posters(movies: tuple[tuple[str, int], ...]) -> dict:
    return find_posters(list(movies))


def profile_from_uploads(files) -> pd.DataFrame:
    return combine_profiles([load_letterboxd(file.getvalue(), file.name) for file in files])


def enrich_history(movies: pd.DataFrame, profile: pd.DataFrame, token: str) -> pd.DataFrame:
    if not token or profile.empty:
        return movies
    known = {(str(row.title).casefold(), int(row.year)) for row in movies.itertuples()}
    additions = []
    for row in profile.itertuples():
        if pd.isna(row.year) or (str(row.title).casefold(), int(row.year)) in known:
            continue
        if not (bool(row.watched) or pd.notna(row.rating)):
            continue
        details = fetch_details(str(row.title), int(row.year), token)
        if details:
            additions.append(details)
            known.add((str(row.title).casefold(), int(row.year)))
        if len(additions) >= 30:
            break
    return pd.concat([movies, pd.DataFrame(additions)], ignore_index=True) if additions else movies


def safe(value) -> str:
    return html.escape(str(value or ""))


def film_card(movie: pd.Series, token: str, index: int, fallback_posters: dict):
    details = None
    if token:
        try:
            details = fetch_details(str(movie.title), int(movie.year), token)
        except TMDBError:
            pass
    title = safe(movie.title)
    poster = usable_url((details or {}).get("poster_url")) or usable_url(movie.get("poster_url"))
    wikipedia = None
    if not poster:
        wikipedia = fallback_posters.get((str(movie.title), int(movie.year)))
        if wikipedia is None and token:
            wikipedia = fetch_poster(str(movie.title), int(movie.year))
    poster = poster or (wikipedia or {}).get("url")
    if poster:
        st.image(poster, width="stretch", alt=f"Poster for {movie.title}", link=(wikipedia or {}).get("article_url"))
        if wikipedia:
            st.caption("Image via Wikipedia")
    else:
        st.markdown(f'<div class="poster-fallback">{title}</div>', unsafe_allow_html=True)
    genres = movie.genres or (details or {}).get("genres", "")
    has_metadata = bool(genres or movie.director or movie.actors or movie.overview or (details or {}).get("overview"))
    meta = [str(int(movie.year))] if int(movie.year) else []
    if genres:
        meta.append(str(genres).replace("|", " / "))
    meta.append(f"{movie.score:.0f}% match" if has_metadata else "Metadata needed")
    st.markdown(f'<div class="film-title">{title}</div><div class="film-meta">{safe(" · ".join(meta))}</div><div class="film-reason">{safe(movie.reason)}</div>', unsafe_allow_html=True)
    overview = (details or {}).get("overview") or movie.overview
    with st.expander("About this film"):
        st.write(overview or "No description in the local catalog. Add a TMDB token for live details.")
        if movie.director or movie.actors:
            st.caption(f"Directed by {str(movie.director).replace('|', ', ')} · Featuring {str(movie.actors).replace('|', ', ')}")
        trailer = usable_url((details or {}).get("trailer_url")) or usable_url(movie.get("trailer_url"))
        if trailer:
            st.link_button("Watch trailer ↗", trailer, key=f"trailer-{index}")
        elif not token:
            st.caption("Add a TMDB token to see trailers and official posters.")


def film_grid(frame: pd.DataFrame, token: str):
    if frame.empty:
        st.info("No films here yet. Import your watchlist or broaden the filters.")
        return
    fallback_posters = fetch_posters(tuple((str(movie.title), int(movie.year)) for movie in frame.itertuples())) if not token else {}
    for start in range(0, len(frame), 4):
        columns = st.columns(4)
        for offset, column in enumerate(columns):
            position = start + offset
            if position < len(frame):
                with column:
                    film_card(frame.iloc[position], token, position, fallback_posters)


def pills(items: list[str]):
    if not items:
        st.caption("Rate a few films to reveal this part of your taste.")
    else:
        st.markdown("".join(f'<span class="taste-pill">{safe(item)}</span>' for item in items), unsafe_allow_html=True)


token = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
db_path = default_db_path()

if "user_id" not in st.session_state:
    st.markdown(f'<div class="brand-logo">{(ROOT / "assets" / "logo.svg").read_text()}</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero"><div class="eyebrow">Your personal film journal</div><h1>Your movies, remembered.</h1><p>Sign in to keep your Letterboxd history and watchlist on this device.</p></div>', unsafe_allow_html=True)
    signin, signup = st.tabs(["Sign in", "Create account"])
    with signin:
        with st.form("login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            user_id = login(db_path, username, password)
            if user_id:
                st.session_state.user_id, st.session_state.username = user_id, username.strip()
                st.rerun()
            st.error("Username or password is incorrect.")
    with signup:
        with st.form("register"):
            new_username = st.text_input("Choose a username")
            new_password = st.text_input("Choose a password", type="password")
            submitted = st.form_submit_button("Create account")
        if submitted:
            try:
                st.session_state.user_id = register(db_path, new_username, new_password)
                st.session_state.username = new_username.strip()
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    st.caption("Accounts and movie data are stored in a local SQLite file on this device.")
    st.stop()

with st.sidebar:
    st.markdown(f'<div class="brand-logo">{(ROOT / "assets" / "logo.svg").read_text()}</div>', unsafe_allow_html=True)
    st.caption("Your personal movie taste model.")
    st.divider()
    st.caption("TMDB connected · Official posters and trailers enabled" if token else "Artwork via Wikipedia · Add a TMDB token for official posters and trailers")
    st.caption(f"Signed in as **{safe(st.session_state.username)}**")
    if st.button("Sign out"):
        st.session_state.pop("user_id", None)
        st.session_state.pop("username", None)
        st.rerun()
    saved_profile = load_profile(db_path, st.session_state.user_id)
    source = st.radio("Your movie profile", ["My saved movies", "Import Letterboxd files", "Sample profile"])
    uploaded = st.file_uploader("Import ZIP or CSV", type=["zip", "csv"], accept_multiple_files=True) if source == "Import Letterboxd files" else []
    if source == "Import Letterboxd files":
        st.caption("Your export is processed locally and saved to your account.")
    if source == "Import Letterboxd files" and uploaded:
        saved_profile = profile_from_uploads(uploaded)
        save_profile(db_path, st.session_state.user_id, saved_profile)
        st.success(f"Saved {len(saved_profile)} films to your account.")

try:
    profile = sample_profile() if source == "Sample profile" else saved_profile
except ImportErrorUser as exc:
    st.error(str(exc))
    st.stop()

movies = catalog()
try:
    movies = enrich_history(movies, profile, token)
except TMDBError as exc:
    st.warning(str(exc))

watched_count = int((profile["watched"].astype(bool) | profile["rating"].notna()).sum()) if not profile.empty else 0
watchlist_count = int(profile["watchlist"].astype(bool).sum()) if not profile.empty else 0
st.markdown('<div class="hero"><div class="eyebrow">A better movie night starts here</div><h1>Find your next <strong>favorite.</strong></h1><p>Recommendations shaped by the films you loved, the ones you didn’t, and everything still on your watchlist.</p></div>', unsafe_allow_html=True)
metrics = st.columns(3)
for column, value, label in zip(metrics, [watched_count, watchlist_count, len(movies)], ["Films in your history", "On your watchlist", "Films to explore"]):
    with column:
        st.markdown(f'<div class="metric"><b>{value}</b><span>{label}</span></div>', unsafe_allow_html=True)

discovery, watchlist, taste, compare = st.tabs(["Discover", "Watchlist", "Your taste", "Compare tastes"], on_change="rerun")

if discovery.open:
    with discovery:
        st.header("Your movie taste model")
        st.markdown('<div class="section-note">TF-IDF turns each film’s genres, director, cast, and plot into weighted features. Cosine similarity compares those features with your rating-weighted taste profile. High ratings pull matches closer; low ratings push them away.</div>', unsafe_allow_html=True)
        if source == "Import Letterboxd files" and profile.empty:
            st.info("Import your Letterboxd export from the sidebar to train your personal recommendations.")
        rated_count = int(profile["rating"].notna().sum()) if not profile.empty else 0
        watched_unrated = int((profile["watched"].astype(bool) & profile["rating"].isna()).sum()) if not profile.empty else 0
        learned = st.columns(3)
        for column, value, label in zip(learned, [rated_count, watched_unrated, len(movies)], ["Rated films shaping your taste", "Watched films adding context", "Candidate films in this model"]):
            with column:
                st.markdown(f'<div class="metric"><b>{value}</b><span>{label}</span></div>', unsafe_allow_html=True)
        genre_options = sorted({part.strip() for value in movies["genres"] for part in str(value).split("|") if part.strip()})
        selected_genre = st.selectbox("Filter by genre", ["All genres"] + genre_options)
        results = recommend(movies, profile)
        if selected_genre != "All genres":
            results = results[results["genres"].str.contains(selected_genre, regex=False)]
        film_grid(results.head(12), token)

if watchlist.open:
    with watchlist:
        st.header("Already on your radar")
        st.markdown('<div class="section-note">Your watchlist, sorted by how closely each film matches your taste.</div>', unsafe_allow_html=True)
        show_all = st.checkbox("Show entire watchlist")
        film_grid(recommend(movies, profile, watchlist_only=True, limit=len(profile) if show_all else 24), token)

if taste.open:
    with taste:
        st.header("Your cinematic DNA")
        fav = favorites(movies, profile)
        for label, key in (("Favorite genres", "genres"), ("Favorite directors", "directors"), ("Favorite actors", "actors")):
            st.subheader(label)
            pills(fav[key])
        if not profile.empty:
            st.subheader("Your recent library")
            st.dataframe(profile[["title", "year", "rating", "watched", "watchlist"]].rename(columns={"title": "Film", "year": "Year", "rating": "Stars", "watched": "Watched", "watchlist": "Watchlist"}), hide_index=True, width="stretch")

if compare.open:
    with compare:
        st.header("Two tastes, one screen")
        st.markdown('<div class="section-note">Compare your movie preferences with a friend’s Letterboxd export.</div>', unsafe_allow_html=True)
        second_source = st.radio("Second profile", ["Sample friend", "Upload friend’s files"], horizontal=True)
        second_uploads = st.file_uploader("Friend’s ZIP or CSV", type=["zip", "csv"], accept_multiple_files=True, key="friend-upload") if second_source == "Upload friend’s files" else []
        try:
            other = sample_profile(friend=True) if second_source == "Sample friend" else profile_from_uploads(second_uploads)
        except ImportErrorUser as exc:
            st.error(str(exc))
            other = pd.DataFrame()
        if profile.empty or other.empty:
            st.info("Add films to both profiles to compare your tastes.")
        else:
            comparison = compare_tastes(movies, profile, other)
            st.metric("Taste match", f"{comparison['score']}%")
            st.caption("Cosine similarity of your liked and disliked movie features; 100% means very similar taste.")
            st.subheader("Films you both loved")
            if comparison["shared_likes"]:
                pills(comparison["shared_likes"])
            else:
                st.caption("No shared 4+ star films in the current catalog yet.")
            left, right = st.columns(2)
            with left:
                st.subheader("Your top genres")
                pills(comparison["first_favorites"]["genres"])
            with right:
                st.subheader("Their top genres")
                pills(comparison["second_favorites"]["genres"])

st.divider()
st.caption("Artwork via Wikipedia when TMDB is not configured. CineMatch uses TMDB data when configured and is not endorsed or certified by TMDB.")
