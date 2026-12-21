"""CineMatch Streamlit interface."""

from __future__ import annotations

import html
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote, unquote

import pandas as pd
import streamlit as st
import extra_streamlit_components as stx
from dotenv import load_dotenv

from cinematch.accounts import create_session, default_db_path, load_profile, login, register, remove_entry, revoke_session, save_profile, session_user, set_entry, username_for_user
from cinematch.imports import ImportErrorUser, combine_profiles, load_letterboxd
from cinematch.posters import find_poster, find_posters
from cinematch.recommend import compare_tastes, explain, favorites, library as library_films, profile_signals, recommend
from cinematch.tmdb import TMDBClient, TMDBError, usable_rating, usable_url


ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="CineMatch · Find your next favorite", page_icon="🎬", layout="wide", initial_sidebar_state="collapsed")

CSS = """
<style>
:root {
  --bg:#ffffff; --bg-2:#f5f5f7; --card:#ffffff; --hover:#fafafa;
  --line:#e5e5ea; --line-2:#d2d2d7;
  --text:#1d1d1f; --text-2:#6e6e73; --text-3:#86868b;
  --blue:#0071e3; --blue-dark:#0062c4;
  /* Actions are near-black, not blue: the rest of the page is black on white with
     grey rules, so a saturated blue button was the only object of its colour.
     Blue stays for information — scores, bars and links. */
  --ink:#1d1d1f; --ink-2:#000000;
  --r:12px; --r-sm:8px;
  --shadow:0 1px 2px rgba(0,0,0,.04), 0 4px 16px rgba(0,0,0,.06);
}

html, body, [data-testid="stApp"], .stApp p, .stApp div, .stApp span, .stApp button, .stApp input,
.stApp label, .stApp li, .stApp td, .stApp th, h1, h2, h3, h4, h5, h6 {
  font-family:-apple-system,BlinkMacSystemFont,"SF Pro Text","SF Pro Display","Segoe UI",Roboto,Helvetica,Arial,sans-serif!important;
  -webkit-font-smoothing:antialiased; }
.stApp [data-testid="stIconMaterial"], .stApp .material-icons, .stApp [class*="material-symbols"],
.stApp span[data-testid="stIconMaterial"] { font-family:"Material Symbols Rounded"!important; }
.stApp { background:var(--bg); color:var(--text); }
[data-testid="stHeader"] { background:transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display:none!important; }
[data-testid="stSidebar"], section[data-testid="stSidebar"] { display:none!important; }
.block-container { max-width:1480px; padding:1rem 2.5rem 4rem; }

h1,h2,h3 { color:var(--text); letter-spacing:-.021em; }
h1 { font-size:1.8rem!important; font-weight:600!important; line-height:1.14!important; }
h2 { font-size:1.35rem!important; font-weight:600!important; margin:2rem 0 .3rem!important; }
h3 { font-size:1.05rem!important; font-weight:600!important; margin:1.6rem 0 .5rem!important; }
p { color:var(--text); }

/* top bar */
.mast { display:flex; align-items:center; gap:.5rem; padding:0; margin:0; line-height:1.5; }

.mast b { font-size:1.02rem; font-weight:600; letter-spacing:-.015em; }
div[data-testid="stMarkdownContainer"]:has(.mast) p { margin:0; }

.page-head { padding:.9rem 0 .9rem; }
.page-head h1 { margin:0 0 .3rem; }
.page-head p { color:var(--text-2); font-size:.95rem; margin:0; }
.page-head strong { color:var(--text); font-weight:600; }

/* sign in */
.auth-intro { padding:4rem 2rem 1rem 0; max-width:560px; }
.auth-intro h1 { font-size:clamp(2.1rem,3.6vw,2.9rem)!important; line-height:1.07!important;
                 letter-spacing:-.028em; margin:0 0 1rem; }
.auth-intro p { color:var(--text-2); font-size:1.08rem; line-height:1.55; max-width:30rem; }
.auth-foot { color:var(--text-3); font-size:.82rem; margin-top:1rem; line-height:1.5; }
[data-testid="stForm"] { border:0!important; padding:0!important; }
div[data-testid="stVerticalBlockBorderWrapper"]:has([data-testid="stForm"]) {
  border:1px solid var(--line)!important; border-radius:var(--r)!important;
  background:var(--card); box-shadow:var(--shadow); padding:.4rem .3rem; }

/* film card */
.poster-shell { position:relative; width:100%; aspect-ratio:2/3; overflow:hidden;
  border-radius:var(--r-sm); background:var(--bg-2); box-shadow:0 1px 3px rgba(0,0,0,.08);
  transition:box-shadow .2s ease, transform .2s ease; }
.poster-shell:hover { box-shadow:0 6px 20px rgba(0,0,0,.14); transform:translateY(-3px); }
.poster-shell img { display:block; width:100%!important; height:100%!important; object-fit:cover; }
.poster-fallback { display:flex; align-items:flex-end; padding:.8rem; color:var(--text-3); font-size:.9rem; }
.poster-fallback-text { align-self:flex-end; }
.film-title { font-size:.95rem; font-weight:600; line-height:1.3; letter-spacing:-.012em;
  margin:.7rem 0 .2rem; height:2.6em; overflow:hidden;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }
.film-meta { color:var(--text-2); font-size:.82rem; line-height:1.4; height:4.2em; overflow:hidden;
  display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; }
.film-score { display:flex; align-items:center; gap:.5rem; margin:.5rem 0 .35rem; }
.film-score .bar { flex:1; height:4px; border-radius:2px; background:var(--line); overflow:hidden; }
.film-score .bar i { display:block; height:100%; border-radius:2px; background:var(--blue); }
.film-score .val { font-size:.78rem; color:var(--text-2); font-variant-numeric:tabular-nums; }
.film-reason { color:var(--text-2); font-size:.84rem; line-height:1.45; height:2.9em; overflow:hidden;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; margin-bottom:.35rem; }
/* clickable cards */
.poster-link { position:absolute; inset:0; z-index:1; }
a.film-title { display:block; text-decoration:none; color:var(--text); }
a.film-title:hover { color:var(--blue); }
/* library card: poster, title and rating in one bordered block */
.lib-card { border:1px solid var(--line); border-radius:var(--r); overflow:hidden; background:#fff;
  display:flex; flex-direction:column; height:100%;
  transition:box-shadow .2s ease, transform .2s ease; }
.lib-card:hover { box-shadow:0 6px 20px rgba(0,0,0,.12); transform:translateY(-3px); }
.lib-card .poster-shell { border-radius:0; box-shadow:none; }
.lib-card .poster-shell:hover { box-shadow:none; transform:none; }
.lib-body { padding:.65rem .7rem .75rem; display:flex; flex-direction:column; gap:.12rem;
  flex:1; }
.lib-title { font-size:.92rem; font-weight:600; line-height:1.3; height:2.6em; color:var(--text);
  text-decoration:none; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;
  overflow:hidden; }
.lib-title:hover { color:var(--blue); }
.lib-meta { font-size:.8rem; color:var(--text-2); }
.chip { display:inline-block; align-self:flex-start; margin-top:.45rem; font-size:.78rem;
  white-space:nowrap; color:var(--text-2); background:var(--bg-2); border-radius:980px;
  padding:.22rem .6rem; }
.chip-rated { background:#fff6e0; color:#8a6400; }
.chip-absent { background:transparent; border:1px solid var(--line); color:var(--text-3); }
.pager-gap { text-align:center; color:var(--text-3); font-size:.8rem; padding:.4rem 0; }
/* search field: the border and radius sit on Streamlit's root element, not the baseweb div */
.st-key-global-search-box [data-testid="stTextInputRootElement"] {
  border-radius:980px!important; background:var(--bg-2)!important;
  border:1px solid transparent!important; padding-left:.5rem!important;
  transition:background .15s ease, border-color .15s ease, box-shadow .15s ease; }
.st-key-global-search-box [data-testid="stTextInputRootElement"]:hover { background:#ebebf0!important; }
.st-key-global-search-box [data-testid="stTextInputRootElement"]:focus-within {
  background:#fff!important; border-color:var(--blue)!important;
  box-shadow:0 0 0 3px rgba(0,113,227,.14)!important; }
.st-key-global-search-box input { font-size:.92rem!important; padding:.42rem .2rem!important; }
.st-key-global-search-box input::placeholder { color:var(--text-3)!important; }
.st-key-global-search-box [data-testid="stIconMaterial"] { color:var(--text-2)!important;
  font-size:1.15rem!important; margin-left:.25rem; }

/* Streamlit gives markdown a -16px bottom margin, which drops the centred wordmark 8px. */
.st-key-brand [data-testid="stMarkdownContainer"] { margin-bottom:0!important; }

/* the account button matches the search pill: same height, same radius */
.st-key-account-menu button { height:40px!important; min-height:40px!important;
  border-radius:980px!important; }

.st-key-library-pager { padding:1.8rem 0 .6rem; }
.st-key-library-pager button { min-height:0!important; height:30px!important; padding:0 .15rem!important;
  font-size:.8rem!important; border-radius:8px!important; }

/* film page */
.back-link { display:inline-block; color:var(--text-2); text-decoration:none; font-size:.9rem; margin-bottom:1.2rem; }
.back-link:hover { color:var(--text); }
.film-page-title { font-size:2.2rem!important; margin:0 0 .4rem!important; }
.film-page-meta { color:var(--text-2); font-size:.95rem; margin-bottom:1.2rem; }
.film-page-overview { color:var(--text); font-size:1rem; line-height:1.6; max-width:58ch; margin:0 0 1rem; }
.film-page-credits { color:var(--text-2); font-size:.88rem; line-height:1.5; max-width:58ch; }
/* Streamlit gives every markdown block a -16px bottom margin, so a two-line credits list
   runs underneath the action panel that follows it. */
.film-page-credits { margin-bottom:1.5rem!important; }

/* The action panel: sized to its buttons rather than stretched across the column, so the
   two actions read as a pair instead of two banners. */
.st-key-film-actions { max-width:30rem; }
.st-key-film-actions [data-testid="stVerticalBlockBorderWrapper"] { border-radius:14px; }
.st-key-film-actions div.stButton > button { height:40px!important; min-height:40px!important;
  border-radius:980px!important; font-weight:500; }
.film-status { color:var(--text-2); font-size:.85rem; margin:0 0 .7rem; }
.film-status b { color:var(--text); font-weight:600; }
.score-hero { display:flex; align-items:baseline; gap:.7rem; margin:0 0 1.3rem; }
.score-value { font-size:3rem; font-weight:600; letter-spacing:-.03em; color:var(--blue);
  font-variant-numeric:tabular-nums; line-height:1; }
.score-value small { font-size:1.4rem; font-weight:500; }
.score-label { color:var(--text-2); font-size:.95rem; max-width:24ch; line-height:1.4; }
h2.why { font-size:1.3rem!important; margin:2.6rem 0 .3rem!important; }
h3.why-sub { font-size:1rem!important; margin:1.8rem 0 .4rem!important; }
.why-note { color:var(--text-2); font-size:.88rem; line-height:1.55; max-width:62ch; margin-bottom:1rem; }

/* contribution bars */
.eviden { display:flex; flex-direction:column; gap:.1rem; }
.eviden-row { display:grid; grid-template-columns:minmax(10rem,18rem) 7.5rem 1fr 2.6rem; align-items:center;
  gap:1rem; padding:.55rem 0; border-bottom:1px solid var(--line); }
.eviden-row.small { grid-template-columns:1fr auto; border-bottom:0; padding:.3rem 0; }
.eviden-name { font-size:.92rem; font-weight:500; color:var(--text); text-decoration:none; }
a.eviden-name:hover { color:var(--blue); }
.eviden-year { color:var(--text-3); font-weight:400; margin-left:.4rem; font-variant-numeric:tabular-nums; }
.eviden-rating { color:var(--text-2); font-size:.84rem; white-space:nowrap; }
.eviden-bar { height:8px; border-radius:4px; background:var(--bg-2); overflow:hidden; }
.eviden-bar i { display:block; height:100%; border-radius:4px; background:var(--blue); }
.eviden-value { text-align:right; font-size:.84rem; color:var(--text-2); font-variant-numeric:tabular-nums; }
.features { display:flex; flex-direction:column; gap:.3rem; }
.feature-row { display:grid; grid-template-columns:minmax(7rem,11rem) 1fr; align-items:center;
  gap:.9rem; min-height:1.9rem; }
.feature-term { font-size:.86rem; line-height:1.4; color:var(--text); }
.feature-bar { height:8px; border-radius:4px; background:var(--bg-2); overflow:hidden; }
.feature-bar i { display:block; height:100%; border-radius:4px; background:#9ec8f5; }
@media(max-width:760px){
  .eviden-row { grid-template-columns:1fr auto; gap:.4rem }
  .eviden-bar, .eviden-value { display:none }
}

.section-note { color:var(--text-2); font-size:.95rem; line-height:1.55; max-width:40rem; margin:.2rem 0 1.2rem; }
.taste-pill { display:inline-block; font-size:.85rem; color:var(--text); background:var(--bg-2);
  border-radius:980px; padding:.4rem .85rem; margin:0 .4rem .5rem 0; }

/* controls */
div.stButton > button, div.stFormSubmitButton > button, div.stLinkButton > a,
div.stDownloadButton > button {
  border-radius:980px!important; font-size:.92rem!important; font-weight:500; min-height:2.6rem;
  border:1px solid var(--line-2); background:var(--card); color:var(--text); transition:all .15s ease; }
div.stButton > button:hover, div.stFormSubmitButton > button:hover {
  background:var(--bg-2); border-color:var(--line-2); color:var(--text); }
button[kind="primary"], button[kind="primaryFormSubmit"] {
  background:var(--ink)!important; border-color:var(--ink)!important; color:#fff!important; }
button[kind="primary"]:hover, button[kind="primaryFormSubmit"]:hover {
  background:var(--ink-2)!important; border-color:var(--ink-2)!important; color:#fff!important; }
/* Streamlit puts the label in a <p> inside the button, and that <p> carries its own colour,
   so setting it on the button alone leaves near-black text on a near-black field. */
button[kind="primary"] p, button[kind="primaryFormSubmit"] p { color:#fff!important; }
div.stButton > button:disabled, div.stFormSubmitButton > button:disabled,
button[kind="primary"]:disabled, button[kind="primaryFormSubmit"]:disabled {
  background:var(--bg-2)!important; border-color:var(--line)!important; color:var(--text-3)!important; }
button[kind="primary"]:disabled p, button[kind="primaryFormSubmit"]:disabled p {
  color:var(--text-3)!important; }

div[data-baseweb="tab-list"] { gap:.2rem; border-bottom:1px solid var(--line); margin-bottom:1.2rem; background:transparent!important; }
button[role="tab"] { font-size:.95rem!important; font-weight:500!important; color:var(--text-2);
  padding:.75rem .9rem!important; }
button[role="tab"]:first-child { padding-left:0!important; }
button[role="tab"][aria-selected="true"] { color:var(--text)!important; font-weight:600!important; }
[data-baseweb="tab-highlight"] { background:var(--text)!important; height:2px!important; bottom:0!important; }
[data-baseweb="tab-border"] { display:none!important; }

[data-testid="stWidgetLabel"] p { font-size:.85rem!important; font-weight:500!important; color:var(--text-2)!important; }
div[data-baseweb="select"] > div, div[data-baseweb="input"], div[data-baseweb="base-input"] {
  background:var(--card)!important; border-color:var(--line-2)!important; border-radius:var(--r-sm)!important; }
div[data-baseweb="select"] > div:hover, div[data-baseweb="input"]:hover { border-color:var(--text-3)!important; }
input { color:var(--text)!important; }
div[data-testid="stExpander"] { border:1px solid var(--line); border-radius:var(--r-sm); background:var(--card); }
div[data-testid="stExpander"] summary p { font-size:.9rem!important; color:var(--text-2)!important; }
div[data-testid="stExpander"] summary:hover p { color:var(--text)!important; }
div[data-testid="stAlertContainer"] { background:var(--bg-2)!important; border:0!important;
  border-radius:var(--r-sm)!important; color:var(--text)!important; }
div[data-testid="stAlertContainer"] p { color:var(--text-2)!important; font-size:.9rem; }
div[data-testid="stAlertContainer"] svg { display:none; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] div {
  font-size:2.6rem!important; font-weight:600!important; color:var(--text)!important;
  letter-spacing:-.025em; font-variant-numeric:tabular-nums; }
[data-testid="stMetricLabel"] p { font-size:.85rem!important; color:var(--text-2)!important; }
[data-testid="stCaptionContainer"] p { color:var(--text-3)!important; font-size:.84rem!important; line-height:1.5; }
[data-testid="stDataFrame"] { border:1px solid var(--line); border-radius:var(--r-sm); }
[data-testid="stVerticalBlock"] { gap:.8rem; }
hr, [data-testid="stDivider"] hr { border-color:var(--line)!important; }
[data-testid="stPopoverBody"] { background:var(--card)!important; border:1px solid var(--line)!important;
  border-radius:var(--r)!important; box-shadow:var(--shadow)!important; }
button:focus-visible, a:focus-visible, input:focus-visible, [role="tab"]:focus-visible {
  outline:3px solid rgba(0,113,227,.35)!important; outline-offset:1px!important; }

@media(max-width:760px){
  .block-container{padding:1rem 1.1rem 3rem}
  .auth-intro{padding:1.4rem 0 0}
  .auth-intro h1{font-size:2rem!important}
  div[data-baseweb="tab-list"]{overflow-x:auto}
}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{transition:none!important;animation:none!important}}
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


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_search(query: str, token: str) -> list[dict]:
    try:
        return TMDBClient(token).search_movies(query)
    except TMDBError:
        return []


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_poster(title: str, year: int) -> dict | None:
    return find_poster(title, year)


@st.cache_data(show_spinner=False, ttl=3600)
def fetch_posters(movies: tuple[tuple[str, int], ...]) -> dict:
    return find_posters(list(movies))


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_tmdb_candidates(genre: str | None, token: str) -> pd.DataFrame:
    """Candidate films from TMDB, with the same fields the catalog holds.

    The discover endpoint returns no director and no cast, which leaves a candidate whose
    whole document is its genres. Genres carry four times the weight of the overview, so a
    bare record lines up almost perfectly with a genre-heavy taste and scores near the top:
    the less TMDB knew about a film, the better it did. The credits are fetched separately
    and the enriched record used in its place, so a film scores the same here as it does on
    its own page.
    """
    found = TMDBClient(token).discover_movies(genre=genre, pages=2)
    if not found:
        return pd.DataFrame()
    wanted = tuple((str(item["title"]), int(item["year"])) for item in found if item.get("year"))
    detailed = {(str(item["title"]).casefold(), int(item["year"])): item
                for item in fetch_many_details(wanted, token)}
    return pd.DataFrame([detailed.get((str(item["title"]).casefold(), int(item.get("year") or 0)), item)
                         for item in found])


def profile_from_uploads(files) -> pd.DataFrame:
    return combine_profiles([load_letterboxd(file.getvalue(), file.name) for file in files])


@st.cache_data(show_spinner=False, ttl=86400)
def fetch_many_details(wanted: tuple[tuple[str, int], ...], token: str) -> list[dict]:
    """Look up several films at once.

    One TMDB lookup takes about a tenth of a second, so thirty of them in a row cost three
    seconds of the first page load while doing nothing but waiting on the network. They do
    not depend on each other, so they run together.
    """
    if not wanted or not token:
        return []
    with ThreadPoolExecutor(max_workers=8) as pool:
        found = pool.map(lambda key: fetch_details(key[0], key[1], token), wanted)
    return [item for item in found if item]


def missing_from_catalog(movies: pd.DataFrame, profile: pd.DataFrame,
                         limit: int = 30) -> tuple[tuple[str, int], ...]:
    """Films the user has seen that the catalog does not hold, so they can be fetched."""
    known = {(str(row.title).casefold(), int(row.year)) for row in movies.itertuples()}
    wanted: list[tuple[str, int]] = []
    for row in profile.itertuples():
        if pd.isna(row.year) or (str(row.title).casefold(), int(row.year)) in known:
            continue
        if not (bool(row.watched) or pd.notna(row.rating)):
            continue
        known.add((str(row.title).casefold(), int(row.year)))
        wanted.append((str(row.title), int(row.year)))
        if len(wanted) >= limit:
            break
    return tuple(wanted)


def enrich_history(movies: pd.DataFrame, profile: pd.DataFrame, token: str) -> pd.DataFrame:
    if not token or profile.empty:
        return movies
    additions = fetch_many_details(missing_from_catalog(movies, profile), token)
    return pd.concat([movies, pd.DataFrame(additions)], ignore_index=True) if additions else movies


def safe(value) -> str:
    return html.escape(str(value or ""))


def flag(value) -> bool:
    """A profile flag as a bool. A left join leaves NaN here, and bool(NaN) is True."""
    return bool(value) if pd.notna(value) else False


def film_link(title, year) -> str:
    """Query-string link to a film's own page; Streamlit re-runs and reads it back.

    Navigating restarts the Streamlit session, so the chosen profile source travels in the
    URL too — without it the page would reload against an empty history.
    """
    link = f"?film={quote(f'{title}|{int(year)}')}"
    chosen = st.session_state.get("movie-profile-source")
    return f"{link}&source={quote(chosen)}" if chosen else link


def poster_src(url: str, width: str = "w342") -> str:
    """TMDB serves the same poster at several widths.

    A grid card draws the poster about 170px wide, so the catalog's w500 sends roughly twice
    the pixels the card can use, times every card on the page. The detail page is larger and
    keeps w500.
    """
    return url.replace("/t/p/w500/", f"/t/p/{width}/") if url else url


def poster_markup(movie: pd.Series, token: str, fallback_posters: dict, linked: bool = True,
                  width: str = "w342") -> str:
    """The poster image for a film, wrapped in a link to its page."""
    title = safe(movie.title)
    poster = poster_src(usable_url(movie.get("poster_url")), width)
    if not poster:
        wikipedia = fallback_posters.get((str(movie.title), int(movie.year)))
        if wikipedia is None and token:
            wikipedia = fetch_poster(str(movie.title), int(movie.year))
        poster = (wikipedia or {}).get("url")
    body = (f'<img src="{safe(poster)}" alt="Poster for {title}" loading="lazy" decoding="async">' if poster
            else f'<span class="poster-fallback-text">{title}</span>')
    shell = "poster-shell" if poster else "poster-shell poster-fallback"
    # The link sits inside the shell as an overlay: markdown re-parents a <div> nested in an
    # <a>, which would leave the image sized against an inline parent.
    link = ("" if not linked else
            f'<a class="poster-link" href="{safe(film_link(movie.title, movie.year))}" target="_self"></a>')
    return f'<div class="{shell}">{body}{link}</div>'


def film_card(movie: pd.Series, token: str, fallback_posters: dict):
    title = safe(movie.title)
    meta = [str(int(movie.year))] if int(movie.year) else []
    if movie.genres:
        # TMDB lists up to five genres; two is all that fits on the card.
        meta.append(", ".join(str(movie.genres).split("|")[:2]))
    rating = usable_rating(movie.get("tmdb_rating"))
    if rating is not None:
        meta.append(f"TMDB {rating:.1f}")
    score = max(0.0, min(100.0, float(movie.score)))
    st.markdown(
        poster_markup(movie, token, fallback_posters)
        + f'<a class="film-title" href="{safe(film_link(movie.title, movie.year))}" target="_self">{title}</a>'
        f'<div class="film-meta">{safe(" · ".join(meta))}</div>'
        f'<div class="film-score"><span class="bar"><i style="width:{score:.0f}%"></i></span><span class="val">{score:.0f}% match</span></div>'
        f'<div class="film-reason">{safe(movie.reason)}</div>',
        unsafe_allow_html=True)


def library_card(movie: pd.Series, token: str, fallback_posters: dict):
    """A film from the user's own history: their rating, not a match score."""
    title = safe(movie.title)
    rating = usable_rating(movie.get("rating"))
    if rating is not None:
        status = f'<span class="chip chip-rated">You rated {rating:g}/5</span>'
    elif flag(movie.get("watched")):
        status = '<span class="chip">Watched</span>'
    elif flag(movie.get("watchlist")):
        status = '<span class="chip">Watchlist</span>'
    else:
        status = '<span class="chip chip-absent">Not in your library</span>'
    # One bordered card, so a rating is unmistakably its own film's and not the next row's.
    st.markdown(
        f'<div class="lib-card">{poster_markup(movie, token, fallback_posters)}'
        f'<div class="lib-body">'
        f'<a class="lib-title" href="{safe(film_link(movie.title, movie.year))}" target="_self">{title}</a>'
        f'<div class="lib-meta">{safe(str(int(movie.year)) if movie.year else "")}</div>'
        f'{status}</div></div>',
        unsafe_allow_html=True)


