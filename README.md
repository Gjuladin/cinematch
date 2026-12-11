# CineMatch

**Find your next favorite film from the movies you already love.** CineMatch is a local Streamlit app that reads your Letterboxd export, builds a content profile from your ratings and viewing history, and ranks unseen films with TF-IDF and cosine similarity. Its dark interface includes poster images, a watchlist queue, taste summary, and two-person comparison. A TMDB read access token adds official posters, current descriptions, credits, and trailer links.

Create a local CineMatch account to keep your Letterboxd history and watchlist between visits. **Keep me signed in** remembers your login on this browser for 30 days; signing out revokes that session. Passwords are stored as salted PBKDF2 hashes; imported movie data lives in `data/cinematch.sqlite3` on this device. The database is ignored by Git. This local account system is intended for a single-device personal app, not a public multi-user deployment.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![Streamlit](https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B?logo=streamlit&logoColor=white) ![License](https://img.shields.io/badge/License-MIT-green)

## Quick start

```bash
git clone <your-repository-url>
cd cinematch
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`. Create an account, then import your Letterboxd export in the sidebar. The profile is stored in a local SQLite database and used to personalize recommendations. To deploy on a hosted service, remove the `address` setting from `.streamlit/config.toml` so the host can provide its network binding.

### TMDB setup

1. Create a TMDB account and get an **API Read Access Token** from [TMDB API settings](https://www.themoviedb.org/settings/api).
2. Put it in `.env`:

   ```dotenv
   TMDB_READ_ACCESS_TOKEN=your_read_access_token
   ```

3. Restart Streamlit. CineMatch will fetch posters, descriptions, credits and YouTube trailer links when TMDB has them. It also enriches imported watched or rated titles missing from the bundled catalog, up to 30 films per session. Without a token, CineMatch looks up matching film article images through [Wikipedia's page-image API](https://www.mediawiki.org/wiki/API:Pageimages). A title card appears when no matching image is available.

The token stays in your local `.env`, which Git ignores. CineMatch makes read-only requests to TMDB. [TMDB documents its search → details flow](https://developer.themoviedb.org/docs/search-and-query-for-details), [image URLs](https://developer.themoviedb.org/docs/image-basics), and [combined detail requests](https://developer.themoviedb.org/docs/append-to-response).

## Import your films

In the sidebar select **Import Letterboxd files**, then upload either. Open **My movies** to browse the saved library, switch between all movies, watched films and watchlist, and see favorite genres, directors and actors.

- Your complete Letterboxd account **ZIP export**. CineMatch reads `ratings.csv`, `watched.csv`, `diary.csv`, and `watchlist.csv` within it.
- One or more separate **CSV files**, such as `ratings.csv` and `watchlist.csv`. A CSV must contain a `Name` column; `Year`, `Rating`, and `Date` are read when present.

Get the ZIP from Letterboxd account settings. [Letterboxd describes the export as a ZIP of CSV documents](https://support.letterboxd.com/hc/en-us/articles/15179196880911-Can-I-get-a-copy-of-my-account-data). Ratings are expected on Letterboxd's 0.5–5 star scale. CineMatch merges duplicate films across files; a watched or rated film is not suggested again. Unmatched titles remain visible in **Your taste**; TMDB enrichment lets them contribute to matching when a token is configured.

The app limits uploads to 20 MB and relevant uncompressed ZIP content to 50 MB. When artwork is shown, CineMatch sends the film title and year to Wikipedia's public API, or to TMDB when configured; it does not send the whole export. Imported profile rows are saved to a local SQLite database for the signed-in account. If you host CineMatch publicly, the server operator controls that hosting environment; use your own machine for private exports.

## What the recommendations mean

The recommendation model is the core of CineMatch. Click **Recommend movies** to fetch a broader TMDB candidate pool (and apply the selected genre filter there), merge it with the local catalog, and have CineMatch rank those candidates against your history. TMDB popularity only helps supply a useful candidate pool; the final personalized ordering comes from the model. Each film is represented by its genres, director, actors and overview. CineMatch builds a [Scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html) vector for each film and compares vectors with cosine similarity. Genres receive the strongest emphasis, followed by directors, actors and plot. Your ratings weight the film vectors into a personal taste profile: high ratings pull suggestions toward related films; low ratings push them away; an unrated watched film provides a small positive signal. Films already watched or rated are excluded. The discovery screen displays how many history films match the catalog and contribute to the model. **Watchlist** applies the same scoring only to unseen films on your list.

**Your taste** counts favorite genres, directors and actors from positively weighted films. **Compare tastes** takes a second export, calculates cosine similarity between two preference vectors, and shows films both people rated at least four stars. The percentage is a content-based match indicator, not a calibrated probability of agreement. Empty profiles get a neutral catalog order until ratings are supplied.

Watchlist titles outside the local catalog remain visible in **Watchlist** with a metadata-needed label. Use **Show entire watchlist** to see every imported title. These entries cannot receive a tailored match score until metadata is available.

## Test and develop

```bash
python -m pytest -q
streamlit run app.py
```

Tests cover ZIP and CSV normalization, invalid inputs, recommendation ranking and watchlist filtering, taste comparison, TMDB and Wikipedia response handling, and a Streamlit smoke test. Network responses are represented by fake HTTP sessions in tests, so no key or network is needed to run them.

## Project layout

```text
app.py                  Streamlit pages and UI
cinematch/imports.py    Letterboxd ZIP/CSV parsing and merging
cinematch/accounts.py   Local accounts and SQLite profile persistence
cinematch/posters.py    Wikipedia poster lookup when no TMDB token is set
cinematch/recommend.py  TF-IDF ranking and taste comparison
cinematch/tmdb.py       TMDB metadata client
data/                   Curated demo catalog and sample exports
tests/                  Automated tests
.streamlit/config.toml  Dark theme
```

## Limitations

- The bundled catalog is intentionally small. For large-scale discovery, supply a larger film CSV with the same `title,year,genres,director,actors,overview` columns and configure TMDB for metadata.
- An imported title that is absent from the catalog contributes to recommendation vectors only after TMDB resolves it. Film matching uses title and year, or title alone when the export omits the year.
- Trailer links depend on TMDB listing an available YouTube trailer. Wikipedia artwork requires an internet connection, and some film articles have no suitable image. Poster thumbnails may have separate copyright restrictions; CineMatch links to their source articles and does not bundle image files.

Movie data and imagery are provided by TMDB when configured. Fallback artwork links to Wikipedia articles. CineMatch is not endorsed or certified by TMDB. Letterboxd is a trademark of its respective owner; this app is an independent project.

## License

MIT. See [LICENSE](LICENSE).
