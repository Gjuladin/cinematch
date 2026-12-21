from pathlib import Path
from unittest.mock import patch

import pandas as pd

from streamlit.testing.v1 import AppTest
from cinematch.accounts import register


def test_sample_app_renders_all_main_sections():
    poster = {"url": "https://upload.wikimedia.org/wikipedia/en/poster.jpg", "article_url": "https://en.wikipedia.org/wiki/Arrival_(film)"}
    with patch.dict("os.environ", {"TMDB_READ_ACCESS_TOKEN": ""}), patch("cinematch.posters.find_posters", side_effect=lambda movies: {movie: poster for movie in movies}):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=30)
        app.session_state["user_id"] = 999
        app.session_state["username"] = "sample"
        app.run()
        app.radio(key="movie-profile-source").set_value("Sample profile").run()
    assert not app.exception
    assert any("Your movie profile" in item.label for item in app.radio)
    assert len(app.tabs) == 4
    # Recommendations render on load now: no button press in this test.
    assert any("poster-shell" in item.value for item in app.markdown)