def search_films(movies: pd.DataFrame, profile: pd.DataFrame, query: str, token: str,
                 limit: int = 20) -> pd.DataFrame:
    """Films matching a title: the local catalog first, then TMDB for the rest.

    The catalog is a popularity snapshot and misses plenty of films, so a search confined to
    it could never find most of what someone wants to add.
    """
    query = query.strip()
    hits = movies[movies["title"].astype(str).str.contains(query, case=False, regex=False, na=False)]
    # A title that starts with the query beats one that merely contains it.
    starts = hits["title"].astype(str).str.lower().str.startswith(query.lower())
    hits = hits.assign(_starts=~starts).sort_values(["_starts", "title"]).drop(columns="_starts").head(limit)
    if token and len(hits) < limit:
        remote = pd.DataFrame(fetch_search(query, token))
        if not remote.empty:
            hits = pd.concat([hits, remote], ignore_index=True)
    if hits.empty:
        return hits
    for column in ("genres", "director", "actors", "overview", "poster_url"):
        hits[column] = hits[column].fillna("") if column in hits.columns else ""
    hits = hits.assign(_key=_film_key(hits)).drop_duplicates("_key").head(limit)
    mine = library_films(movies, profile)
    if mine.empty:
        return hits.drop(columns="_key").assign(rating=None, watched=False, watchlist=False)
    mine = mine[["title", "year", "rating", "watched", "watchlist"]].assign(_key=_film_key(mine))
    merged = hits.merge(mine.drop(columns=["title", "year"]), on="_key", how="left").drop(columns="_key")
    # A film not in the library gets NaN from the left join, and bool(NaN) is True.
    for column in ("watched", "watchlist"):
        merged[column] = merged[column].fillna(False).astype(bool)
    return merged


