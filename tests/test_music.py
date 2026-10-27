import config
from pipeline.s7_render import music_gain_db


def test_gain_levels_tracks_to_target():
    assert round(-11.3 + music_gain_db(-11.3), 1) == config.MUSIC_MEAN_DB
    assert round(-15.7 + music_gain_db(-15.7), 1) == config.MUSIC_MEAN_DB


def test_gain_is_clamped():
    assert music_gain_db(-90.0) == 6.0
    assert music_gain_db(10.0) == -30.0
