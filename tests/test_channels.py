import json

import pytest

import config
from pipeline import translate, voices
from pipeline.common import PipelineError


@pytest.fixture(autouse=True)
def reset_channel():
    yield
    config.set_channel("pl")


def test_set_channel_switches_paths_and_profile():
    config.set_channel("en")
    assert config.OUTPUT_DIR == config.CHANNELS["en"]["output"] and config.OUTPUT_DIR.name == "output_en"
    assert config.VOICES_FILE.name == "voices_en.json" and "facts" in config.BASE_HASHTAGS
    config.set_channel("pl")
    assert config.OUTPUT_DIR.name == "output"
    with pytest.raises(config.MissingConfig):
        config.set_channel("de")


@pytest.fixture
def pl_film(tmp_path, monkeypatch):
    monkeypatch.setitem(config.CHANNELS["pl"], "output", tmp_path / "pl")
    monkeypatch.setitem(config.CHANNELS["en"], "output", tmp_path / "en")
    d = tmp_path / "pl" / "f1"
    d.mkdir(parents=True)
    script = {"title": "T", "script": " ".join(["słowo"] * 90), "description": "Opis.", "tags": ["a"], "keywords": ["k"],
              "scene_queries": ["octopus"], "claims": [{"claim": "Fakt", "source_hint": "x"}],
              "status": "approved", "approved_hash": "h", "voice": {"id": "pl-voice"}}
    (d / "script.json").write_text(json.dumps(script), encoding="utf-8")
    return "f1", tmp_path


def fake_translation(words=90):
    return {"title": "Title", "script": " ".join(["word"] * words), "description": "Desc.", "tags": ["x"],
            "notes": ["Added context for King Sigismund III Vasa."]}


def test_translate_creates_english_film(pl_film, monkeypatch):
    fid, tmp = pl_film
    monkeypatch.setattr(translate, "generate_json", lambda *a, **k: fake_translation())
    d = translate.translate_film(fid)
    out = json.loads((tmp / "en" / fid / "script.json").read_text(encoding="utf-8"))
    assert out["language"] == "en" and out["status"] == "pending_review" and out["title"] == "Title"
    assert out["scene_queries"] == ["octopus"]                       # klipy zostają te same pojęcia (angielskie)
    assert "voice" not in out and "approved_hash" not in out         # lektor i zatwierdzenie nie przechodzą
    review = (tmp / "en" / fid / "claims.md").read_text(encoding="utf-8")
    assert "Polski oryginał" in review and "- [ ] Liczby" in review
    with pytest.raises(PipelineError):                               # drugi raz bez --force
        translate.translate_film(fid)
    assert d["translation_notes"]


def test_translate_requires_approved_and_valid_length(pl_film, monkeypatch):
    fid, tmp = pl_film
    p = tmp / "pl" / fid / "script.json"
    data = json.loads(p.read_text(encoding="utf-8")); data["status"] = "pending_review"
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PipelineError):
        translate.translate_film(fid)
    data["status"] = "approved"; p.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(translate, "generate_json", lambda *a, **k: fake_translation(words=20))
    with pytest.raises(PipelineError):
        translate.translate_film(fid)


def test_english_channel_refuses_polish_voice(tmp_path, monkeypatch):
    monkeypatch.setitem(config.CHANNELS["en"], "voices", tmp_path / "voices_en.json")
    config.set_channel("en")
    with pytest.raises(PipelineError):
        voices.voice_for({"script": "x"}, lambda d: None)


def test_translate_copies_background_clips(pl_film, monkeypatch):
    fid, tmp = pl_film
    (tmp / "pl" / fid / "bg_clips.json").write_text('[{"id": 1}]', encoding="utf-8")
    monkeypatch.setattr(translate, "generate_json", lambda *a, **k: fake_translation())
    translate.translate_film(fid)
    assert (tmp / "en" / fid / "bg_clips.json").read_text(encoding="utf-8") == '[{"id": 1}]'
