import numpy as np

from cinematch.tmdb import usable_url


def test_missing_optional_tmdb_image_is_not_treated_as_a_url():
    assert usable_url(np.nan) is None
    assert usable_url("https://image.tmdb.org/t/p/w500/poster.jpg") == "https://image.tmdb.org/t/p/w500/poster.jpg"