def _film_key(frame: pd.DataFrame) -> pd.Series:
    years = pd.to_numeric(frame["year"], errors="coerce").astype("Int64").astype(str)
    return frame["title"].astype(str).str.casefold().str.strip() + "|" + years


def page_numbers(current: int, total: int, around: int = 2) -> list[int | None]:
    """Page numbers to offer, with None for a gap. Long libraries get a window, not 40 buttons."""
    if total <= 9:
        return list(range(1, total + 1))
    wanted = {1, total} | {page for page in range(current - around, current + around + 1) if 1 <= page <= total}
    numbers: list[int | None] = []
    previous = 0
    for page in sorted(wanted):
        if previous and page - previous > 1:
            numbers.append(None)
        numbers.append(page)
        previous = page
    return numbers


def pager(current: int, total: int, key: str):
    """Numbered page buttons under a grid."""
    if total <= 1:
        return
    numbers = page_numbers(current, total)
    slots = ["‹"] + numbers + ["›"]
    # One wide empty column first, so the buttons sit at the bottom right.
    with st.container(key="library-pager"):
        columns = st.columns([max(1, 30 - len(slots))] + [1] * len(slots), gap="small")
    for index, slot in enumerate(slots):
        with columns[index + 1]:
            if slot is None:
                st.markdown('<div class="pager-gap">…</div>', unsafe_allow_html=True)
                continue
            if slot == "‹":
                target, label, disabled = current - 1, "‹", current == 1
            elif slot == "›":
                target, label, disabled = current + 1, "›", current == total
            else:
                target, label, disabled = slot, str(slot), False
            if st.button(label, key=f"{key}-{index}", disabled=disabled,
                         type="primary" if slot == current else "secondary",
                         use_container_width=True):
                st.session_state[key] = target
                st.rerun()


