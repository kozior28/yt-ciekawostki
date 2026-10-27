import config
from pipeline.s7_render import music_gain_db


def test_gain_levels_tracks_to_target():
    assert round(-11.3 + music_gain_db(-11.3), 1) == config.MUSIC_MEAN_DB
    assert round(-15.7 + music_gain_db(-15.7), 1) == config.MUSIC_MEAN_DB


def test_gain_is_clamped():
    assert music_gain_db(-90.0) == 6.0
    assert music_gain_db(10.0) == -30.0


def test_voice_rotation_avoids_repeat_and_balances():
    import random
    from pipeline.voices import pick
    rot = [{"id": "a"}, {"id": "b"}, {"id": "c"}]
    rng = random.Random(1)
    past = ["a"]
    for _ in range(30):
        v = pick(rot, past, rng)["id"]
        assert v != past[-1]
        past.append(v)
    counts = {k: past.count(k) for k in "abc"}
    assert max(counts.values()) - min(counts.values()) <= 2        # użycie jest wyrównane
    assert pick([{"id": "x"}], ["x"], rng)["id"] == "x"             # jeden głos: bez błędu
