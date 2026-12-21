# CineMatch

**A content-based film recommender, built and then measured.** CineMatch reads a Letterboxd export, turns 2,410 films into TF-IDF vectors over their genres, credits and plot summaries, builds one vector representing a person's taste from their ratings, and ranks everything unseen by cosine similarity to it.

The interesting part is not the ranking. It is that every score can be taken apart into the films and the individual words that produced it — which is how two real feature-engineering faults were found and fixed, one of them worth **+37% MAP**.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![Streamlit](https://img.shields.io/badge/Streamlit-1.68-FF4B4B?logo=streamlit&logoColor=white) ![React Native](https://img.shields.io/badge/React%20Native-Expo%2058-000020?logo=expo&logoColor=white) ![Tests](https://img.shields.io/badge/tests-43%20passing-green) ![License](https://img.shields.io/badge/License-MIT-green)

---

## How it works

| step | what happens |
|---|---|
| **1 · Describe** | Each film becomes one text document. Genres are repeated 4×, the director 3×, the cast 2×, the overview once — repetition raises term frequency, so genres outweigh plot words. |
| **2 · Vectorise** | `TfidfVectorizer` with English stop words and bigrams. Result: a sparse **2,410 × 102,931** matrix. A word scores high only if it is frequent in *this* film and rare across the rest. |
| **3 · Model taste** | Ratings are centred on 3 stars: 5★ → +1.0, 3★ → 0, 1★ → −1.0, watched-but-unrated → +0.2. Liked vectors are added, disliked ones **subtracted**, then divided by total absolute weight. This is the Rocchio algorithm — a nearest-centroid model with relevance feedback. |
| **4 · Rank** | Cosine similarity against that vector. Cosine rather than Euclidean distance because a long plot summary makes a longer vector, and distance would measure how much text TMDB happens to have rather than similarity. |

No model is trained and no weights are learned by gradient descent. Ranking all 2,410 films takes **0.26 s**.

## Does it actually work?

There is no labelled test set, so one is built by **leave-one-out cross-validation**: hide a film the user rated 4★ or better, rebuild the taste vector from the remaining 397, rank the whole catalogue, and record what position the hidden film comes back at.

Measured on a personal 398-film Letterboxd library — **not in this repository**, since it is private data:

| metric | value | note |
|---|---|---|
| queries | 91 | one held-out liked film each |
| coverage | 0.664 | the rest are not in the catalogue at all |
| recall@10 | **0.176** | hidden film reached the top 10 of 2,410 |
| precision@10 | 0.018 | ceiling is 0.100 — one relevant film per query |
| **MAP** | **0.1096** | with one relevant document, average precision is 1/rank |
| MAP by chance | 0.0035 | so **31× better than random** |

```bash
python -m cinematch.evaluate   # runs on the bundled sample profile: 5 queries, not 91
```

That command uses `data/` sample files so it runs for anyone cloning the repo. Five queries is a smoke test of the pipeline, not evidence — the table above needs a real library to reproduce.

**Honest caveat:** the field weights `(4, 3, 2)` were chosen by grid search over the same leave-one-out run that reports this MAP. That is mild data leakage, so 0.1096 is optimistic; nested cross-validation is the correct fix. One user and 91 queries also means no significance test, and the real bar is a popularity baseline, which has not been run.

## Two faults the explanation view exposed

Because the per-term contributions are visible in the UI, features that make no sense can be *read* rather than guessed at.

**1. People were colliding with ordinary words.** Names were split into plain tokens, so `driver` from *Adam Driver* was the same feature as the "driver" of a getaway-driver plot — and it matched more racing films than films he is actually in. `james` was one token spanning **199 unrelated credits**. Person tokens are now namespaced (`p_adam_driver`), with the whole name and its parts both emitted:

| tokenisation | MAP | recall@10 |
|---|---|---|
| plain words | 0.0797 | 0.132 |
| whole names only | 0.0584 | 0.121 |
| **namespaced name + parts** | **0.1096** | **0.176** |

An earlier test had concluded the opposite, because it changed two variables at once — name granularity *and* collision with the overview vocabulary. Separating them reversed the result.

**2. Films TMDB knew least about scored highest.** The TMDB discover endpoint returns no credits, so a candidate's entire document was its genres. Genres carry 4× weight, so a bare record pointed almost exactly at a genre-heavy taste and ranked near the top of the whole catalogue. Candidates are now enriched with their credits before ranking; one test film fell from rank 1 to rank 139.

## Quick start

```bash
git clone https://github.com/Gjuladin/cinematch
cd cinematch
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
cp .env.example .env           # add a TMDB token, optional
streamlit run app.py
```

Opens at `http://localhost:8501`. Create an account, then import a Letterboxd export in the sidebar — or pick **Sample profile** to try it with no data of your own.

### TMDB token (optional)

Get an **API Read Access Token** from [TMDB API settings](https://www.themoviedb.org/settings/api) and put it in `.env`:

```dotenv
TMDB_READ_ACCESS_TOKEN=your_read_access_token
```

With it: posters, current descriptions, credits, trailers, and films fetched on demand when they are missing from the catalogue. Without it, posters fall back to [Wikipedia page images](https://www.mediawiki.org/wiki/API:Pageimages). The token stays in `.env`, which Git ignores.

## Three clients, one model

```text
app.py                  Streamlit web app
cinematch/api.py        FastAPI service — the same model over HTTP
mobile/                 Expo / React Native client
```

The phone app does no machine learning. It calls the Python service, which shares the web app's accounts, session tokens and SQLite database, so a rating made in one shows up in the other. Run both:

```bash
python -m cinematch.api                      # port 8000
cd mobile && npx expo start                  # scan the QR with Expo Go
```

The phone finds the service through Expo's `hostUri`, so it works on a real device without hardcoding an IP.

## Project layout

```text
app.py                  Streamlit pages and UI
cinematch/recommend.py  TF-IDF ranking, taste vector, per-term explanations
cinematch/evaluate.py   Leave-one-out, precision@k, recall@k, MAP, grid search
cinematch/accounts.py   Accounts and SQLite persistence (PBKDF2, 310k iterations)
cinematch/imports.py    Letterboxd ZIP/CSV parsing
cinematch/catalog.py    Builds data/movies.csv from TMDB
cinematch/tmdb.py       TMDB client
cinematch/posters.py    Wikipedia fallback artwork
mobile/                 Expo client — tab navigation, auth, FlatList grids
presentation/           Slide source explaining the model
tests/                  43 tests
```

```bash
python -m pytest tests -q
python -m cinematch.catalog --pages 60 --min-votes 500   # rebuild the catalogue
```

## Deploying it

[Streamlit Community Cloud](https://share.streamlit.io) hosts it free from this repository: point it at `app.py` on `main`, and paste the TMDB token into **Advanced settings → Secrets** as

```toml
TMDB_READ_ACCESS_TOKEN = "your_read_access_token"
```

Two things to know about any free host. The filesystem is **ephemeral**, so `data/cinematch.sqlite3` is wiped on every redeploy and sleep — accounts created on a hosted copy do not survive, which is why the **Sample profile** exists. And the app sleeps when idle, so the first visit after a quiet spell pays the cold start.

## Limitations

- **Catalogue coverage is the binding constraint.** It is built from TMDB popularity, so it leans recent and mainstream. 37% of one real 398-film library is missing, and a film outside it can only be scored after TMDB resolves it on demand.
- **Sparse metadata still inflates scores.** Fixing the discover endpoint closed the path that was *creating* bare records, but any catalogue film with thin credits keeps the same unearned advantage. Penalising short documents is the real fix.
- **Accounts are built for a single-device personal app**, not a public multi-user deployment. Passwords are salted PBKDF2 hashes in a local SQLite file that Git ignores.
- **Evaluation rests on one person's library.** Nothing here generalises without more users.

Film data and imagery come from TMDB when configured; fallback artwork links to Wikipedia. CineMatch is not endorsed or certified by TMDB. Letterboxd is a trademark of its owner; this is an independent project.

## License

MIT. See [LICENSE](LICENSE).