def _grid(frame: pd.DataFrame, token: str, render, empty: str):
    if frame.empty:
        st.info(empty)
        return
    fallback_posters = fetch_posters(tuple((str(movie.title), int(movie.year)) for movie in frame.itertuples())) if not token else {}
    for start in range(0, len(frame), 5):
        columns = st.columns(5)
        for offset, column in enumerate(columns):
            position = start + offset
            if position < len(frame):
                with column:
                    render(frame.iloc[position], token, fallback_posters)


def film_grid(frame: pd.DataFrame, token: str):
    _grid(frame, token, film_card,
          "No films here yet. Import your watchlist or broaden the filters.")


def library_grid(frame: pd.DataFrame, token: str):
    _grid(frame, token, library_card, "Nothing here yet.")


def masthead() -> str:
    return '<div class="mast"><b>CineMatch</b></div>'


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
        # A cookie can outlive its account; without a name there is no session to restore.
        st.session_state.username = username_for_user(db_path, st.session_state.user_id)
        if not st.session_state.username:
            st.session_state.user_id = None

if not st.session_state.user_id:
    st.markdown(masthead(), unsafe_allow_html=True)
    intro, auth = st.columns([1.35, .85], gap="large")
    with intro:
        st.markdown('''<div class="auth-intro"><h1>Find your next film.</h1><p>Import your Letterboxd history and CineMatch ranks everything else against the films you already rated.</p></div>''', unsafe_allow_html=True)
    with auth:
        with st.container(border=True):
            signin, signup = st.tabs(["Sign in", "Register"])
            with signin:
                with st.form("login"):
                    username = st.text_input("Username")
                    password = st.text_input("Password", type="password")
                    remember = st.checkbox("Keep me signed in on this device", value=True)
                    submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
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
                    submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)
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
            st.markdown('<div class="auth-foot">Your account and films stay in a local database on this device.</div>', unsafe_allow_html=True)
    st.stop()

