from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_sample_app_renders_all_main_sections():
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("Cine" in item.value for item in app.sidebar.markdown)
    assert len(app.tabs) == 4
