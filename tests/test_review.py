import json

import pytest

import config
from pipeline import s3_review
from pipeline.common import PipelineError


@pytest.fixture
def film(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)
    (tmp_path / "f1").mkdir()
    data = {"title": "T", "script": "Tekst lektora.", "keywords": ["a"],
            "claims": [{"claim": "Fakt 1", "source_hint": "NASA"}], "status": "pending_review"}
    (tmp_path / "f1" / "script.json").write_text(json.dumps(data), encoding="utf-8")
    s3_review.write_claims("f1")
    return "f1"


def test_gate_blocks_unapproved(film):
    with pytest.raises(PipelineError):
        s3_review.require_approved(film)


def test_approve_needs_ticked_claims(film):
    with pytest.raises(PipelineError):
        s3_review.approve(film)
    s3_review.approve(film, force=True)
    assert s3_review.require_approved(film)["status"] == "approved"


def test_edit_after_approval_invalidates(film):
    s3_review.approve(film, force=True)
    d = s3_review.load_script(film)
    d["script"] = "Zmieniony tekst."
    s3_review.save_script(film, d)
    with pytest.raises(PipelineError):
        s3_review.require_approved(film)


def test_review_does_not_overwrite_existing_claims(film):
    import pytest
    from pipeline.common import PipelineError
    with pytest.raises(PipelineError):
        s3_review.write_claims(film)                 # plik już jest (fixture go utworzył)
    assert s3_review.write_claims(film, force=True)