# Restore the profile source a film link carried over, before the radio widget is built.
if "movie-profile-source" not in st.session_state and st.query_params.get("source"):
    st.session_state["movie-profile-source"] = unquote(st.query_params["source"])

saved_profile = load_profile(db_path, st.session_state.user_id)
nav = st.columns([2.1, 5.4, 1.7], vertical_alignment="center")
with nav[0]:
    with st.container(key="brand"):
        st.markdown(masthead(), unsafe_allow_html=True)
with nav[1]:
    with st.container(key="global-search-box"):
        search_query = st.text_input(
            "Search films", key="global-search", label_visibility="collapsed",
            icon=":material/search:", placeholder="Search any film to rate it or add it")
with nav[2]:
    with st.container(key="account-menu"), st.popover(st.session_state.username, use_container_width=True):
        st.caption("Profile and Letterboxd import")
        st.caption("TMDB connected · posters, ratings and trailers" if token else "Add a TMDB token for posters and trailers")
        source = st.radio("Your movie profile", ["My saved movies", "Import Letterboxd files", "Sample profile"], key="movie-profile-source")
        uploaded = st.file_uploader("Import ZIP or CSV", type=["zip", "csv"], accept_multiple_files=True) if source == "Import Letterboxd files" else []
        if source == "Import Letterboxd files":
            st.caption("Your export is processed locally and saved to your account.")
        if source == "Import Letterboxd files" and uploaded:
            saved_profile = profile_from_uploads(uploaded)
            save_profile(db_path, st.session_state.user_id, saved_profile)
            st.success(f"Saved {len(saved_profile)} films to your account.")
        if st.button("Sign out", use_container_width=True):
            if session_token:
                revoke_session(db_path, session_token)
            cookie_manager.delete("cinematch_session", key="delete-login-cookie")
            st.session_state.pop("user_id", None)
            st.session_state.pop("username", None)
            st.rerun()

