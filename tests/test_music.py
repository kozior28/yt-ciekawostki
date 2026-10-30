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


def test_voice_gain_levels_and_clamps():
    from pipeline.s7_render import voice_gain_db
    assert round(-37.1 + voice_gain_db(-37.1), 1) == config.VOICE_MEAN_DB      # cichy głos (Jacek) podbity
    assert round(-10.7 + voice_gain_db(-10.7), 1) == config.VOICE_MEAN_DB      # głośny głos (Arleta) ściszony
    assert voice_gain_db(-90.0) == 20.0 and voice_gain_db(10.0) == -20.0


def test_daily_quota_not_retried(monkeypatch):
    import pytest
    from pipeline import common

    class Resp:
        ok, status_code, headers = False, 429, {}
        text = "Quota exceeded ... GenerateRequestsPerDayPerProjectPerModel-FreeTier"

    calls = []
    monkeypatch.setattr(common.requests, "request", lambda *a, **k: calls.append(1) or Resp())
    monkeypatch.setattr(common.time, "sleep", lambda s: None)
    with pytest.raises(common.PipelineError):
        common.request_with_retry("POST", "http://x", service="Gemini")
    assert len(calls) == 1          # dzienny limit: jedna próba, bez ponawiania
