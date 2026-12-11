"""CineMatch Streamlit interface."""

from __future__ import annotations

import html
import os
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st
import extra_streamlit_components as stx
from dotenv import load_dotenv

from cinematch.accounts import create_session, default_db_path, load_profile, login, register, revoke_session, save_profile, session_user, username_for_user
from cinematch.imports import ImportErrorUser, combine_profiles, load_letterboxd
from cinematch.posters import find_poster, find_posters
from cinematch.recommend import compare_tastes, favorites, profile_signals, recommend
from cinematch.tmdb import TMDBClient, TMDBError, usable_url


ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="CineMatch · Find your next favorite", page_icon="🎬", layout="wide")

CSS = """
<style>
:root { --surface:#171819; --panel:#202122; --line:#3a3b3c; --text:#f1eee8; --muted:#aaa8a2; --accent:#db7951; }
html, body, [class*="css"], [data-testid="stApp"] { font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
.stApp { background:var(--surface); color:var(--text); }
[data-testid="stHeader"] { background:var(--surface); }
[data-testid="stSidebar"] { background:var(--panel); border-right:1px solid var(--line); }
.block-container { max-width:1280px; padding-top:1.6rem; }
h1,h2,h3 { font-family:Georgia,"Times New Roman",serif!important; letter-spacing:-.025em; font-weight:500!important; }
h1 { font-size:clamp(2rem,3.6vw,3.1rem)!important; line-height:1.12!important; }
h2 { font-size:1.55rem!important; }
.eyebrow { color:var(--accent); font-size:.68rem; font-weight:700; letter-spacing:.14em; text-transform:uppercase; }
.hero { padding:1.45rem 1.7rem; border:1px solid var(--line); border-radius:3px; background:#202122; margin-bottom:1.1rem; }
.hero h1 { margin:.35rem 0 .55rem; }
.hero p { color:#c3c0ba; max-width:720px; font-size:.94rem; line-height:1.55; margin:0; }
.hero strong { color:var(--accent); }
.brand-logo { max-width:225px; height:46px; margin:.2rem 0 .5rem; overflow:visible; }
.brand-logo svg { width:100%; height:100%; }
div[data-testid="stMarkdownContainer"]:has(.brand-logo) p { margin:0; line-height:0; }
.auth-intro { padding:2.6rem 1.2rem 1rem 0; }
.auth-intro h1 { color:var(--text)!important; font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important; font-size:clamp(2.4rem,4.5vw,4.5rem)!important; line-height:1.02!important; font-weight:750!important; max-width:680px; margin:.8rem 0 1rem; }
.auth-intro h1 span { color:var(--accent); }
.auth-intro p { color:#c3c0ba; font-size:1.05rem; line-height:1.65; max-width:580px; }
.auth-posters { display:flex; gap:12px; max-width:620px; margin-top:2rem; align-items:flex-start; }
.auth-posters img { display:block; width:24%; aspect-ratio:2/3; object-fit:cover; border:1px solid #4a4845; border-radius:2px; }
.auth-posters img:nth-child(2),.auth-posters img:nth-child(4) { margin-top:18px; }
.auth-model { border-top:1px solid var(--line); margin-top:1.4rem; padding-top:.9rem; color:var(--muted); font-size:.82rem; letter-spacing:.02em; }
.auth-panel { margin-top:2.7rem; }
.auth-panel [data-testid="stForm"] { border:0; padding:0; }
.auth-foot { color:var(--muted); font-size:.8rem; margin-top:1rem; }
.metric { border-bottom:2px solid var(--line); padding:.6rem .15rem .8rem; min-height:74px; }
.metric b { display:block; color:var(--text); font-size:1.55rem; }
.metric span { color:var(--muted); font-size:.79rem; }
.poster-fallback { aspect-ratio:2/3; display:flex; align-items:end; padding:.75rem; border-radius:2px; background:#292a2b; border:1px solid var(--line); color:#fff; font-family:Georgia,serif; font-size:1.1rem; line-height:1.2; }
div[data-testid="stImage"] { aspect-ratio:2/3; overflow:hidden; border-radius:2px; background:#292a2b; border:1px solid #444; }
div[data-testid="stImage"] [data-testid="stImageContainer"], div[data-testid="stImage"] [data-testid="stImageLink"] { display:block; width:100%; height:100%; }
div[data-testid="stImage"] img { width:100%!important; height:100%!important; object-fit:cover; }
.film-title { font-weight:700; font-size:.94rem; margin:.42rem 0 .12rem; line-height:1.3; }
.film-meta { color:var(--muted); font-size:.76rem; line-height:1.35; }
.film-reason { color:var(--accent); font-size:.76rem; margin-top:.28rem; line-height:1.35; }
.section-note { color:var(--muted); margin-bottom:.7rem; font-size:.91rem; }
.taste-pill { display:inline-block; color:#e9e5dc; border:1px solid #55504a; background:#292827; padding:.32rem .66rem; border-radius:2px; margin:.2rem .3rem .2rem 0; font-size:.82rem; }
div.stButton > button, div.stLinkButton > a { border-radius:4px; }
div.stButton > button[kind="primary"] { background:var(--accent); border:1px solid var(--accent); color:#171819; font-weight:750; min-height:3rem; }
div[data-baseweb="tab-list"] { gap:.4rem; border-bottom:1px solid var(--line); }
button[role="tab"] { font-weight:700; text-transform:uppercase; letter-spacing:.06em; font-size:.78rem; }
button[role="tab"][aria-selected="true"] { color:var(--accent)!important; }
button:focus-visible, a:focus-visible, input:focus-visible { outline:2px solid var(--accent)!important; outline-offset:3px!important; }
@media(max-width:700px){.block-container{padding:1rem}.hero{padding:1.2rem}.brand-logo{max-width:210px}.auth-intro{padding:.7rem 0 0}.auth-intro h1{font-size:2.5rem!important}.auth-posters{margin-top:1rem}.auth-panel{margin-top:1rem}}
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


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_tmdb_candidates(genre: str | None, token: str) -> pd.DataFrame:
    return pd.DataFrame(TMDBClient(token).discover_movies(genre=genre, pages=2))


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
cookie_manager = stx.CookieManager(key="cinematch-auth-cookie")
session_token = st.context.cookies.get("cinematch_session") or cookie_manager.get("cinematch_session")
if "user_id" not in st.session_state:
    st.session_state.user_id = session_user(db_path, session_token)
    if st.session_state.user_id:
        st.session_state.username = username_for_user(db_path, st.session_state.user_id)

if not st.session_state.user_id:
    st.markdown(f'<div class="brand-logo">{(ROOT / "assets" / "logo.svg").read_text()}</div>', unsafe_allow_html=True)
    intro, auth = st.columns([1.35, .85], gap="large")
    with intro:
        st.markdown('''<div class="auth-intro"><div class="eyebrow">CINEMATCH · PERSONAL FILM DISCOVERY</div><h1>Every film you love <span>teaches us</span> what to watch next.</h1><p>A recommendation engine shaped by your Letterboxd ratings, viewing history, and watchlist.</p><div class="auth-posters"><img src="https://image.tmdb.org/t/p/w500/pEzNVQfdzYDzVK0XqxERIw2x2se.jpg" alt="Arrival movie poster"><img src="https://image.tmdb.org/t/p/w500/7IiTTgloJzvGI1TAYymCfbfl3vT.jpg" alt="Parasite movie poster"><img src="https://image.tmdb.org/t/p/w500/eWdyYQreja6JGCzqHWXpWHDrrPo.jpg" alt="The Grand Budapest Hotel movie poster"><img src="https://image.tmdb.org/t/p/w500/gajva2L0rPYkEWjzgFlBXCAVBE5.jpg" alt="Blade Runner 2049 movie poster"></div><div class="auth-model">TF–IDF FEATURES&nbsp;&nbsp; · &nbsp;&nbsp;RATING-WEIGHTED TASTE&nbsp;&nbsp; · &nbsp;&nbsp;COSINE SIMILARITY</div></div>''', unsafe_allow_html=True)
    with auth:
        with st.container(border=True):
            st.markdown('<div class="eyebrow">YOUR FILM JOURNAL</div>', unsafe_allow_html=True)
            signin, signup = st.tabs(["Sign in", "Register"])
            with signin:
                with st.form("login"):
                    username = st.text_input("Username")
                    password = st.text_input("Password", type="password")
                    remember = st.checkbox("Keep me signed in on this device", value=True)
                    submitted = st.form_submit_button("Sign in", use_container_width=True)
                if submitted:
                    user_id = login(db_path, username, password)
                    if user_id:
                        st.session_state.user_id, st.session_state.username = user_id, username.strip()
                        if remember:
                            session_token = create_session(db_path, user_id)
                            cookie_manager.set("cinematch_session", session_token, expires_at=datetime.now() + timedelta(days=30), max_age=60 * 60 * 24 * 30, same_site="lax", key="set-login-cookie")
                            # CookieManager writes in the browser asynchronously; allow it to finish before rerun.
                            time.sleep(0.2)
                        st.rerun()
                    st.error("Username or password is incorrect.")
            with signup:
                with st.form("register"):
                    new_username = st.text_input("Choose a username")
                    new_password = st.text_input("Choose a password", type="password")
                    submitted = st.form_submit_button("Create account", use_container_width=True)
                if submitted:
                    try:
                        st.session_state.user_id = register(db_path, new_username, new_password)
                        st.session_state.username = new_username.strip()
                        session_token = create_session(db_path, st.session_state.user_id)
                        cookie_manager.set("cinematch_session", session_token, expires_at=datetime.now() + timedelta(days=30), max_age=60 * 60 * 24 * 30, same_site="lax", key="set-register-cookie")
                        time.sleep(0.2)
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
            st.markdown('<div class="auth-foot">Your account and imported films stay in a local database on this device.</div>', unsafe_allow_html=True)
    st.stop()

with st.sidebar:
    st.markdown(f'<div class="brand-logo">{(ROOT / "assets" / "logo.svg").read_text()}</div>', unsafe_allow_html=True)
    st.caption("Your personal movie taste model.")
    st.divider()
    st.caption("TMDB connected · Official posters and trailers enabled" if token else "Artwork via Wikipedia · Add a TMDB token for official posters and trailers")
    st.caption(f"Signed in as **{safe(st.session_state.username)}**")
    if st.button("Sign out"):
        revoke_session(db_path, session_token)
        cookie_manager.delete("cinematch_session", key="delete-login-cookie")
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

discovery, watchlist, library, compare = st.tabs(["Discover", "Watchlist", "My movies", "Compare tastes"], on_change="rerun")

if discovery.open:
    with discovery:
        st.header("Your movie taste model")
        st.markdown('<div class="section-note">Your Letterboxd ratings shape your taste profile. CineMatch scores a broad TMDB movie pool against it with TF-IDF and cosine similarity, then shows the strongest matches.</div>', unsafe_allow_html=True)
        if source == "Import Letterboxd files" and profile.empty:
            st.info("Import your Letterboxd export from the sidebar to train your personal recommendations.")
        signals = profile_signals(movies, profile)
        learned = st.columns(3)
        for column, value, label in zip(learned, [signals["matched"], signals["liked"], len(movies)], ["History films matched to catalog", "Positive rating signals", "Films already in catalog"]):
            with column:
                st.markdown(f'<div class="metric"><b>{value}</b><span>{label}</span></div>', unsafe_allow_html=True)
        genre_options = sorted({part.strip() for value in movies["genres"] for part in str(value).split("|") if part.strip()})
        selected_genre = st.selectbox("Filter by genre", ["All genres"] + genre_options)
        profile_key = tuple(tuple(str(value) for value in row) for row in profile[["title", "year", "rating", "watched", "watchlist"]].itertuples(index=False, name=None)) if not profile.empty else ()
        if st.session_state.get("recommendation_profile_key") != profile_key:
            st.session_state["recommendations_requested"] = False
            st.session_state["recommendation_profile_key"] = profile_key
        if st.button("Recommend movies", type="primary", disabled=signals["matched"] == 0, key="recommend-movies"):
            st.session_state["recommendations_requested"] = True
            st.session_state["recommendation_genre"] = selected_genre
        if signals["matched"] == 0:
            st.info("The model needs rated or watched films that match movies in its catalog. Import a Letterboxd ratings or watched export, or use the sample profile.")
        elif st.session_state.get("recommendations_requested"):
            st.subheader("Picked for your taste")
            active_genre = selected_genre if selected_genre != "All genres" else None
            try:
                with st.spinner("Finding films and matching them to your taste…"):
                    extra_candidates = fetch_tmdb_candidates(active_genre, token) if token else pd.DataFrame()
                pool = pd.concat([movies, extra_candidates], ignore_index=True).drop_duplicates(
                    subset=["title", "year"], keep="first"
                ) if not extra_candidates.empty else movies
                results = recommend(pool, profile)
                st.caption(f"CineMatch compared {len(pool)} films against {signals['matched']} matched history films ({signals['liked']} positive and {signals['disliked']} low-rating signals).")
            except TMDBError as exc:
                st.warning(f"TMDB could not add more candidates: {exc}. Showing matches from the local catalog.")
                pool = movies
                results = recommend(pool, profile)
            if active_genre:
                results = results[results["genres"].str.contains(active_genre, case=False, regex=False)]
            film_grid(results.head(12), token)
        else:
            st.caption("Your history is ready. Press the button to build and rank your recommendations.")

if watchlist.open:
    with watchlist:
        st.header("Already on your radar")
        st.markdown('<div class="section-note">Your watchlist, sorted by how closely each film matches your taste.</div>', unsafe_allow_html=True)
        show_all = st.checkbox("Show entire watchlist")
        film_grid(recommend(movies, profile, watchlist_only=True, limit=len(profile) if show_all else 24), token)

if library.open:
    with library:
        st.header("My movies")
        st.markdown(f'<div class="section-note">Your saved Letterboxd library · {len(profile)} films across your history and watchlist.</div>', unsafe_allow_html=True)
        fav = favorites(movies, profile)
        for label, key in (("Favorite genres", "genres"), ("Favorite directors", "directors"), ("Favorite actors", "actors")):
            st.subheader(label)
            pills(fav[key])
        if not profile.empty:
            library_filter = st.radio("Library view", ["All movies", "Watched", "Watchlist"], horizontal=True)
            visible = profile
            if library_filter == "Watched":
                visible = visible[visible["watched"].astype(bool) | visible["rating"].notna()]
            elif library_filter == "Watchlist":
                visible = visible[visible["watchlist"].astype(bool)]
            st.dataframe(visible[["title", "year", "rating", "watched", "watchlist"]].rename(columns={"title": "Film", "year": "Year", "rating": "Stars", "watched": "Watched", "watchlist": "Watchlist"}), hide_index=True, width="stretch", height=600)
        else:
            st.info("Your library is empty. Import your Letterboxd ZIP from the sidebar to save and browse your films.")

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