try:
    profile = sample_profile() if source == "Sample profile" else saved_profile
except ImportErrorUser as exc:
    st.error(str(exc))
    st.stop()

movies = catalog()
try:
    with st.spinner("Looking up films from your history…"):
        movies = enrich_history(movies, profile, token)
except TMDBError as exc:
    st.warning(str(exc))

if search_query.strip():
    with st.spinner(f"Searching for “{safe(search_query.strip())}”…"):
        found = search_films(movies, profile, search_query, token)
    st.markdown(f'<div class="section-note">{len(found)} result{"" if len(found) == 1 else "s"} for '
                f'“{safe(search_query.strip())}” · open one to rate it or add it to your library.</div>',
                unsafe_allow_html=True)
    library_grid(found.reset_index(drop=True), token)
    st.stop()

selected_film = st.query_params.get("film")
if selected_film:
    raw_title, _, raw_year = unquote(selected_film).rpartition("|")
    year_known = raw_year.isdigit()
    with st.spinner("Working out why this film matches…"):
        detail = explain(movies, profile, raw_title, int(raw_year)) if year_known else None
        if detail is None and year_known and token:
            # A film the catalog lacks has no row in the TF-IDF matrix, so there is no vector
            # to compare against your taste: that is why some films showed no explanation.
            # Fetching its genres, credits and overview and adding it to the pool gives it
            # one. Re-fitting over 2,410 documents costs about a fifth of a second.
            fetched = fetch_details(raw_title, int(raw_year), token)
            if fetched:
                movies = pd.concat([movies, pd.DataFrame([fetched])], ignore_index=True)
                detail = explain(movies, profile, str(fetched["title"]), int(fetched["year"]))
    st.markdown(f'<a class="back-link" href="{safe("?source=" + quote(st.session_state.get("movie-profile-source", "")))}" target="_self">← Back to your films</a>', unsafe_allow_html=True)
    if detail is not None:
        film = detail["film"]
        with st.spinner("Scoring the catalogue…"):
            scored = recommend(movies, profile, limit=len(movies))
        row = scored.loc[(scored["title"] == film["title"]) & (scored["year"] == int(film["year"]))]
        match = float(row.iloc[0]["score"]) if len(row) else None
    else:
        # A film the catalog lacks still gets a page, so it can be rated or added from search.
        fetched = fetch_details(raw_title, int(raw_year), token) if token and raw_year.isdigit() else None
        if fetched is None:
            st.warning("That film could not be found. Try searching for it by name.")
            st.stop()
        film = pd.Series({**fetched, "key": f"{fetched['title']}|{fetched['year']}"})
        match = None

    poster_column, facts_column = st.columns([1, 2.4], gap="large")
    with poster_column:
        st.markdown(poster_markup(film, token, {}, linked=False, width="w500"),
                    unsafe_allow_html=True)
    with facts_column:
        st.markdown(f'<h1 class="film-page-title">{safe(film["title"])}</h1>', unsafe_allow_html=True)
        facts = [str(int(film["year"]))] if film["year"] else []
        if film["genres"]:
            facts.append(str(film["genres"]).replace("|", ", "))
        tmdb_rating = usable_rating(film.get("tmdb_rating"))
        if tmdb_rating is not None:
            facts.append(f"{tmdb_rating:.1f}/10 on TMDB")
        st.markdown(f'<div class="film-page-meta">{safe(" · ".join(facts))}</div>', unsafe_allow_html=True)
        if match is not None:
            st.markdown(
                f'<div class="score-hero"><span class="score-value">{match:.0f}<small>%</small></span>'
                f'<span class="score-label">match with your taste</span></div>', unsafe_allow_html=True)
        elif detail is not None:
            st.markdown('<div class="score-hero"><span class="score-label">Already in your history, so it is '
                        'left out of your recommendations.</span></div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="score-hero"><span class="score-label">TMDB has no details for this '
                        'film, so there is nothing to score it on — you can still add it below.</span>'
                        '</div>', unsafe_allow_html=True)
        if film["overview"]:
            st.markdown(f'<p class="film-page-overview">{safe(film["overview"])}</p>', unsafe_allow_html=True)
        credits = []
        if film["director"]:
            credits.append("Directed by " + str(film["director"]).replace("|", ", "))
        if film["actors"]:
            credits.append("With " + str(film["actors"]).replace("|", ", "))
        if credits:
            st.markdown(f'<div class="film-page-credits">{safe(" · ".join(credits))}</div>', unsafe_allow_html=True)
        trailer = usable_url(film.get("trailer_url"))
        if trailer:
            st.link_button("Watch trailer ↗", trailer)

        # Editing writes to the account, so it only applies to the saved profile.
        if source != "My saved movies":
            st.caption("Switch your profile to “My saved movies” to add or rate films.")
        else:
            mine = saved_profile[
                (saved_profile["title"].astype(str).str.casefold() == str(film["title"]).casefold())
                & (pd.to_numeric(saved_profile["year"], errors="coerce") == float(film["year"]))
            ] if not saved_profile.empty else saved_profile
            entry = mine.iloc[0] if len(mine) else None
            is_watched = entry is not None and (bool(entry["watched"]) or pd.notna(entry["rating"]))
            on_watchlist = entry is not None and bool(entry["watchlist"])

            def store(updated, message):
                save_profile(db_path, st.session_state.user_id, updated)
                st.session_state["library-toast"] = message
                st.rerun()

            with st.container(border=True, key="film-actions"):
                if is_watched:
                    current = usable_rating(entry["rating"]) or 3.0
                    stars = st.slider("Your rating", 0.5, 5.0, float(current), step=0.5,
                                      key=f"rate-{film['key']}")
                    buttons = st.columns([1, 1])
                    if buttons[0].button("Save rating", type="primary", use_container_width=True):
                        store(set_entry(saved_profile, film["title"], film["year"], rating=stars,
                                        watched=True), f"Rated {film['title']} {stars:g}/5.")
                    if buttons[1].button("Remove from library", use_container_width=True):
                        store(remove_entry(saved_profile, film["title"], film["year"]),
                              f"Removed {film['title']} from your library.")
                elif on_watchlist:
                    st.markdown('<p class="film-status">Saved to your <b>watchlist</b>.</p>',
                                unsafe_allow_html=True)
                    buttons = st.columns([1, 1])
                    if buttons[0].button("Mark as watched", type="primary", use_container_width=True):
                        store(set_entry(saved_profile, film["title"], film["year"], watched=True),
                              f"Marked {film['title']} as watched.")
                    if buttons[1].button("Remove from watchlist", use_container_width=True):
                        store(remove_entry(saved_profile, film["title"], film["year"]),
                              f"Removed {film['title']} from your watchlist.")
                else:
                    st.markdown('<p class="film-status">Not in your library yet.</p>',
                                unsafe_allow_html=True)
                    buttons = st.columns([1, 1])
                    if buttons[0].button("Add to watchlist", type="primary", use_container_width=True):
                        store(set_entry(saved_profile, film["title"], film["year"], watchlist=True),
                              f"Added {film['title']} to your watchlist.")
                    if buttons[1].button("Mark as watched", use_container_width=True):
                        store(set_entry(saved_profile, film["title"], film["year"], watched=True),
                              f"Marked {film['title']} as watched.")

    if detail is None:
        st.stop()  # nothing was scored, so there is nothing to decompose

    st.markdown('<h2 class="why">Why you got this</h2>', unsafe_allow_html=True)
    if not detail["pulled_toward"]:
        st.info("Nothing in your history is close enough to this film to explain the score.")
    else:
        neighbours = detail["pulled_toward"]
        top = max(item["contribution"] for item in neighbours)
        rows = "".join(
            f'<div class="eviden-row">'
            f'<a class="eviden-name" href="{safe(film_link(item["title"], item["year"]))}" target="_self">{safe(item["title"])}'
            f'<span class="eviden-year">{item["year"]}</span></a>'
            f'<span class="eviden-rating">you rated {item["rating"]:g}/5</span>'
            f'<span class="eviden-bar"><i style="width:{max(2, item["contribution"] / top * 100):.0f}%"></i></span>'
            f'<span class="eviden-value">{item["similarity"]:.2f}</span></div>'
            for item in neighbours)
        st.markdown(
            '<div class="why-note">Your score is a similarity to a weighted average of everything you rated. '
            'These are the films that contributed most of it — their rating sets the weight, the bar shows the share.</div>'
            f'<div class="eviden">{rows}</div>', unsafe_allow_html=True)

    columns = st.columns([1.1, 1], gap="large")
    with columns[0]:
        if detail["features"]:
            st.markdown('<h3 class="why-sub">The words behind the match</h3>', unsafe_allow_html=True)
            peak = detail["features"][0]["value"]
            bars = "".join(
                f'<div class="feature-row"><span class="feature-term">{safe(item["term"])}</span>'
                f'<span class="feature-bar"><i style="width:{item["value"] / peak * 100:.0f}%"></i></span></div>'
                for item in detail["features"][:10])
            st.markdown(
                '<div class="why-note">Cosine similarity is a sum over TF-IDF features, so these are the '
                'individual terms that produced the score.</div>'
                f'<div class="features">{bars}</div>', unsafe_allow_html=True)
    with columns[1]:
        shared = detail["shared_genres"][:4] + detail["shared_people"][:4]
        if shared:
            st.markdown('<h3 class="why-sub">Shared with those films</h3>', unsafe_allow_html=True)
            st.markdown("".join(f'<span class="taste-pill">{safe(value)}</span>' for value in shared), unsafe_allow_html=True)
        if detail["pushed_away"]:
            st.markdown('<h3 class="why-sub">Pulling the score down</h3>', unsafe_allow_html=True)
            st.markdown(
                '<div class="why-note">Films you rated below 3★ get a negative weight, so anything resembling '
                'them loses points.</div>'
                + "".join(
                    f'<div class="eviden-row small"><span class="eviden-name">{safe(item["title"])}</span>'
                    f'<span class="eviden-rating">{item["rating"]:g}/5</span></div>'
                    for item in detail["pushed_away"][:4]),
                unsafe_allow_html=True)
    st.stop()

