"""CineMatch Streamlit interface."""

from __future__ import annotations

import html
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from cinematch.imports import ImportErrorUser, combine_profiles, load_letterboxd
from cinematch.recommend import compare_tastes, favorites, recommend
from cinematch.tmdb import TMDBClient, TMDBError, usable_url


ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="CineMatch · Find your next favorite", page_icon="🎬", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@500;600;700&display=swap');
:root { --ink:#080b12; --panel:#151a26; --line:#303441; --cream:#f5f0e9; --muted:#b5b4bb; --gold:#e5ad69; }
html, body, [class*="css"], [data-testid="stApp"] { font-family:'DM Sans',sans-serif; }
.stApp { background: radial-gradient(ellipse 65% 55% at 70% 0%,#242332 0%,#080b12 70%); color:var(--cream); }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stSidebar"] { background:#0e121b; border-right:1px solid var(--line); }
.block-container { max-width:1440px; padding-top:2.3rem; }
h1,h2,h3 { font-family:'Playfair Display',Georgia,serif!important; letter-spacing:-.025em; }
h1 { font-size:clamp(2.7rem,5vw,5rem)!important; line-height:1.05!important; }
.eyebrow { color:var(--gold); font-size:.76rem; font-weight:700; letter-spacing:.2em; text-transform:uppercase; }
.hero { padding:2.5rem 3rem; border:1px solid #473b37; border-radius:24px; background:linear-gradient(110deg,rgba(55,39,37,.9),rgba(19,22,34,.88) 60%,rgba(19,22,34,.4)), radial-gradient(circle at 92% 0%,#9d6438,transparent 38%); margin-bottom:1.5rem; }
.hero h1 { margin:.35rem 0 .7rem; }
.hero p { color:#d8d0c8; max-width:670px; font-size:1.05rem; line-height:1.65; }
.hero strong { color:var(--gold); }
.brand { font-family:'Playfair Display',Georgia,serif; font-size:1.75rem; color:var(--cream); font-weight:700; margin-bottom:1.5rem; }
.brand span { color:var(--gold); }
.metric { border:1px solid var(--line); background:rgba(21,26,38,.76); border-radius:16px; padding:1.25rem; min-height:108px; }
.metric b { display:block; color:var(--cream); font-size:1.8rem; }
.metric span { color:var(--muted); font-size:.86rem; }
.poster-fallback { aspect-ratio:2/3; display:flex; align-items:end; padding:1.1rem; border-radius:12px; background:linear-gradient(140deg,#58463c,#24283a 55%,#121722); border:1px solid #58505a; color:#fff; font-family:'Playfair Display',Georgia,serif; font-size:1.45rem; line-height:1.15; }
.film-title { font-weight:700; font-size:1.06rem; margin:.65rem 0 .15rem; }
.film-meta { color:var(--muted); font-size:.82rem; }
.film-reason { color:var(--gold); font-size:.82rem; margin-top:.35rem; min-height:2.5rem; }
.section-note { color:var(--muted); margin-bottom:1rem; }
.taste-pill { display:inline-block; color:#f8e2c8; border:1px solid #755d47; background:#2b2526; padding:.32rem .7rem; border-radius:999px; margin:.2rem .3rem .2rem 0; font-size:.85rem; }
div.stButton > button, div.stLinkButton > a { border-radius:999px; }
div[data-baseweb="tab-list"] { gap:.55rem; border-bottom:1px solid var(--line); }
button[role="tab"] { font-weight:600; }
button:focus-visible, a:focus-visible, input:focus-visible { outline:2px solid var(--gold)!important; outline-offset:3px!important; }
@media(max-width:700px){.block-container{padding:1.2rem}.hero{padding:1.5rem}}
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


def film_card(movie: pd.Series, token: str, index: int):
    details = None
    if token:
        try:
            details = fetch_details(str(movie.title), int(movie.year), token)
        except TMDBError:
            pass
    title = safe(movie.title)
    poster = usable_url((details or {}).get("poster_url")) or usable_url(movie.get("poster_url"))
    if poster:
        st.image(poster, width="stretch", alt=f"Poster for {movie.title}")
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
    for start in range(0, len(frame), 4):
        columns = st.columns(4)
        for offset, column in enumerate(columns):
            position = start + offset
            if position < len(frame):
                with column:
                    film_card(frame.iloc[position], token, position)


def pills(items: list[str]):
    if not items:
        st.caption("Rate a few films to reveal this part of your taste.")
    else:
        st.markdown("".join(f'<span class="taste-pill">{safe(item)}</span>' for item in items), unsafe_allow_html=True)


with st.sidebar:
    st.markdown('<div class="brand">Cine<span>Match</span></div>', unsafe_allow_html=True)
    st.caption("Your taste, on the big screen.")
    st.divider()
    source = st.radio("Your movie profile", ["Sample profile", "My Letterboxd files"], help="Upload a Letterboxd export ZIP or separate CSV files.")
    uploaded = st.file_uploader("Import ZIP or CSV", type=["zip", "csv"], accept_multiple_files=True) if source == "My Letterboxd files" else []
    st.caption("Your files stay in this browser session. CineMatch does not save uploads.")
    st.divider()
    st.caption("TMDB posters, plot details, and trailers appear when a read access token is set in .env.")

try:
    profile = sample_profile() if source == "Sample profile" else profile_from_uploads(uploaded)
except ImportErrorUser as exc:
    st.error(str(exc))
    st.stop()

token = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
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

discovery, watchlist, taste, compare = st.tabs(["Discover", "Watchlist", "Your taste", "Compare tastes"])

with discovery:
    st.header("Made for your next watch")
    st.markdown('<div class="section-note">Content similarity from genres, filmmakers, cast, and plot, weighted by your ratings.</div>', unsafe_allow_html=True)
    if source == "My Letterboxd files" and profile.empty:
        st.info("Upload a Letterboxd ZIP or CSV to personalize your recommendations.")
    genre_options = sorted({part.strip() for value in movies["genres"] for part in str(value).split("|") if part.strip()})
    selected_genre = st.selectbox("Filter by genre", ["All genres"] + genre_options)
    results = recommend(movies, profile)
    if selected_genre != "All genres":
        results = results[results["genres"].str.contains(selected_genre, regex=False)]
    film_grid(results.head(12), token)

with watchlist:
    st.header("Already on your radar")
    st.markdown('<div class="section-note">Your watchlist, sorted by how closely each film matches your taste.</div>', unsafe_allow_html=True)
    show_all = st.checkbox("Show entire watchlist")
    film_grid(recommend(movies, profile, watchlist_only=True, limit=len(profile) if show_all else 24), token)

with taste:
    st.header("Your cinematic DNA")
    fav = favorites(movies, profile)
    for label, key in (("Favorite genres", "genres"), ("Favorite directors", "directors"), ("Favorite actors", "actors")):
        st.subheader(label)
        pills(fav[key])
    if not profile.empty:
        st.subheader("Your recent library")
        st.dataframe(profile[["title", "year", "rating", "watched", "watchlist"]].rename(columns={"title": "Film", "year": "Year", "rating": "Stars", "watched": "Watched", "watchlist": "Watchlist"}), hide_index=True, width="stretch")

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
st.caption("CineMatch uses TMDB data when configured and is not endorsed or certified by TMDB. Movie metadata in sample mode is curated demo data.")