watched_count = int((profile["watched"].astype(bool) | profile["rating"].notna()).sum()) if not profile.empty else 0
watchlist_count = int(profile["watchlist"].astype(bool).sum()) if not profile.empty else 0
st.markdown(f'<div class="page-head"><h1>Your films</h1><p><strong>{watched_count}</strong> watched · <strong>{watchlist_count}</strong> on your watchlist</p></div>', unsafe_allow_html=True)

done = st.session_state.pop("library-toast", None)
if done:
    st.toast(done)

discovery, watchlist, library, compare = st.tabs(["Discover", "Watchlist", "My movies", "Compare tastes"], on_change="rerun")

if discovery.open:
    with discovery:
        if source == "Import Letterboxd files" and profile.empty:
            st.info("Import your Letterboxd export to train your personal recommendations.")
        signals = profile_signals(movies, profile)
        genre_options = sorted({part.strip() for value in movies["genres"] for part in str(value).split("|") if part.strip()})
        if signals["matched"] == 0:
            st.info("The model needs rated or watched films that match movies in its catalog. Import a Letterboxd ratings or watched export, or use the sample profile.")
        else:
            # Ranking the whole catalog takes about a quarter of a second, so there is nothing to
            # gain by hiding the results behind a button: build them as soon as the page opens.
            controls = st.columns([2, 4])
            with controls[0]:
                selected_genre = st.selectbox("Genre", ["All genres"] + genre_options)
            active_genre = selected_genre if selected_genre != "All genres" else None
            try:
                with st.spinner("Matching films to your taste…"):
                    extra_candidates = fetch_tmdb_candidates(active_genre, token) if token else pd.DataFrame()
                    pool = pd.concat([movies, extra_candidates], ignore_index=True).drop_duplicates(
                        subset=["title", "year"], keep="first"
                    ) if not extra_candidates.empty else movies
                    results = recommend(pool, profile, limit=200)
            except TMDBError as exc:
                st.warning(f"TMDB could not add more candidates: {exc}. Showing matches from the local catalog.")
                pool = movies
                results = recommend(pool, profile, limit=200)
            if active_genre:
                results = results[results["genres"].str.contains(active_genre, case=False, regex=False)]
            st.markdown(
                f'<div class="section-note">Ranked against <strong>{signals["matched"]}</strong> films from your history '
                f'— {signals["liked"]} you liked, {signals["disliked"]} you did not — out of {len(pool):,} in the catalog.</div>',
                unsafe_allow_html=True)
            film_grid(results.head(20), token)
            with st.expander("How recommendations are ranked"):
                st.write("TF-IDF turns each film’s genres, director, cast, and plot into weighted features. Cosine similarity compares those features to a profile built from your ratings: high ratings pull related films closer; low ratings push them away. Run `python -m cinematch.evaluate` to measure how well it does.")

if watchlist.open:
    with watchlist:
        st.markdown('<div class="section-note">Your watchlist, sorted by how closely each film matches your taste.</div>', unsafe_allow_html=True)
        show_all = st.checkbox(f"Show all {watchlist_count} films (the top 24 are shown by default)")
        with st.spinner("Ranking your watchlist…"):
            pending = recommend(movies, profile, watchlist_only=True,
                                limit=len(profile) if show_all else 24)
        film_grid(pending, token)

if library.open:
    with library:
        st.markdown(f'<div class="section-note">Your saved Letterboxd library · {len(profile)} films across your history and watchlist.</div>', unsafe_allow_html=True)
        fav = favorites(movies, profile)
        for label, key in (("Favorite genres", "genres"), ("Favorite directors", "directors"), ("Favorite actors", "actors")):
            st.subheader(label)
            pills(fav[key])
        if not profile.empty:
            library_filter = st.radio("Library view", ["All movies", "Watched", "Watchlist"], horizontal=True)
            with st.spinner("Loading your films…"):
                visible = library_films(movies, profile)
            if library_filter == "Watched":
                visible = visible[visible["watched"].astype(bool) | visible["rating"].notna()]
            elif library_filter == "Watchlist":
                visible = visible[visible["watchlist"].astype(bool)]
            order = st.radio("Sort", ["Highest rated", "Title", "Newest first"], horizontal=True,
                             key="library-order", label_visibility="collapsed")
            if order == "Title":
                visible = visible.sort_values("title")
            elif order == "Newest first":
                visible = visible.sort_values(["year", "title"], ascending=[False, True], na_position="last")
            else:
                visible = visible.sort_values(["rating", "title"], ascending=[False, True], na_position="last")
            # Films outside the catalog need a Wikipedia lookup each, so pages stay bounded.
            page_size = 50
            pages = max(1, math.ceil(len(visible) / page_size))
            # Each filter and sort keeps its own page, so switching never lands on a blank one.
            page_key = f"library-page-{library_filter}-{order}"
            page = min(int(st.session_state.get(page_key, 1)), pages)
            start = (page - 1) * page_size
            chunk = visible.iloc[start:start + page_size]
            st.markdown(f'<div class="section-note">Showing {start + 1}–{start + len(chunk)} '
                        f'of {len(visible)} films.</div>', unsafe_allow_html=True)
            library_grid(chunk.reset_index(drop=True), token)
            pager(page, pages, page_key)
        else:
            st.info("Your library is empty. Import your Letterboxd ZIP from the sidebar to save and browse your films.")

if compare.open:
    with compare:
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
            with st.spinner("Comparing the two profiles…"):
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
